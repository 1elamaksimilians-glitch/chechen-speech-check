#!/usr/bin/env python3
"""Local-only, dependency-free blinded word-level speech review server."""
import argparse
import datetime as dt
import hashlib
import hmac
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import mimetypes
import os
from pathlib import Path, PurePosixPath, PureWindowsPath
import re
import secrets
import socket
import sqlite3
import sys
import tempfile
import threading
import time
from urllib.parse import parse_qs, unquote, urlencode, urlsplit

from journal import Journal, JournalChanged
from feedback_outbox import FeedbackOutbox, load_transport, empty_status, CONSENT_VERSION
from validation import MAX_MANIFEST, MAX_WAV, MAX_ITEMS, validate_id, validate_span, validate_pcm_file

VERSION = "0.2.3-alpha"
DEFAULT_PORT = 8765
MAX_WORKERS = 8
BUSY_DISCARD_LIMIT = 64 * 1024
BUSY_HEADER_SECONDS = 0.10
BUSY_WRITE_SECONDS = 0.10
BUSY_DRAIN_SECONDS = 0.10
SPOOL_RAM = 1024 * 1024
REVIEWER = re.compile(r"[A-Za-z0-9_-]{1,96}\Z")
LABELS = ("correct", "incorrect", "skip")
BLOCK = 128 * 1024


class Invalid(ValueError):
    """Invalid caller-supplied data."""


class StudyChanged(Invalid):
    """A running study no longer matches its frozen audio identity."""


class RevisionConflict(Invalid):
    """A different tab already saved a newer revision."""


def parse_json(raw):
    def pairs(xs):
        obj = {}
        for k, v in xs:
            if k in obj:
                raise Invalid("Duplicate JSON key: " + k)
            obj[k] = v
        return obj
    def reject_constant(value):
        raise Invalid("Non-JSON constant: " + value)
    try:
        return json.loads(raw, object_pairs_hook=pairs, parse_constant=reject_constant)
    except (ValueError, UnicodeError, RecursionError) as err:
        raise Invalid("Invalid JSON: " + str(err)) from None


def reserved_windows_component(name):
    stem = name.partition(".")[0].rstrip(" ").upper()
    return (stem in {"CON", "PRN", "AUX", "NUL", "CONIN$", "CONOUT$"} or
            (len(stem) == 4 and stem[:3] in ("COM", "LPT") and stem[3] in "123456789¹²³"))


def portable_file(root, name, suffixes):
    """No absolute paths, traversal, junctions outside root or NTFS streams."""
    if not isinstance(name, str) or not name or len(name) > 1024:
        raise Invalid("Expected a relative filename.")
    if any(ord(c) < 32 or ord(c) == 127 or c in '\\:<>"|?*' for c in name):
        raise Invalid("Use portable, relative filenames with forward slashes.")
    parts = name.split("/")
    win = PureWindowsPath(name)
    if (PurePosixPath(name).is_absolute() or win.drive or win.root or
            any(p in ("", ".", "..") or p.endswith((" ", ".")) or
                reserved_windows_component(p) for p in parts)):
        raise Invalid("Unsafe relative filename.")
    result = (root / name).resolve(strict=True)
    if (not result.is_relative_to(root) or not result.is_file() or
            result.suffix.lower() not in suffixes):
        raise Invalid("Missing or unsupported local file.")
    return result


def same_file_inside(root, file):
    # Re-check when opening media in case a parent directory became a symlink.
    actual = file.resolve(strict=True)
    if actual != file or not actual.is_relative_to(root) or not actual.is_file():
        raise Invalid("Study files changed. Restart after restoring the dataset.")
    return actual


def enc(obj):
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode("utf-8")


def file_signature(st):
    # Exclude access time: ordinary playback changes it.
    base = (st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns)
    # Windows path-stat and fd-stat can report different creation times.
    # Compare content SHA-256 on all platforms, and ctime only on POSIX.
    return base if os.name == 'nt' else base + (st.st_ctime_ns,)


def hash_wave(file, snapshot=False, expected=None, validate=False):
    """Fingerprint a bounded WAV, optionally retaining the verified bytes.

    A bounded spooled file rolls over to local temporary disk above 1 MiB.
    Playback sends exactly the hashed bytes, not a second read of mutable audio.
    """
    captured = tempfile.SpooledTemporaryFile(max_size=SPOOL_RAM, mode="w+b") if snapshot or validate else None
    keep = False
    try:
        with file.open("rb") as f:
            signature = file_signature(os.fstat(f.fileno()))
            if expected is not None and signature != expected[0]:
                raise StudyChanged("Audio file metadata changed.")
            if not 44 <= signature[2] <= MAX_WAV:
                raise Invalid("WAV must be between 44 bytes and 128 MiB.")
            sha = hashlib.sha256()
            total = 0
            for chunk in iter(lambda: f.read(BLOCK), b""):
                total += len(chunk)
                if total > MAX_WAV:
                    raise StudyChanged("Audio file grew during verification.")
                sha.update(chunk)
                if captured is not None:
                    captured.write(chunk)
            actual = (signature, sha.hexdigest())
            if (total != signature[2] or file_signature(os.fstat(f.fileno())) != signature or
                    file_signature(file.stat()) != signature):
                raise StudyChanged("Audio file changed during verification.")
            if expected is not None and actual != expected:
                raise StudyChanged("Audio content changed.")
        if captured is not None:
            captured.seek(0)
            if validate:
                validate_pcm_file(captured)
        keep = snapshot
        return actual, captured if snapshot else None
    finally:
        if captured is not None and not keep:
            captured.close()


def _load_dataset(dataset):
    """Validate the immutable study manifest and audio; return normalized items and digest."""
    manifest = Path(dataset).expanduser().resolve(strict=True)
    root = manifest.parent
    if not manifest.is_file() or manifest.stat().st_size > MAX_MANIFEST:
        raise Invalid("Manifest must be a JSON file no larger than 8 MiB.")
    data = parse_json(manifest.read_text(encoding="utf-8-sig"))
    if (not isinstance(data, dict) or type(data.get("schema_version")) is not int or
            data["schema_version"] != 1 or not isinstance(data.get("items"), list) or
            not 1 <= len(data["items"]) <= MAX_ITEMS):
        raise Invalid("Expected schema_version 1 and 1-10000 manifest items.")
    items = {}
    fingerprints = {}
    digest = hashlib.sha256()
    for i, item in enumerate(data["items"], start=1):
        try:
            if not isinstance(item, dict):
                raise Invalid("Item must be an object.")
            uid, text = item.get("id"), item.get("text")
            start, end = item.get("target_start"), item.get("target_end")
            validate_id(uid)
            if uid in items:
                raise Invalid("Duplicate item id.")
            validate_span(text, start, end)
            obj = dict(id=uid, text=text, target_start=start, target_end=end)
            signature = [uid, text, start, end]
            for key in ("audio_a", "audio_b"):
                file = portable_file(root, item.get(key), {".wav"})
                if file not in fingerprints:
                    fingerprints[file], _ = hash_wave(file, validate=True)
                obj[key] = file
                obj[key + "_name"] = item[key]
                signature.append(fingerprints[file][1])
            digest.update(enc(signature) + b"\n")
            items[uid] = obj
        except (ValueError, OSError, RuntimeError) as err:
            raise Invalid(f"Manifest item {i}: {err}") from None
    return manifest, items, digest.hexdigest(), fingerprints


def compute_study_digest(dataset):
    """Validate a local dataset and fingerprint its item order, target text and both WAV contents.

    This is the same identifier written to rating journals and exports. It never
    reads or writes ratings files, and does not start the server.
    """
    return _load_dataset(dataset)[2]


PUBLIC_FIELDS = ("reviewer", "id", "timestamp", "study", "revision", "a", "b", "note", "note_a", "note_b")


class Study:
    def __init__(self, dataset, ratings=None, feedback_endpoint=None, feedback_token_file=None):
        manifest, self.items, self.identity, self.fingerprints = _load_dataset(dataset)
        self.manifest = manifest
        self.root = manifest.parent
        self.web = Path(__file__).resolve().parent / "web"
        self.epoch = secrets.token_hex(32)
        rating_path = Path(ratings).expanduser().absolute() if ratings else Path.home() / ".chechen-speech-check" / (self.identity + ".jsonl")
        if rating_path.resolve() == manifest:
            raise Invalid("Ratings require a separate regular file.")
        self.lock = threading.Lock()
        self.latest = {}
        self.marked = []
        self.marked_index = {}
        self.feedback = None
        self.feedback_error = None
        self.feedback_transport = load_transport(feedback_endpoint,feedback_token_file,self.identity)
        project = Path(__file__).resolve().parent
        if self.feedback_transport is not None and rating_path.resolve().is_relative_to(project):
            raise Invalid("Configure feedback only with a private ratings path outside the source repository.")
        if feedback_token_file and Path(feedback_token_file).resolve().is_relative_to(project):
            raise Invalid("Keep the feedback token file outside the source repository.")
        self.journal = Journal(rating_path)
        self.ratings = self.journal.path
        try:
            sidecar = self.ratings.with_name(self.ratings.name + ".feedback.sqlite3")
            if self.feedback_transport is not None or (sidecar.exists() and not sidecar.resolve().is_relative_to(project)):
                try:
                    self.feedback = FeedbackOutbox(self.ratings,self.identity,self.feedback_transport)
                except (OSError,ValueError,sqlite3.Error):
                    self.feedback_error = "Feedback state unavailable; no sends. Local ratings remain available."
            self.journal.load(self._load_record)
            if self.feedback is not None:
                try:
                    self.feedback.reconcile(self.marked)
                    self.feedback.start(self._verify_feedback_journal)
                except (OSError,ValueError,sqlite3.Error):
                    self.feedback_error = "Cannot reconcile feedback safely; no sends. Local ratings remain available."
                    self.feedback.close()
                    self.feedback = None
        except BaseException:
            self.close()
            raise

    def _verify_feedback_journal(self,row=None,scope=None,event=None):
        with self.lock:
            self.journal.verify()
            if row is not None:
                rec = self.marked_index.get((row["scope"],row["uid"],row["revision"]))
                if (rec is None or rec["reviewer"] != scope["reviewer"] or rec["a"] != event["a"] or
                        rec["b"] != event["b"]):
                    raise Invalid("Feedback event does not match a consent-marked local rating.")

    def close(self):
        if getattr(self, "feedback", None) is not None:
            self.feedback.close()
        if getattr(self, "journal", None) is not None:
            self.journal.close()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()

    def _load_record(self, raw, n):
        if not raw.strip():
            return
        try:
            rec = parse_json(raw.decode("utf-8"))
            if (not isinstance(rec, dict) or rec.get("study") != self.identity or
                    not isinstance(rec.get("reviewer"), str) or not REVIEWER.fullmatch(rec["reviewer"]) or
                    not isinstance(rec.get("id"), str) or rec["id"] not in self.items or
                    rec.get("a") not in LABELS or rec.get("b") not in LABELS or
                    rec.get("left_source") not in ("a", "b") or
                    not isinstance(rec.get("timestamp"), str) or not rec["timestamp"].strip()):
                raise Invalid("Invalid rating fields.")
            for key in ("note", "note_a", "note_b"):
                if key in rec and (not isinstance(rec[key], str) or len(rec[key]) > 1000):
                    raise Invalid("Invalid note in ratings file.")
            k = rec["reviewer"], rec["id"]
            expected = self.latest.get(k, {}).get("revision", 0) + 1
            revision = rec.get("revision", expected)  # v0.1 journal: derive in memory
            if type(revision) is not int or revision != expected:
                raise Invalid("Non-sequential rating revision.")
            clean = {key: rec[key] for key in PUBLIC_FIELDS + ("left_source",) if key in rec}
            clean["revision"] = revision
            self.latest[k] = clean
            marker = rec.get("feedback_scope")
            if isinstance(marker,str) and re.fullmatch(r"[a-f0-9]{32}",marker):
                marked = dict(clean,feedback_scope=marker)
                self.marked.append(marked)
                self.marked_index[(marker,clean["id"],revision)] = marked
        except (ValueError, UnicodeError) as err:
            raise Invalid(f"Ratings file is incompatible or invalid at line {n}; preserve the original file and restore a valid copy or select a separate --ratings file.") from err

    def sources(self, reviewer, uid):
        # Called under the mutex: an already rated item preserves its order,
        # while an unrated item uses deterministic keyed random order for this epoch.
        prev = self.latest.get((reviewer, uid))
        if prev is not None:
            flip = prev["left_source"] == "b"
        else:
            value = hmac.new(bytes.fromhex(self.epoch), enc([reviewer, uid]), hashlib.sha256).digest()
            flip = bool(value[0] & 1)
        return ("b", "a") if flip else ("a", "b")

    def list_items(self, reviewer):
        rows = []
        with self.lock:
            self.journal.verify()
            for uid, item in self.items.items():
                a, b = self.sources(reviewer, uid)
                row = {k: item[k] for k in ("id", "text", "target_start", "target_end")}
                for side in ("left", "right"):
                    row["audio_" + side] = "/api/audio?" + urlencode(dict(reviewer=reviewer, id=uid, side=side,
                                                                            study=self.identity, epoch=self.epoch))
                rec = self.latest.get((reviewer, uid))
                row["revision"] = rec["revision"] if rec else 0
                if rec:
                    ratings = {"left": rec[a], "right": rec[b]}
                    for old, new in (("note", "note"), ("note_" + a, "note_left"), ("note_" + b, "note_right")):
                        if old in rec:
                            ratings[new] = rec[old]
                    row["ratings"] = ratings
                rows.append(row)
        return rows

    def verify_wave(self, uid, source, snapshot=False):
        item = self.items[uid]
        key = "audio_" + source
        captured = None
        try:
            file = portable_file(self.root, item[key + "_name"], {".wav"})
            if file != item[key]:
                raise StudyChanged("Audio path changed.")
            same_file_inside(self.root, file)
            _, captured = hash_wave(file, snapshot=snapshot, expected=self.fingerprints[file])
            if portable_file(self.root, item[key + "_name"], {".wav"}) != file:
                raise StudyChanged("Audio path changed.")
            return captured
        except (ValueError, OSError, RuntimeError) as err:
            if captured is not None:
                captured.close()
            raise StudyChanged("A study WAV no longer matches its startup fingerprint.") from err

    def wave(self, reviewer, uid, side):
        with self.lock:
            a, b = self.sources(reviewer, uid)
        return self.verify_wave(uid, a if side == "left" else b, snapshot=True)

    def save(self, reviewer, uid, left, right, note, revision, note_left="", note_right="", feedback_enabled=False):
        if left not in LABELS or right not in LABELS:
            raise Invalid("Rate both sides using correct, incorrect or skip.")
        if type(revision) is not int or revision < 0:
            raise Invalid("A nonnegative integer rating revision is required.")
        if type(feedback_enabled) is not bool:
            raise Invalid("Feedback intent must be a boolean.")
        for text in (note, note_left, note_right):
            if not isinstance(text, str) or len(text) > 1000:
                raise Invalid("Optional notes must each be at most 1000 characters.")
            try:
                text.encode("utf-8")
            except UnicodeEncodeError:
                raise Invalid("Optional notes must contain valid Unicode text.") from None
        with self.lock:
            current = self.latest.get((reviewer, uid), {}).get("revision", 0)
            if revision != current:
                raise RevisionConflict("A newer rating already exists. Reload before editing.")
            self.verify_wave(uid, "a")
            self.verify_wave(uid, "b")
            a, b = self.sources(reviewer, uid)
            rec = dict(reviewer=reviewer, id=uid, timestamp=dt.datetime.now(dt.timezone.utc).isoformat(),
                       study=self.identity, left_source=a, revision=current + 1)
            rec[a], rec[b] = left, right
            for key, value in (("note", note), ("note_" + a, note_left), ("note_" + b, note_right)):
                if value:
                    rec[key] = value
            feedback_result = {"status":"off"}
            marker = None
            if feedback_enabled and self.feedback is None and self.feedback_error:
                feedback_result = {"status":"error"}
            if feedback_enabled and self.feedback is not None:
                try:
                    marker = self.feedback.marker(reviewer)
                except (OSError,ValueError,sqlite3.Error):
                    feedback_result = {"status":"error"}
                    self.feedback_error = "Feedback consent could not be verified; local rating saved without sharing."
            if marker is not None:
                rec["feedback_scope"] = marker
            try:
                self.journal.append(enc(rec) + b"\n")
            except OSError as err:
                raise JournalChanged("Journal write failed; preserve the file before recovery.") from err
            self.latest[(reviewer, uid)] = rec
            if marker is not None:
                marked = dict(rec)
                self.marked.append(marked)
                self.marked_index[(marker,uid,rec["revision"])] = marked
                try:
                    events = self.feedback.reconcile([rec])
                    event_id = events.get((reviewer,uid,rec["revision"]))
                    if event_id:
                        feedback_result = {"status":"queued","event_id":event_id}
                except (OSError,ValueError,sqlite3.Error):
                    feedback_result = {"status":"error"}
                    self.feedback_error = "Feedback queue unavailable; rating saved locally. Retry or restart."
            return rec["revision"], feedback_result

    def feedback_status(self, reviewer):
        if self.feedback is not None:
            try:
                result = self.feedback.status(reviewer)
                if self.feedback_error:
                    result["last_error"] = self.feedback_error
                return result
            except (OSError,ValueError,sqlite3.Error):
                self.feedback_error = "Feedback state unavailable; no further sends."
        return empty_status(False,self.feedback_transport.endpoint if self.feedback_transport else None,self.feedback_error)

    def set_feedback_consent(self, reviewer, enabled, version, private_analysis, public_aggregates):
        if (type(enabled) is not bool or type(version) is not int or version != CONSENT_VERSION or
                type(private_analysis) is not bool or type(public_aggregates) is not bool or
                private_analysis != enabled or (not enabled and public_aggregates)):
            raise Invalid("Explicit versioned feedback consent is required.")
        if self.feedback is None:
            if enabled:
                raise Invalid("No usable feedback collector is configured.")
            return self.feedback_status(reviewer)
        if enabled:
            self.verify_binding()
            self._verify_feedback_journal()
        self.feedback.set_consent(reviewer,enabled,version,private_analysis,public_aggregates)
        if enabled:
            self.feedback.start(self._verify_feedback_journal)
        self.feedback_error = None
        return self.feedback_status(reviewer)

    def retry_feedback(self, reviewer):
        if self.feedback is None:
            raise Invalid("No usable feedback collector is configured.")
        with self.lock:
            self.journal.verify()
            rows = [r for r in self.marked if r["reviewer"] == reviewer]
            self.feedback.reconcile(rows)
        self.feedback.retry(reviewer)
        self.feedback.start(self._verify_feedback_journal)
        self.feedback_error = None
        return self.feedback_status(reviewer)

    def remove_feedback(self, reviewer, confirm):
        if self.feedback is None:
            raise Invalid("No usable feedback collector is configured.")
        self.feedback.removal(reviewer,confirm)
        self.feedback.start(self._verify_feedback_journal)
        return self.feedback_status(reviewer)

    def verify_binding(self):
        # A local report or opt-in package is claimed to refer to the current
        # exact dataset. Recheck all media and ordered manifest content first.
        try:
            if compute_study_digest(self.manifest) != self.identity:
                raise StudyChanged("Study content differs from startup.")
        except (ValueError, OSError, RuntimeError) as err:
            raise StudyChanged("Current dataset does not match the rated study.") from err

    def canonical_records(self, reviewer):
        with self.lock:
            self.journal.verify()
            return [{k: rec[k] for k in PUBLIC_FIELDS if k in rec}
                    for uid in self.items if (rec := self.latest.get((reviewer, uid))) is not None]

    def export(self, reviewer):
        return b"".join(enc(rec) + b"\n" for rec in self.canonical_records(reviewer))


class AppServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = False
    request_queue_size = 16

    def __init__(self, *args, **kwargs):
        self.slots = threading.BoundedSemaphore(MAX_WORKERS)
        super().__init__(*args, **kwargs)

    def get_request(self):
        sock, addr = super().get_request()
        sock.settimeout(15)
        return sock, addr

    def reject_busy(self, request):
        """Refuse an excess connection without allocating another worker.

        In particular, closing a Winsock socket with unread HTTP request data
        can reset the connection before the client receives our 503. Consume a
        bounded request prefix, send the complete response, half-close the send
        direction, and briefly drain any remaining input. Uncooperative or
        disconnected clients can still be closed safely. Deadlines and a
        shared byte budget bound the accept-loop work per rejected connection.
        """
        remaining = BUSY_DISCARD_LIMIT
        header = bytearray()
        try:
            deadline = time.monotonic() + BUSY_HEADER_SECONDS
            while remaining and b"\r\n\r\n" not in header and b"\n\n" not in header:
                timeout = deadline - time.monotonic()
                if timeout <= 0:
                    break
                request.settimeout(timeout)
                try:
                    chunk = request.recv(min(4096, remaining))
                except TimeoutError:
                    break
                if not chunk:
                    break
                remaining -= len(chunk)
                header.extend(chunk)
            # Do not parse, log, or retain application data from this request.
            header.clear()
            request.settimeout(BUSY_WRITE_SECONDS)
            body = b"Local server busy; try again."
            request.sendall(b"HTTP/1.1 503 Service Unavailable\r\nConnection: close\r\nRetry-After: 1\r\n"
                            b"Content-Type: text/plain\r\nCache-Control: no-store\r\nContent-Length: " +
                            str(len(body)).encode("ascii") + b"\r\n\r\n" + body)
            # FIN for the response, but keep the receive half open briefly so
            # pending client bytes do not turn an ordinary response into RST.
            request.shutdown(socket.SHUT_WR)
            deadline = time.monotonic() + BUSY_DRAIN_SECONDS
            while remaining:
                timeout = deadline - time.monotonic()
                if timeout <= 0:
                    break
                request.settimeout(timeout)
                try:
                    chunk = request.recv(min(4096, remaining))
                except TimeoutError:
                    break
                if not chunk:
                    break
                remaining -= len(chunk)
        except OSError:
            # The peer may have disconnected or ignored the bounded protocol.
            pass
        finally:
            self.shutdown_request(request)

    def process_request(self, request, client_address):
        if not self.slots.acquire(blocking=False):
            self.reject_busy(request)
            return
        try:
            super().process_request(request, client_address)
        except BaseException:
            self.slots.release()
            raise

    def process_request_thread(self, request, client_address):
        try:
            super().process_request_thread(request, client_address)
        finally:
            self.slots.release()

    def handle_error(self, request, client_address):
        # Disconnects and malformed partial requests are normal for a local
        # browser. Never dump a traceback containing private paths/URLs.
        err = sys.exc_info()[1]
        if not isinstance(err, (BrokenPipeError, ConnectionResetError, ConnectionAbortedError, TimeoutError)):
            print("Local request handler failed.", file=sys.stderr, flush=True)


class Handler(BaseHTTPRequestHandler):
    server_version = "SpeechCheck/" + VERSION
    sys_version = ""

    # Never print reviewer IDs, target words, URLs, audio paths or notes.
    def log_message(self, fmt, *args):
        pass

    @property
    def study(self):
        return self.server.study

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Content-Security-Policy", "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; media-src 'self' blob:; img-src 'self' data:; connect-src 'self'; frame-ancestors 'none'; form-action 'self'; object-src 'none'; base-uri 'none'")
        super().end_headers()

    def reply(self, status, body, content_type="application/json; charset=utf-8", headers=None):
        if not isinstance(body, bytes):
            body = enc(body)
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        for k, v in (headers or {}).items():
            self.send_header(k, v)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def serve_file(self, file, typ, allow_range=False):
        with file.open("rb") as f:
            size = os.fstat(f.fileno()).st_size
            return self.serve_stream(f, size, typ, allow_range)

    def serve_stream(self, f, size, typ, allow_range=False):
        first, last = 0, size - 1
        r = self.headers.get("Range") if allow_range else None
        if r:
            m = re.fullmatch(r"bytes=(\d*)-(\d*)", r)
            valid = m is not None and (m.group(1) or m.group(2)) and len(r) <= 50
            if valid:
                lo, hi = m.groups()
                if lo:
                    first = int(lo)
                    last = min(int(hi), size - 1) if hi else size - 1
                else:
                    first = max(0, size - int(hi))
                valid = first <= last and first < size
            if not valid:
                return self.reply(416, {"error": "Unsupported byte range."}, headers={"Content-Range": f"bytes */{size}"})
        self.send_response(206 if r else 200)
        self.send_header("Content-Type", typ)
        count = last - first + 1
        self.send_header("Content-Length", str(count))
        if allow_range:
            self.send_header("Accept-Ranges", "bytes")
        if r:
            self.send_header("Content-Range", f"bytes {first}-{last}/{size}")
        self.end_headers()
        if self.command != "HEAD":
            f.seek(first)
            while count:
                chunk = f.read(min(count, BLOCK))
                if not chunk:
                    break
                self.wfile.write(chunk)
                count -= len(chunk)

    def allowed_origin(self):
        port = self.server.server_port
        hosts = {f"127.0.0.1:{port}", f"localhost:{port}"}
        if port == 80:
            hosts.update(("127.0.0.1", "localhost"))
        h = self.headers.get("Host", "").lower()
        origin = self.headers.get("Origin")
        return (h in hosts and self.headers.get("Sec-Fetch-Site") != "cross-site"
                and (origin is None or origin == "http://" + h))

    def check_context(self, study, epoch):
        return study == self.study.identity and epoch == self.study.epoch

    def stale_context(self):
        return self.reply(409, {"error": "Study or server session changed. Reload this page before listening or rating.",
                                "code": "stale_session"})

    def dispatch(self):
        if not self.allowed_origin():
            return self.reply(403, {"error": "Open the local address printed at startup."})
        if len(self.path) > 4096:
            raise Invalid("URL is too long.")
        parts = urlsplit(self.path)
        if parts.netloc or parts.scheme:
            raise Invalid("Only relative request paths accepted.")
        path = unquote(parts.path, errors="strict")
        if self.command == "POST":
            if path not in ("/api/rate", "/api/contribution", "/api/feedback/consent",
                            "/api/feedback/retry", "/api/feedback/remove"):
                return self.reply(404, {"error": "Not found."})
            if self.headers.get_content_type() != "application/json" or "Transfer-Encoding" in self.headers:
                return self.reply(415, {"error": "Send application/json."})
            length = self.headers.get("Content-Length", "")
            limit = 1024 * 1024 if path == "/api/contribution" else 16384
            if not re.fullmatch(r"[0-9]{1,7}", length) or not 1 <= int(length) <= limit:
                return self.reply(413, {"error": "Invalid or oversized local request."})
            data = parse_json(self.rfile.read(int(length)).decode("utf-8"))
            if not isinstance(data, dict):
                raise Invalid("Expected a JSON object.")
            # Never assign labels from a stale browser tab to a new study/order.
            if not self.check_context(data.get("study"), data.get("epoch")):
                return self.stale_context()
            reviewer = self.check_reviewer(data.get("reviewer"))
            if path == "/api/feedback/consent":
                return self.reply(200,self.study.set_feedback_consent(reviewer,data.get("enabled"),data.get("version"),
                                                                      data.get("private_analysis"),data.get("public_aggregates")))
            if path == "/api/feedback/retry":
                return self.reply(200,self.study.retry_feedback(reviewer))
            if path == "/api/feedback/remove":
                return self.reply(200,self.study.remove_feedback(reviewer,data.get("confirm")))
            if path == "/api/contribution":
                from contribution import build_package
                self.study.verify_binding()
                package = build_package(self.study.identity, data.get("selected_ids"),
                                        self.study.canonical_records(reviewer),
                                        data.get("contributor_key"), data.get("consent"))
                return self.reply(200, package, headers={"Content-Disposition": 'attachment; filename="contribution.json"'})
            uid = self.check_id(data.get("id"))
            for key in ("heard_left", "heard_right"):
                if key in data and type(data[key]) is not bool:
                    raise Invalid("Optional playback flags must be booleans.")
            revision,feedback = self.study.save(reviewer, uid, data.get("left"), data.get("right"), data.get("note", ""),
                                                data.get("revision"), data.get("note_left", ""), data.get("note_right", ""),
                                                data.get("feedback_enabled",False))
            return self.reply(200, {"ok": True, "revision": revision, "feedback": feedback})
        if path in ("/api/items", "/api/audio", "/api/export", "/api/report", "/api/summary",
                    "/api/adaptive", "/api/feedback/status"):
            params = parse_qs(parts.query, keep_blank_values=True, max_num_fields=5)
            if any(len(v) != 1 for v in params.values()):
                raise Invalid("Duplicate parameter.")
            if path in ("/api/audio", "/api/report", "/api/summary", "/api/export", "/api/adaptive", "/api/feedback/status"):
                if not self.check_context(params.get("study", [None])[0], params.get("epoch", [None])[0]):
                    return self.stale_context()
            reviewer = self.check_reviewer(params.get("reviewer", [None])[0])
            if path == "/api/items":
                return self.reply(200, {"study": self.study.identity, "epoch": self.study.epoch,
                                        "items": self.study.list_items(reviewer)})
            if path == "/api/feedback/status":
                return self.reply(200,self.study.feedback_status(reviewer))
            if path == "/api/adaptive":
                from adaptive import build_priority_report
                self.study.verify_binding()
                hashes = {uid:{side:self.study.fingerprints[item["audio_" + side]][1]
                               for side in ("a","b")} for uid,item in self.study.items.items()}
                report = build_priority_report(self.study.items,self.study.canonical_records(reviewer),
                                               self.study.identity,audio_hashes=hashes)
                return self.reply(200,report)
            if path in ("/api/report", "/api/summary"):
                from analyze import build_review_report
                self.study.verify_binding()
                report = build_review_report(self.study.items, self.study.canonical_records(reviewer), self.study.identity)
                return self.reply(200, report)
            if path == "/api/export":
                return self.reply(200, self.study.export(reviewer), "application/x-ndjson; charset=utf-8",
                                  {"Content-Disposition": 'attachment; filename="ratings.jsonl"'})
            uid, side = self.check_id(params.get("id", [None])[0]), params.get("side", [None])[0]
            if side not in ("left", "right"):
                raise Invalid("Invalid side.")
            with self.study.wave(reviewer, uid, side) as audio:
                size = audio.seek(0, os.SEEK_END)
                audio.seek(0)
                return self.serve_stream(audio, size, "audio/wav", True)
        if not path.startswith("/") or path.startswith("//") or path.startswith("/api/"):
            return self.reply(404, {"error": "Not found."})
        name = "index.html" if path == "/" else path[1:]
        try:
            file = portable_file(self.study.web.resolve(), name, {".html", ".js", ".css", ".svg", ".png", ".ico", ".webp", ".woff2"})
        except (Invalid, OSError, RuntimeError):
            return self.reply(404, {"error": "Not found."})
        mime = {".js": "text/javascript", ".css": "text/css", ".html": "text/html"}.get(file.suffix, mimetypes.guess_type(file.name)[0] or "application/octet-stream")
        return self.serve_file(file, mime)

    @staticmethod
    def check_reviewer(reviewer):
        if not isinstance(reviewer, str) or not REVIEWER.fullmatch(reviewer):
            raise Invalid("Use a pseudonymous reviewer ID (1-96 ASCII letters, digits, _ or -).")
        return reviewer

    def check_id(self, uid):
        if not isinstance(uid, str) or uid not in self.study.items:
            raise Invalid("Unknown item.")
        return uid

    def process(self):
        self.connection.settimeout(15)
        try:
            self.dispatch()
        except (BrokenPipeError, ConnectionResetError, TimeoutError):
            return
        except RevisionConflict:
            self.reply(409, {"error": "A newer rating already exists. Reload before editing.", "code": "revision_conflict"})
        except JournalChanged:
            self.reply(409, {"error": "Ratings journal or lock changed. Stop the server, preserve the files, restore the original or choose a new journal, and restart.",
                             "code": "journal_changed"})
        except StudyChanged:
            self.reply(409, {"error": "Dataset audio changed on disk. Restore the original dataset, restart the server, and reload; use a new journal for changed audio.",
                             "code": "study_changed"})
        except (ValueError, UnicodeError) as err:
            self.reply(400, {"error": str(err)})
        except (OSError,sqlite3.Error):
            self.reply(500, {"error": "Local file unavailable. Check your dataset, feedback state and ratings location."})

    do_HEAD = do_GET = do_POST = process


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", required=True, help="Local UTF-8 manifest.json")
    parser.add_argument("--ratings", help="Private JSONL journal (default: user home, per dataset)")
    parser.add_argument("--port", type=int, default=DEFAULT_PORT)
    parser.add_argument("--version", action="version", version=VERSION)
    parser.add_argument("--feedback-endpoint", help="Optional exact local collector endpoint; disabled by default")
    parser.add_argument("--feedback-token-file", help="Private per-study collector token/config file")
    args = parser.parse_args()
    if not 0 <= args.port <= 65535:
        parser.error("--port must be 0..65535")
    study = None
    try:
        study = Study(args.dataset, args.ratings,args.feedback_endpoint,args.feedback_token_file)
        server = AppServer(("127.0.0.1", args.port), Handler)
        server.study = study
    except (OSError, ValueError, RuntimeError) as err:
        if study is not None:
            study.close()
        parser.exit(2, f"Could not start: {err}\n")
    with study, server:
        print(f"Chechen Speech Check {VERSION}: http://127.0.0.1:{server.server_port}/", flush=True)
        print(f"Items: {len(study.items)}. Private ratings: {study.ratings}", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
