#!/usr/bin/env python3
"""Build a private, local Speech Check dataset from TSV rows and paired PCM WAV files."""
import argparse
import csv
import hashlib
import json
import os
from pathlib import Path
import re
import stat
from validation import MAX_ITEMS, MAX_TEXT, MAX_MANIFEST, MAX_WAV, validate_id, validate_span, validate_pcm_file

FIELDS = ["id", "text", "target_start", "target_end"]
PORTABLE_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,119}\Z")
DEVICE_NAME = re.compile(r"(?:CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9])\Z", re.I)


class DatasetError(ValueError):
    """Invalid source data or destination."""


def plain_stat(st):
    """Identity of a regular file, including changes detectable via size/mtime."""
    return st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns


def check_id(value):
    validate_id(value)
    if not PORTABLE_ID.fullmatch(value) or DEVICE_NAME.fullmatch(value):
        raise DatasetError("ID must be a portable filename stem, not a device name.")


def target_offsets(text, lo, hi):
    if not (re.fullmatch(r"[0-9]{1,5}", lo) and re.fullmatch(r"[0-9]{1,5}", hi)):
        raise DatasetError("Offsets must be non-negative decimal integers.")
    return validate_span(text, int(lo), int(hi))


def read_items(items_file):
    rows = []
    seen = set()
    with Path(items_file).expanduser().open("r", encoding="utf-8-sig", newline="") as src:
        reader = csv.reader(src, delimiter="\t", strict=True)
        if next(reader, None) != FIELDS:
            raise DatasetError("TSV header must be: " + "\\t".join(FIELDS))
        for row in reader:
            try:
                if len(row) != len(FIELDS):
                    raise DatasetError("Expected four TSV columns.")
                uid, text, lo, hi = row
                check_id(uid)
                if uid.casefold() in seen:
                    raise DatasetError("Duplicate ID (IDs are case-insensitive for portability).")
                start, end = target_offsets(text, lo, hi)
                seen.add(uid.casefold())
                rows.append(dict(id=uid, text=text, target_start=start, target_end=end))
                if len(rows) > MAX_ITEMS:
                    raise DatasetError("Maximum dataset size is 10000 items.")
            except ValueError as exc:
                raise DatasetError(f"TSV line {reader.line_num}: {exc}") from None
    if not rows:
        raise DatasetError("TSV must contain at least one item.")
    return rows


def directory(path):
    resolved = Path(path).expanduser().resolve(strict=True)
    if not resolved.is_dir():
        raise DatasetError("Audio folder must be a directory.")
    return resolved


def audio_file(root, uid):
    file = root / (uid + ".wav")
    actual = file.resolve(strict=True)
    if actual != file or not actual.is_relative_to(root) or file.is_symlink() or not file.is_file():
        raise DatasetError("Audio must be a regular WAV within its input folder, not a symlink.")
    return actual


def validate_wav(path):
    """Use the shared PCM validator and fingerprint the exact preflight content."""
    with path.open("rb") as src:
        first = os.fstat(src.fileno())
        if not stat.S_ISREG(first.st_mode) or not 44 <= first.st_size <= MAX_WAV:
            raise DatasetError("WAV must be a regular file between 44 bytes and 128 MiB.")
        validate_pcm_file(src)
        sha = hashlib.sha256()
        total = 0
        for chunk in iter(lambda: src.read(128 * 1024), b""):
            total += len(chunk)
            if total > first.st_size:
                raise DatasetError("WAV grew during validation.")
            sha.update(chunk)
        if total != first.st_size or plain_stat(os.fstat(src.fileno())) != plain_stat(first):
            raise DatasetError("WAV changed during validation; try again.")
        return plain_stat(first), sha.hexdigest()


def new_destination(path):
    raw = Path(path).expanduser()
    if raw.exists() or raw.is_symlink():
        raise DatasetError("Output directory already exists; choose a fresh name.")
    # Strictly resolve the existing parent before writing. Do not create parent dirs.
    parent = raw.parent.resolve(strict=True)
    if not parent.is_dir() or raw.name in ("", ".", ".."):
        raise DatasetError("Output parent must be an existing directory.")
    result = (parent / raw.name).resolve()
    repo = Path(__file__).resolve().parent
    if result.is_relative_to(repo):
        raise DatasetError("Output must be outside this project's repository.")
    if result.exists() or result.is_symlink():
        raise DatasetError("Output directory already exists; choose a fresh name.")
    return result


def make_dir(path, created):
    path.mkdir(exist_ok=False)
    st = path.lstat()
    created.append((path, True, st.st_dev, st.st_ino))


def register_file(f, path, created):
    st = os.fstat(f.fileno())
    created.append((path, False, st.st_dev, st.st_ino))


def copy_wav(source, expected, dest, created):
    if source.resolve(strict=True) != source:
        raise DatasetError("Audio path changed during preparation.")
    fingerprint, digest = expected
    with source.open("rb") as src:
        if plain_stat(os.fstat(src.fileno())) != fingerprint:
            raise DatasetError("Audio changed after preflight; retry preparation.")
        sha = hashlib.sha256()
        total = 0
        with dest.open("xb") as out:
            register_file(out, dest, created)
            for chunk in iter(lambda: src.read(128 * 1024), b""):
                total += len(chunk)
                if total > fingerprint[2]:
                    raise DatasetError("Audio grew during copying; retry preparation.")
                sha.update(chunk)
                out.write(chunk)
        if (total != fingerprint[2] or sha.hexdigest() != digest or
                plain_stat(os.fstat(src.fileno())) != fingerprint):
            raise DatasetError("Audio changed during copying; retry preparation.")
    if validate_wav(dest)[1] != digest:
        raise DatasetError("Copied audio does not match the preflight fingerprint.")


def cleanup_created(root, created):
    """Only original paths and identities from this invocation; never recurse.

    If an entry was replaced, moved or gained unexpected contents, leave it alone.
    """
    for path, is_dir, dev, ino in reversed(created):
        try:
            if not path.is_relative_to(root) or path.resolve(strict=True) != path:
                continue
            st = path.lstat()
            if (st.st_dev, st.st_ino) != (dev, ino) or path.is_symlink():
                continue
            if is_dir and stat.S_ISDIR(st.st_mode):
                path.rmdir()
            elif not is_dir and stat.S_ISREG(st.st_mode):
                path.unlink()
        except (OSError, RuntimeError):
            # Leave any changed or nonempty path for owner inspection.
            pass


def prepare_dataset(items_path, audio_a, audio_b, output):
    """Validate all inputs before creating a new private dataset. Return the manifest path."""
    root_a, root_b = directory(audio_a), directory(audio_b)
    dest = new_destination(output)
    rows = read_items(items_path)
    copies = []
    for row in rows:
        uid = row["id"]
        for side, root in (("a", root_a), ("b", root_b)):
            try:
                source = audio_file(root, uid)
                fingerprint = validate_wav(source)
                rel = "audio/" + side + "/" + uid + ".wav"
                row["audio_" + side] = rel
                copies.append((source, fingerprint, rel))
            except (OSError, ValueError, RuntimeError) as exc:
                raise DatasetError(f"Item {uid}, audio {side}: {exc}") from None
    data = json.dumps(dict(schema_version=1, items=rows), ensure_ascii=False,
                      indent=2, allow_nan=False).encode("utf-8") + b"\n"
    if len(data) > MAX_MANIFEST:
        raise DatasetError("Prepared manifest exceeds the 8 MiB server limit.")

    created = []
    try:
        # Atomic exclusive directory creation; no existing destination is ever replaced.
        make_dir(dest, created)
        make_dir(dest / "audio", created)
        for side in ("a", "b"):
            make_dir(dest / "audio" / side, created)
        for source, fingerprint, rel in copies:
            copy_wav(source, fingerprint, dest / rel, created)
        manifest = dest / "manifest.json"
        with manifest.open("xb") as f:
            register_file(f, manifest, created)
            f.write(data)
        return manifest
    except BaseException:
        cleanup_created(dest, created)
        raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--items", required=True, help="UTF-8 TSV with exact columns: " + ", ".join(FIELDS))
    parser.add_argument("--audio-a", required=True, help="Folder containing one <id>.wav per baseline item")
    parser.add_argument("--audio-b", required=True, help="Folder containing one <id>.wav per candidate item")
    parser.add_argument("--output", required=True, help="New dataset directory outside this repository")
    args = parser.parse_args()
    try:
        manifest = prepare_dataset(args.items, args.audio_a, args.audio_b, args.output)
    except (OSError, ValueError, csv.Error, RuntimeError) as exc:
        parser.exit(2, f"Could not prepare dataset: {exc}\n")
    print(f"Prepared private dataset: {manifest}")


if __name__ == "__main__":
    main()
