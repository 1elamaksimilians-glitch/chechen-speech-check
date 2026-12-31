"""Exclusive, integrity-checked append-only JSONL storage for a local study."""
import hashlib
import os
from pathlib import Path
import stat

MAX_JOURNAL = 128 * 1024 * 1024
MAX_LINE = 32 * 1024
BLOCK = 128 * 1024


class JournalChanged(ValueError):
    """The journal or its lock was externally altered."""


class JournalBusy(ValueError):
    """Another process owns this journal's advisory lock."""


def signature(st):
    # Windows path-stat and fd-stat can report different creation times.
    base = st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns
    return base if os.name == "nt" else base + (st.st_ctime_ns,)


def identity(st):
    return st.st_dev, st.st_ino


def check_regular(st):
    if not stat.S_ISREG(st.st_mode) or st.st_nlink != 1:
        raise JournalChanged("Journal and lock must be regular files without other hard links.")


def open_regular(path, flags, mode):
    """No final symlink or unrelated hard-linked file, including Windows."""
    fd = os.open(path, flags | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_BINARY", 0), 0o600)
    try:
        actual = os.fstat(fd)
        named = path.lstat()
        check_regular(actual)
        check_regular(named)
        if identity(actual) != identity(named):
            raise JournalChanged("Journal path changed while opening.")
        return os.fdopen(fd, mode)
    except BaseException:
        os.close(fd)
        raise


class Journal:
    """Hold an OS lease for the lifetime of a Study.

    The harmless lock sidecar can remain after a crash. Only a live OS lock
    prevents startup, never stale sidecar existence. The journal must be on a
    local filesystem with working OS file locks, not a network/cloud mount.
    """
    def __init__(self, path):
        raw = Path(path).expanduser().absolute()
        if raw.suffix.lower() != ".jsonl" or raw.is_symlink():
            raise ValueError("Ratings require a separate regular .jsonl file.")
        raw.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        self.path = raw.parent.resolve(strict=True) / raw.name
        self.lock_path = self.path.with_name(self.path.name + ".lock")
        self.state = None
        self.lease = None
        if self.path.is_symlink() or self.lock_path.is_symlink():
            raise JournalChanged("Journal or lock must not be a symbolic link.")
        try:
            self.lease = open_regular(self.lock_path, os.O_CREAT | os.O_RDWR, "r+b")
            self.lease_identity = identity(os.fstat(self.lease.fileno()))
            self.lease.seek(0)
            try:
                if os.name == "nt":
                    import msvcrt
                    msvcrt.locking(self.lease.fileno(), msvcrt.LK_NBLCK, 1)
                else:
                    import fcntl
                    fcntl.flock(self.lease.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            except OSError:
                raise JournalBusy("Another server already uses this ratings journal. Close it or choose a separate --ratings file.") from None
        except BaseException:
            self.close()
            raise

    def close(self):
        if self.lease is not None:
            self.lease.close()  # OS releases the lease, including on process exit.
            self.lease = None

    def __del__(self):
        try:
            self.close()
        except Exception:
            pass

    def check_lease(self):
        try:
            if self.lease is None:
                raise JournalChanged("Journal lease closed.")
            named = self.lock_path.lstat()
            check_regular(named)
            if identity(named) != self.lease_identity:
                raise JournalChanged("Journal lock path replaced.")
        except OSError as err:
            raise JournalChanged("Journal lock unavailable; preserve the files and restart.") from err

    def _scan(self, file, consume=None):
        """Read exact bounded content and ensure the named file still matches."""
        before = os.fstat(file.fileno())
        check_regular(before)
        start = signature(before)
        if start[2] > MAX_JOURNAL:
            raise ValueError("Journal exceeds 128 MiB; preserve it and use a new journal.")
        file.seek(0)
        sha = hashlib.sha256()
        total = 0
        index = 0
        if consume is None:
            chunks = iter(lambda: file.read(BLOCK), b"")
        else:
            chunks = iter(lambda: file.readline(MAX_LINE + 1), b"")
        for chunk in chunks:
            total += len(chunk)
            if total > MAX_JOURNAL:
                raise JournalChanged("Journal grew during verification.")
            sha.update(chunk)
            if consume is not None:
                index += 1
                if len(chunk) > MAX_LINE:
                    raise ValueError(f"Ratings line {index} exceeds 32 KiB.")
                consume(chunk, index)
        named = self.path.lstat()
        check_regular(named)
        if (total != start[2] or signature(os.fstat(file.fileno())) != start or signature(named) != start):
            raise JournalChanged("Journal changed while reading; preserve it and restart.")
        return (start, sha.hexdigest()), sha

    def load(self, consume):
        """Validate all existing rows without modifying the journal."""
        self.check_lease()
        if not os.path.lexists(self.path):
            return
        with open_regular(self.path, os.O_RDONLY, "rb") as file:
            self.state, _ = self._scan(file, consume)

    def verify(self):
        """Refuse cached reads or writes after external removal/replacement/edit."""
        self.check_lease()
        try:
            if self.state is None:
                if os.path.lexists(self.path):
                    raise JournalChanged("Journal was created outside this server session.")
                return
            with open_regular(self.path, os.O_RDONLY, "rb") as file:
                actual, _ = self._scan(file)
            if actual != self.state:
                raise JournalChanged("Journal bytes or file identity changed.")
        except (OSError, ValueError) as err:
            if isinstance(err, JournalChanged):
                raise
            raise JournalChanged("Journal unavailable or externally changed.") from err

    def append(self, line):
        """Append one complete line, fsync, verify the expected full file state."""
        self.check_lease()
        if not line.endswith(b"\n") or len(line) > MAX_LINE:
            raise ValueError("Invalid journal record size.")
        flags = os.O_RDWR
        if self.state is None:
            flags |= os.O_CREAT | os.O_EXCL
        try:
            file = open_regular(self.path, flags, "r+b")
        except OSError as err:
            raise JournalChanged("Journal missing, externally created or unavailable.") from err
        with file:
            before, sha = self._scan(file)
            if self.state is None:
                if before[0][2] != 0:
                    raise JournalChanged("Expected an empty new journal.")
            elif before != self.state:
                raise JournalChanged("Journal changed before append.")
            size = before[0][2]
            if size:
                file.seek(-1, os.SEEK_END)
                if file.read(1) != b"\n":
                    line = b"\n" + line
            if size + len(line) > MAX_JOURNAL:
                raise ValueError("Journal size limit reached; choose a fresh journal.")
            self.check_lease()
            file.seek(0, os.SEEK_END)
            if file.tell() != size:
                raise JournalChanged("Journal changed before append.")
            sha.update(line)
            # If write/flush/fsync fails, retain previous session state. The next
            # operation refuses a mismatching journal; no automatic truncation.
            file.write(line)
            file.flush()
            os.fsync(file.fileno())
            after, _ = self._scan(file)
            self.check_lease()
            if after[0][2] != size + len(line) or after[1] != sha.hexdigest():
                raise JournalChanged("Journal changed during append.")
            self.state = after
