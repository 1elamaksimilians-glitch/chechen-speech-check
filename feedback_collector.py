"""Opt-in feedback collector prototype. Developer-local only (IPv4 loopback).

No public server, TLS deployment, audio, transcript, note or raw ID ingress.
Accepted events are descriptive reviewer feedback, never automatic training.
"""
from __future__ import annotations

import argparse
from collections import deque
from dataclasses import dataclass, field
from datetime import datetime, timezone
import hashlib
import hmac
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
import math
import os
from pathlib import Path
import re
import secrets
import socket
import sqlite3
import time

from contribution import item_key

SCHEMA_VERSION = 1
CONSENT_VERSION = 1
MAX_EVENT_BYTES = 2048
# Transport-only discard for early HTTP rejection, independent of event parsing.
REJECT_DRAIN_BYTES = 16 * 1024
REJECT_DRAIN_SECONDS = 0.25
MAX_CONFIG_BYTES = 65536
MAX_REVISION = 2 ** 31 - 1
APPLICATION_ID = 0x43534346  # CSCF
RATING_FIELDS = {"schema_version", "kind", "study", "contributor", "item_key",
                 "revision", "a", "b", "event_id", "consent"}
REVOKE_FIELDS = {"schema_version", "kind", "study", "contributor", "event_id", "consent"}
CONSENT_FIELDS = {"version", "private_analysis", "public_aggregates"}
LABELS = ("correct", "incorrect", "skip")
CONFIG_FIELDS = {"schema_version", "studies"}
CONFIG_STUDY_FIELDS = {"manifest", "study", "token"}


def _exact(value, fields):
    if not isinstance(value, dict) or set(value) != fields:
        raise ValueError("Unexpected or missing schema fields")
    return value


def _hex(value, n=64):
    if not isinstance(value, str) or len(value) != n or any(c not in "0123456789abcdef" for c in value):
        raise ValueError("Invalid lowercase hexadecimal identifier")
    return value


def _object(pairs):
    out = {}
    for key, value in pairs:
        if key in out:
            raise ValueError("Duplicate JSON key")
        out[key] = value
    return out


def _bad_constant(value):
    raise ValueError("Invalid JSON numeric constant")


def _json(raw):
    try:
        # A UTF-8 BOM is not emitted by the sender and not needed on the wire.
        return json.loads(raw.decode("utf-8"), object_pairs_hook=_object, parse_constant=_bad_constant)
    except (ValueError, RecursionError, UnicodeError):
        raise ValueError("Invalid JSON") from None


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True,
                      allow_nan=False).encode("ascii")


def make_event_id(event_without_id):
    """Stable content address. Caller must omit event_id itself."""
    if not isinstance(event_without_id, dict) or "event_id" in event_without_id:
        raise ValueError("Event ID must not be included in the hash input")
    return hashlib.sha256(b"csc-feedback-event-v1\0" + canonical(event_without_id)).hexdigest()


def scoped_contributor(study, client_key):
    """Compatible with v0.2 item/package domains; never send client_key."""
    study = _hex(study)
    key = _hex(client_key, 32)
    return hashlib.sha256(b"csc-contribution-v1\0" + bytes.fromhex(study) +
                          bytes.fromhex(key)).hexdigest()


def validate_event(value):
    """Strict allowlist, including consent and content-derived id."""
    if not isinstance(value, dict) or value.get("kind") not in ("rating", "revoke"):
        raise ValueError("Unsupported event kind")
    kind = value["kind"]
    _exact(value, RATING_FIELDS if kind == "rating" else REVOKE_FIELDS)
    if type(value["schema_version"]) is not int or value["schema_version"] != SCHEMA_VERSION:
        raise ValueError("Unsupported event schema")
    for field in ("study", "contributor", "event_id"):
        _hex(value[field])
    consent = _exact(value["consent"], CONSENT_FIELDS)
    if type(consent["version"]) is not int or consent["version"] != CONSENT_VERSION:
        raise ValueError("Unsupported consent version")
    if type(consent["private_analysis"]) is not bool or type(consent["public_aggregates"]) is not bool:
        raise ValueError("Explicit Boolean consent required")
    if kind == "rating":
        if consent["private_analysis"] is not True:
            raise ValueError("Rating requires explicit opt-in")
        _hex(value["item_key"])
        rev = value["revision"]
        if type(rev) is not int or not 1 <= rev <= MAX_REVISION:
            raise ValueError("Invalid revision")
        for field in ("a", "b"):
            if value[field] not in LABELS:
                raise ValueError("Invalid review label")
    elif consent["private_analysis"] is not False or consent["public_aggregates"] is not False:
        raise ValueError("Revocation must withdraw both consent scopes")
    event_without_id = {k: v for k, v in value.items() if k != "event_id"}
    expected = make_event_id(event_without_id)
    if not hmac.compare_digest(value["event_id"], expected):
        raise ValueError("Event ID mismatch")
    return value


@dataclass(frozen=True)
class AllowedStudy:
    manifest: Path
    digest: str
    lookup: dict
    token: str = field(repr=False)


def _load_study(manifest, claimed_digest=None, token=None):
    # Lazy import avoids a server -> sender -> protocol -> server import cycle.
    from server import _load_dataset
    path, items, digest, _ = _load_dataset(manifest)
    if claimed_digest is not None and _hex(claimed_digest) != digest:
        raise ValueError("Configured study digest differs from the exact local manifest and WAV content")
    lookup = {item_key(digest, uid): uid for uid in items}
    if len(lookup) != len(items):
        raise ValueError("Study item-key collision")
    return AllowedStudy(path, digest, lookup, _hex(token) if token is not None else "")


def load_config(path):
    path = Path(path).expanduser().resolve(strict=True)
    with path.open("rb") as f:
        raw = f.read(MAX_CONFIG_BYTES + 1)
    if len(raw) > MAX_CONFIG_BYTES:
        raise ValueError("Config too large")
    config = _exact(_json(raw), CONFIG_FIELDS)
    if type(config["schema_version"]) is not int or config["schema_version"] != SCHEMA_VERSION:
        raise ValueError("Unsupported config schema")
    if not isinstance(config["studies"], list) or not 1 <= len(config["studies"]) <= 64:
        raise ValueError("Config requires 1..64 explicitly allowed studies")
    result = {}
    tokens = set()
    for entry in config["studies"]:
        entry = _exact(entry, CONFIG_STUDY_FIELDS)
        if not isinstance(entry["manifest"], str) or not entry["manifest"].strip():
            raise ValueError("Missing local manifest path")
        study = _load_study(path.parent / entry["manifest"], entry["study"], entry["token"])
        if study.digest in result or study.token in tokens:
            raise ValueError("Duplicate study or reused per-study token")
        result[study.digest] = study
        tokens.add(study.token)
    return result


def _new_private_file(path, data):
    """Never overwrite a file. POSIX mode 0600; Windows inherits directory ACL."""
    path = Path(path).expanduser().absolute()
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        with os.fdopen(fd, "wb") as file:
            file.write(data)
            file.flush()
            os.fsync(file.fileno())
    except BaseException:
        # Only the exact file just exclusively created by this invocation.
        path.unlink(missing_ok=True)
        raise


def init_config(dataset, out):
    study = _load_study(dataset)
    config = {"schema_version": SCHEMA_VERSION,
              "studies": [{"manifest": str(study.manifest), "study": study.digest,
                           "token": secrets.token_hex(32)}]}
    _new_private_file(out, json.dumps(config, ensure_ascii=False, indent=2).encode("utf-8") + b"\n")
    return study.digest


def _stamp():
    return datetime.now(timezone.utc).isoformat()


class CollectorStore:
    """Only study-scoped pseudonyms and opaque item keys at rest, not content."""

    def __init__(self, path, *, create=False):
        self.path = Path(path).expanduser().absolute()
        if self.path.is_symlink() or self.path.exists() and not self.path.is_file():
            raise ValueError("Collector DB must be a separate regular file")
        if not self.path.exists():
            if not create:
                raise ValueError("Collector DB does not exist")
            _new_private_file(self.path, b"")
        self.conn = sqlite3.connect(str(self.path), timeout=5)
        self.conn.row_factory = sqlite3.Row
        try:
            self.conn.execute("PRAGMA foreign_keys=ON")
            # Reduce residual deleted label contents within main DB pages.
            # Not a promise of forensic deletion or backup/export erasure.
            self.conn.execute("PRAGMA secure_delete=ON")
            app = self.conn.execute("PRAGMA application_id").fetchone()[0]
            ver = self.conn.execute("PRAGMA user_version").fetchone()[0]
            tables = {r[0] for r in self.conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table'")}
            if app == 0 and ver == 0 and not tables and create:
                self.conn.executescript(f"""
                    BEGIN IMMEDIATE;
                    CREATE TABLE contributors (
                        study TEXT NOT NULL, contributor TEXT NOT NULL,
                        version INTEGER NOT NULL, public_aggregates INTEGER NOT NULL,
                        created_at TEXT NOT NULL, revoked_at TEXT,
                        PRIMARY KEY (study, contributor)
                    );
                    CREATE TABLE events (
                        event_id TEXT PRIMARY KEY, study TEXT NOT NULL,
                        contributor TEXT NOT NULL, kind TEXT NOT NULL,
                        item_key TEXT, revision INTEGER, received_at TEXT NOT NULL,
                        FOREIGN KEY (study, contributor) REFERENCES contributors(study, contributor)
                    );
                    CREATE TABLE ratings (
                        study TEXT NOT NULL, contributor TEXT NOT NULL, item_key TEXT NOT NULL,
                        revision INTEGER NOT NULL, a TEXT NOT NULL, b TEXT NOT NULL,
                        event_id TEXT NOT NULL, received_at TEXT NOT NULL,
                        PRIMARY KEY (study, contributor, item_key),
                        FOREIGN KEY (study, contributor) REFERENCES contributors(study, contributor),
                        FOREIGN KEY (event_id) REFERENCES events(event_id)
                    );
                    PRAGMA application_id={APPLICATION_ID};
                    PRAGMA user_version={SCHEMA_VERSION};
                    COMMIT;
                """)
            elif app != APPLICATION_ID or ver != SCHEMA_VERSION or tables != {"contributors", "events", "ratings"}:
                raise ValueError("Not a compatible collector database; preserve it and select a fresh path")
        except BaseException:
            self.conn.close()
            raise

    def close(self):
        self.conn.close()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()

    def ingest(self, study, event):
        """One transaction. Returns (HTTP status, protocol result)."""
        event = validate_event(event)
        if study.digest != event["study"]:
            raise ValueError("Study not allowed")
        kind = event["kind"]
        if kind == "rating" and event["item_key"] not in study.lookup:
            raise ValueError("Unknown study item key")
        keys = (study.digest, event["contributor"])
        event_id = event["event_id"]
        # A receiver-managed time is not claimed to be review time.
        stamp = _stamp()
        permission = int(event["consent"]["public_aggregates"])
        with self.conn:
            self.conn.execute("BEGIN IMMEDIATE")
            existing = self.conn.execute(
                "SELECT * FROM contributors WHERE study=? AND contributor=?", keys).fetchone()
            duplicate = self.conn.execute(
                "SELECT 1 FROM events WHERE event_id=?", (event_id,)).fetchone()
            # A delayed/retried rating must never reactivate a revoked key.
            if kind == "rating" and existing is not None and existing["revoked_at"] is not None:
                return 410, {"status": "revoked", "event_id": event_id}
            if duplicate:
                return 200, {"status": "duplicate", "event_id": event_id}
            if kind == "revoke":
                if existing is None:
                    self.conn.execute(
                        "INSERT INTO contributors VALUES (?,?,?,?,?,?)",
                        (*keys, CONSENT_VERSION, 0, stamp, stamp))
                else:
                    self.conn.execute(
                        "UPDATE contributors SET public_aggregates=0, revoked_at=COALESCE(revoked_at,?) "
                        "WHERE study=? AND contributor=?", (stamp, *keys))
                self.conn.execute("DELETE FROM ratings WHERE study=? AND contributor=?", keys)
                # A deterministic event hash could reveal a low-entropy label
                # by trial if all other event fields are known. Drop prior
                # rating hashes on withdrawal too. The revoked-key tombstone
                # alone prevents delayed retries from reactivating them.
                self.conn.execute("DELETE FROM events WHERE study=? AND contributor=? AND kind='rating'", keys)
                self.conn.execute(
                    "INSERT INTO events VALUES (?,?,?,?,?,?,?)",
                    (event_id, *keys, "revoke", None, None, stamp))
                return 200, {"status": "accepted", "event_id": event_id}
            if existing is not None and (
                    existing["version"] != CONSENT_VERSION or existing["public_aggregates"] != permission):
                # Changing scope requires separate opt-out/new pseudonym. A
                # delayed event cannot silently broaden consent.
                return 409, {"status": "conflict", "event_id": event_id}
            item = event["item_key"]
            revision = event["revision"]
            latest = self.conn.execute(
                "SELECT revision FROM ratings WHERE study=? AND contributor=? AND item_key=?",
                (*keys, item)).fetchone()
            if latest is not None and latest["revision"] >= revision:
                return 409, {"status": "stale" if latest["revision"] > revision else "conflict",
                             "event_id": event_id}
            if existing is None:
                self.conn.execute("INSERT INTO contributors VALUES (?,?,?,?,?,?)",
                                  (*keys, CONSENT_VERSION, permission, stamp, None))
            self.conn.execute("INSERT INTO events VALUES (?,?,?,?,?,?,?)",
                              (event_id, *keys, "rating", item, revision, stamp))
            # The event ledger stores metadata, not copies of superseded labels.
            self.conn.execute("""
                INSERT INTO ratings VALUES (?,?,?,?,?,?,?,?)
                ON CONFLICT(study,contributor,item_key) DO UPDATE SET
                    revision=excluded.revision,a=excluded.a,b=excluded.b,
                    event_id=excluded.event_id,received_at=excluded.received_at
                """, (*keys, item, revision, event["a"], event["b"], event_id, stamp))
            return 200, {"status": "accepted", "event_id": event_id}

    def status(self, studies):
        summaries = []
        for digest, study in sorted(studies.items()):
            # No individual identifiers, raw local item IDs or secrets.
            persons = self.conn.execute("""
                SELECT COUNT(*) AS contributors,
                COALESCE(SUM(revoked_at IS NOT NULL),0) AS revoked
                FROM contributors WHERE study=?""", (digest,)).fetchone()
            labels = self.conn.execute("""
                SELECT COUNT(*) AS latest_rows,
                COALESCE(SUM(r.a<>'skip' AND r.b<>'skip'),0) AS complete_pairs,
                COALESCE(SUM(c.public_aggregates=1),0) AS aggregate_permission_rows
                FROM ratings r JOIN contributors c USING(study,contributor)
                WHERE r.study=? AND c.revoked_at IS NULL""", (digest,)).fetchone()
            count = self.conn.execute("SELECT COUNT(*) FROM events WHERE study=?", (digest,)).fetchone()[0]
            summaries.append({"study": digest, "manifest_items": len(study.lookup),
                              "active_contributor_keys": persons["contributors"] - persons["revoked"],
                              "revoked_contributor_keys": persons["revoked"],
                              "accepted_event_metadata_rows": count,
                              **dict(labels),
                              "incomplete_or_skip_rows": labels["latest_rows"] - labels["complete_pairs"]})
        return {"schema_version": SCHEMA_VERSION, "local_only": True, "studies": summaries,
                "interpretation": "Counts of study-scoped pseudonyms and latest observations, not verified unique people or model improvements."}

    def export_rows(self, study, *, aggregate_permission_only=False):
        # A local materialized snapshot. Revocation cannot recall copies already exported.
        cur = self.conn.execute("""
            SELECT r.*,c.version,c.public_aggregates
            FROM ratings r JOIN contributors c USING(study,contributor)
            WHERE r.study=? AND c.revoked_at IS NULL AND (?=0 OR c.public_aggregates=1)
            ORDER BY r.contributor,r.item_key""", (study.digest, int(aggregate_permission_only)))
        for r in cur:
            uid = study.lookup.get(r["item_key"])
            if uid is None:
                raise ValueError("Collector data cannot be mapped to this exact study")
            yield {"reviewer": "feedback-" + r["contributor"], "id": uid,
                   "a": r["a"], "b": r["b"], "timestamp": r["received_at"],
                   "study": study.digest, "revision": r["revision"], "event_id": r["event_id"],
                   "source": "automatic_opt_in_feedback",
                   "timestamp_origin": "collector_receipt",
                   "consent": {"version": r["version"], "private_analysis": True,
                               "public_aggregates": bool(r["public_aggregates"])}}


def build_live_report(store, study):
    """Immediate on-demand retest ranking; no export/import, no model changes."""
    from server import _load_dataset
    from adaptive import build_priority_report
    _, items, digest, fingerprints = _load_dataset(study.manifest)
    if digest != study.digest:
        raise ValueError("Study changed; restore the exact manifest and WAV content")
    audio_hashes = {uid: {s: fingerprints[item["audio_" + s]][1] for s in ("a", "b")}
                    for uid, item in items.items()}
    active_votes = list(store.export_rows(study))
    result = build_priority_report(items, active_votes, digest, audio_hashes=audio_hashes)
    return {"schema_version": SCHEMA_VERSION, "kind": "private_live_feedback_priority_report",
            "study": digest, "private": True, "active_latest_rows": len(active_votes),
            "model_changed": False, "production_approval": False, "ranking": result}

class RateLimiter:
    def __init__(self, per_minute=120):
        if type(per_minute) is not int or not 1 <= per_minute <= 10000:
            raise ValueError("Invalid rate limit")
        self.per_minute = per_minute
        self.window = deque()

    def delay(self, now=None):
        now = time.monotonic() if now is None else now
        while self.window and now - self.window[0] >= 60:
            self.window.popleft()
        if len(self.window) >= self.per_minute:
            return max(1, math.ceil(60 - (now - self.window[0])))
        self.window.append(now)
        return 0


class CollectorHTTPServer(HTTPServer):
    """Single worker, bounded request body and socket timeout, loopback only."""
    allow_reuse_address = True

    def __init__(self, port, store, studies, per_minute=120):
        if type(port) is not int or not 0 <= port <= 65535:
            raise ValueError("Invalid loopback port")
        self.store = store
        self.studies = studies
        self.rate = RateLimiter(per_minute)
        super().__init__(("127.0.0.1", port), Handler)

    def get_request(self):
        conn, address = super().get_request()
        conn.settimeout(4.0)
        return conn, address

    def handle_error(self, request, client_address):
        # Do not log request data, headers, token, or payload, even on disconnect.
        pass


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.0"
    server_version = "ChechenSpeechCheckFeedback"
    sys_version = ""

    def log_message(self, format, *args):
        pass

    def _reply(self, status, value, retry_after=None):
        self.close_connection = True
        payload = canonical(value) + b"\n"
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Connection", "close")
        self.send_header("Content-Length", str(len(payload)))
        if retry_after is not None:
            self.send_header("Retry-After", str(retry_after))
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(payload)

    def _reject_unread(self, status, value, retry_after=None):
        """Send the rejection before closing a socket with an unread request.

        Winsock can reset such a connection before a client receives the
        HTTP status. Send and half-close the complete response, then discard
        only a bounded amount of pending input. Bytes already prefetched by
        rfile are out of the kernel receive queue; never parse or ingest any
        rejected body. Both a deadline and a byte cap bound the single worker.
        """
        self._reply(status, value, retry_after)
        self.wfile.flush()
        try:
            self.connection.shutdown(socket.SHUT_WR)
            deadline = time.monotonic() + REJECT_DRAIN_SECONDS
            remaining = REJECT_DRAIN_BYTES
            while remaining:
                timeout = deadline - time.monotonic()
                if timeout <= 0:
                    break
                self.connection.settimeout(timeout)
                chunk = self.connection.recv(min(4096, remaining))
                if not chunk:
                    break
                remaining -= len(chunk)
        except OSError:
            # The response is already sent. An uncooperative or disconnected
            # peer is not allowed to delay the collector beyond the limits.
            pass

    def do_GET(self):
        self._reject_unread(405, {"status": "method_not_allowed"})

    do_HEAD = do_GET
    do_OPTIONS = do_GET

    def do_POST(self):
        delay = self.server.rate.delay()
        if delay:
            return self._reject_unread(429, {"status": "rate_limited"}, delay)
        # Exact IPv4 loopback host avoids DNS-rebinding-style browser origins.
        if (self.path != "/v1/events" or self.headers.get_all("Host") !=
                [f"127.0.0.1:{self.server.server_port}"] or self.headers.get("Origin") is not None):
            return self._reject_unread(404, {"status": "not_found"})
        auth = self.headers.get_all("Authorization")
        if not auth or len(auth) != 1 or not re.fullmatch(r"Bearer [0-9a-f]{64}", auth[0]):
            return self._reject_unread(401, {"status": "unauthorized"})
        if self.headers.get("Transfer-Encoding") is not None:
            return self._reject_unread(400, {"status": "invalid_request"})
        lengths = self.headers.get_all("Content-Length")
        if not lengths or len(lengths) != 1 or not re.fullmatch(r"[0-9]{1,10}", lengths[0]):
            return self._reject_unread(400, {"status": "invalid_request"})
        length = int(lengths[0])
        if length > MAX_EVENT_BYTES:
            return self._reject_unread(413, {"status": "too_large"})
        if self.headers.get_all("Content-Type") not in (["application/json"], ["application/json; charset=utf-8"]):
            return self._reject_unread(415, {"status": "unsupported_media_type"})
        try:
            raw = self.rfile.read(length)
            if len(raw) != length:
                return self._reject_unread(400, {"status": "invalid_request"})
            event = validate_event(_json(raw))
        except (ValueError, TimeoutError, OSError):
            return self._reject_unread(400, {"status": "invalid_event"})
        study = self.server.studies.get(event["study"])
        if study is None or not hmac.compare_digest(auth[0][len("Bearer "):], study.token):
            return self._reply(401, {"status": "unauthorized"})
        try:
            status, result = self.server.store.ingest(study, event)
        except ValueError:
            return self._reply(400, {"status": "invalid_event"})
        except sqlite3.Error:
            return self._reply(503, {"status": "unavailable"}, 1)
        return self._reply(status, result)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    init = sub.add_parser("init-config", help="Generate a NEW local config for an exact study; never print token")
    init.add_argument("--dataset", required=True)
    init.add_argument("--out", required=True)
    serve = sub.add_parser("serve", help="Run the developer-local collector on IPv4 loopback ONLY")
    status = sub.add_parser("status", help="Show developer-local aggregate counts")
    export = sub.add_parser("export", help="Create a new PRIVATE curator JSONL snapshot; do not share raw rows")
    report = sub.add_parser("report", help="Build an immediate PRIVATE retest ranking from active collector rows")
    for p in (serve, status, export, report):
        p.add_argument("--config", required=True, help="Local secret config; do not commit")
        p.add_argument("--db", required=True, help="Local private SQLite database")
    serve.add_argument("--port", type=int, default=8770)
    serve.add_argument("--rate-per-minute", type=int, default=120)
    report.add_argument("--study", required=True)
    report.add_argument("--out", help="Create a new private JSON report instead of stdout")
    export.add_argument("--study", required=True)
    export.add_argument("--out", required=True)
    export.add_argument("--aggregate-permission-only", action="store_true",
                        help="Filter by separate aggregate consent; raw exported rows remain PRIVATE")
    args = parser.parse_args(argv)
    try:
        if args.command == "init-config":
            digest = init_config(args.dataset, args.out)
            print(json.dumps({"study": digest, "config_created": True,
                              "token_printed": False, "local_only": True}))
            return 0
        studies = load_config(args.config)
        # No writes to a manifest/config/other source if a DB path is mistaken.
        if Path(args.db).expanduser().resolve() in {
                Path(args.config).expanduser().resolve(), *(s.manifest for s in studies.values())}:
            raise ValueError("Collector DB path overlaps an input")
        with CollectorStore(args.db, create=args.command == "serve") as store:
            if args.command == "serve":
                with CollectorHTTPServer(args.port, store, studies, args.rate_per_minute) as httpd:
                    print(f"Feedback collector prototype: http://127.0.0.1:{httpd.server_port}/v1/events", flush=True)
                    print("Local only; no public TLS server. No secret/request logging.", flush=True)
                    try:
                        httpd.serve_forever()
                    except KeyboardInterrupt:
                        pass
            elif args.command == "status":
                print(json.dumps(store.status(studies), ensure_ascii=True, indent=2))
            elif args.command == "report":
                digest = _hex(args.study)
                if digest not in studies:
                    raise ValueError("Study is not configured")
                value = build_live_report(store, studies[digest])
                raw = json.dumps(value, ensure_ascii=True, indent=2).encode("utf-8") + b"\n"
                if args.out:
                    _new_private_file(args.out, raw)
                    print(json.dumps({"study": digest, "private_report_created": True,
                                      "model_changed": False}))
                else:
                    print(raw.decode("ascii"), end="")
            elif args.command == "export":
                digest = _hex(args.study)
                if digest not in studies:
                    raise ValueError("Study is not configured")
                # Explicit new output; do not overwrite local reviewer journal or prior snapshot.
                rows = list(store.export_rows(studies[digest], aggregate_permission_only=args.aggregate_permission_only))
                raw = b"".join(canonical(r) + b"\n" for r in rows)
                _new_private_file(args.out, raw)
                print(json.dumps({"rows": len(rows), "study": digest, "private_snapshot": True,
                                  "aggregate_permission_only": args.aggregate_permission_only,
                                  "revocation_can_recall_exported_copies": False}))
    except (ValueError, RuntimeError, OSError, sqlite3.Error) as err:
        # Never echo config fields, tokens, request contents or SQL values.
        parser.exit(2, f"Collector operation failed ({type(err).__name__}); check local paths, schema and permissions.\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

