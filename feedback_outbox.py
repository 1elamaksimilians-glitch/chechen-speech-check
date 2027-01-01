"""Private, optional loopback feedback outbox.

Local ratings always remain authoritative. There is no network on import or
when transport is not explicitly configured. Consent applies to future paired
saves only; a browser must also affirm current intent on each save.
"""
from __future__ import annotations

import datetime as dt
import hashlib
import http.client
import json
import os
from pathlib import Path
import re
import secrets
import sqlite3
import stat
import threading
import time
from urllib.parse import urlsplit

from contribution import item_key

CONSENT_VERSION = 1
APP_ID = 0x43534642  # CSFB private feedback queue
DB_VERSION = 1
LABELS = ("correct", "incorrect", "skip")
MAX_ATTEMPTS = 5
MAX_BACKOFF = 60.0
TIMEOUT = 2.0
MAX_RESPONSE = 4096
MAX_TOKEN_FILE = 1024 * 1024
HEX32 = re.compile(r"[a-f0-9]{32}\Z")
HEX64 = re.compile(r"[a-f0-9]{64}\Z")


def utc_now():
    return dt.datetime.now(dt.timezone.utc).isoformat()


def wire_bytes(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True,
                      allow_nan=False).encode("ascii")


def make_event_id(event_without_id):
    return hashlib.sha256(b"csc-feedback-event-v1\0" + wire_bytes(event_without_id)).hexdigest()


def scoped_contributor(study, client_key):
    if not HEX64.fullmatch(study) or not HEX32.fullmatch(client_key):
        raise ValueError("Invalid contributor scope.")
    return hashlib.sha256(b"csc-contribution-v1\0" + bytes.fromhex(study) +
                          bytes.fromhex(client_key)).hexdigest()


def with_event_id(event):
    return dict(event, event_id=make_event_id(event))


class Transport:
    """One exact HTTP endpoint, explicitly configured for the local prototype."""
    def __init__(self, endpoint, token):
        if not isinstance(endpoint, str) or not isinstance(token, str) or not HEX64.fullmatch(token):
            raise ValueError("Feedback requires an endpoint and private 64-hex token.")
        parts = urlsplit(endpoint)
        port = parts.port
        if (parts.scheme != "http" or parts.hostname != "127.0.0.1" or not port or
                parts.netloc != f"127.0.0.1:{port}" or parts.path != "/v1/events" or
                parts.query or parts.fragment or parts.username is not None or
                parts.password is not None or endpoint != f"http://127.0.0.1:{port}/v1/events"):
            raise ValueError("Prototype feedback endpoint must be exact http://127.0.0.1:PORT/v1/events.")
        self.endpoint = endpoint
        self.port = port
        self._token = token
        # A token change requires fresh consent; the raw bearer is never persisted.
        self.recipient = hashlib.sha256(b"csc-recipient-v1\0" + token.encode("ascii")).hexdigest()

    def send(self, payload):
        """Return (outcome, safe status); never follow redirects or use a proxy."""
        from feedback_collector import validate_event
        try:
            validate_event(payload)
        except ValueError:
            return "error","Invalid internal feedback payload; no send."
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=TIMEOUT)
        try:
            body = wire_bytes(payload)
            conn.request("POST", "/v1/events", body=body, headers={
                "Content-Type": "application/json",
                "Authorization": "Bearer " + self._token,
                "Connection": "close",
            })
            resp = conn.getresponse()
            raw = resp.read(MAX_RESPONSE + 1)
            if len(raw) > MAX_RESPONSE:
                return "error", "Collector returned an oversized response."
            try:
                result = json.loads(raw.decode("utf-8"))
            except (ValueError, UnicodeError):
                result = {}
            ack = isinstance(result, dict) and result.get("event_id") == payload["event_id"]
            status = result.get("status") if isinstance(result, dict) else None
            if resp.status == 200 and ack and status in ("accepted", "duplicate"):
                return "sent", None
            if resp.status == 409 and ack and status == "stale":
                return "cancelled", "A newer revision already superseded this event."
            if resp.status == 410 and ack and status == "revoked":
                return "revoked", "Collector reports this contributor scope revoked."
            if resp.status in (408, 429) or 500 <= resp.status < 600:
                return "retry", "Collector temporarily unavailable."
            return "error", "Collector did not confirm the event."
        except (OSError, http.client.HTTPException):
            return "retry", "Collector unreachable; rating remains saved locally."
        finally:
            conn.close()


def load_transport(endpoint, token_file, study):
    if endpoint is None and token_file is None:
        return None
    if not endpoint or not token_file:
        raise ValueError("Supply both --feedback-endpoint and --feedback-token-file, or neither.")
    path = Path(token_file).expanduser()
    if not path.is_file() or path.stat().st_size > MAX_TOKEN_FILE:
        raise ValueError("Feedback token file missing or oversized.")
    text = path.read_text(encoding="utf-8-sig").strip()
    if HEX64.fullmatch(text):
        token = text
    else:
        try:
            config = json.loads(text)
            if type(config.get("schema_version")) is not int or config["schema_version"] != 1:
                raise ValueError
            matches = [row for row in config["studies"] if isinstance(row, dict) and row.get("study") == study]
            if len(matches) != 1:
                raise ValueError
            token = matches[0]["token"]
        except (ValueError, TypeError, KeyError, AttributeError):
            raise ValueError("Token file must contain one 64-hex token or a matching collector configuration.") from None
    return Transport(endpoint, token)


def empty_status(configured=False, destination=None, last_error=None):
    counts = dict(pending=0, sent=0, error=0, cancelled=0)
    return dict(configured=configured, destination=destination,
                consent=dict(active=False, stored_active=False, version=CONSENT_VERSION,
                             private_analysis=False, public_aggregates=False, updated_at=None),
                counts=counts, latest_by_item={}, last_error=last_error,
                removal=dict(counts, other_destinations=0, eligible_scopes=0))


class FeedbackOutbox:
    """SQLite stores consent and delivery state adjacent to the private journal.

    The caller holds the journal's exclusive OS lease. A raw journal scope
    marker on a completed post-consent rating permits crash reconciliation.
    That marker alone is never permission: the corresponding active local
    consent record must also exist and match the reviewer/study.
    """
    def __init__(self, journal_path, study, transport=None):
        if not isinstance(study,str) or not HEX64.fullmatch(study):
            raise ValueError("Invalid study digest.")
        self.journal_path = Path(journal_path).resolve()
        self.path = self.journal_path.with_name(self.journal_path.name + ".feedback.sqlite3")
        self.study = study
        self.transport = transport
        self.mu = threading.RLock()
        self.gate = threading.Lock()
        self.wake = threading.Event()
        self.closing = threading.Event()
        self.worker = None
        self.preflight = None
        self.last_error = None
        self.db = None
        if self.path.is_symlink():
            raise ValueError("Feedback state must be a regular private file.")
        try:
            # SQLite creates files using the process umask; pre-create privately.
            flags = os.O_RDWR | getattr(os, "O_NOFOLLOW", 0)
            try:
                fd = os.open(self.path,flags | os.O_CREAT | os.O_EXCL,0o600)
                created = True
            except FileExistsError:
                fd = os.open(self.path,flags)
                created = False
            try:
                info = os.fstat(fd)
                named = self.path.lstat()
                if (not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or
                        (info.st_dev, info.st_ino) != (named.st_dev, named.st_ino)):
                    raise ValueError("Feedback state file identity invalid.")
                self.file_identity = info.st_dev, info.st_ino
            finally:
                os.close(fd)
            if not created:
                # A foreign adjacent database must not receive schema or other
                # writes. Verify its application/schema/study read-only first.
                ro = sqlite3.connect(self.path.as_uri() + "?mode=ro",uri=True,timeout=2.0)
                try:
                    self._validate_db(ro)
                finally:
                    ro.close()
            self.check_file()
            self.db = sqlite3.connect(self.path, timeout=2.0, check_same_thread=False)
            self.db.row_factory = sqlite3.Row
            if not created:
                self._validate_db(self.db)
            self.db.execute("PRAGMA foreign_keys=ON")
            self.db.execute("PRAGMA synchronous=FULL")
            with self.db:
                if created:
                    self.db.executescript(f"""
                    BEGIN IMMEDIATE;
                    PRAGMA application_id={APP_ID};
                    PRAGMA user_version={DB_VERSION};
                    CREATE TABLE meta (
                        key TEXT PRIMARY KEY, value TEXT NOT NULL
                    );
                    CREATE TABLE scopes (
                        scope TEXT PRIMARY KEY, reviewer TEXT NOT NULL, study TEXT NOT NULL,
                        destination TEXT NOT NULL, recipient TEXT NOT NULL,
                        contributor TEXT NOT NULL UNIQUE,
                        consent_version INTEGER NOT NULL CHECK(consent_version=1),
                        private_analysis INTEGER NOT NULL CHECK(private_analysis=1),
                        aggregates INTEGER NOT NULL CHECK(aggregates IN (0,1)),
                        active INTEGER NOT NULL CHECK(active IN (0,1)),
                        created_at TEXT NOT NULL, updated_at TEXT NOT NULL
                    );
                    CREATE UNIQUE INDEX one_active_scope
                        ON scopes(reviewer,study) WHERE active=1;
                    CREATE TABLE events (
                        seq INTEGER PRIMARY KEY AUTOINCREMENT,
                        event_id TEXT NOT NULL UNIQUE,
                        scope TEXT NOT NULL REFERENCES scopes(scope),
                        kind TEXT NOT NULL CHECK(kind IN ('rating','revoke')),
                        uid TEXT, revision INTEGER, payload TEXT NOT NULL,
                        status TEXT NOT NULL CHECK(status IN ('pending','sending','sent','error','cancelled')),
                        attempts INTEGER NOT NULL DEFAULT 0, cycle_attempts INTEGER NOT NULL DEFAULT 0,
                        transport_attempted INTEGER NOT NULL DEFAULT 0,
                        next_at REAL NOT NULL DEFAULT 0, last_error TEXT
                    );
                    CREATE INDEX queue_pending ON events(status,next_at,seq);
                    INSERT INTO meta VALUES('study','{self.study}');
                    COMMIT;
                """)
                    self._validate_db(self.db)
                # A crash may interrupt an attempt after remote acceptance. The
                # same event_id makes an explicitly authorized retry idempotent.
                self.db.execute("""UPDATE events SET status='cancelled', last_error='Sharing stopped.'
                    WHERE kind='rating' AND status IN ('pending','sending','error')
                    AND scope IN (SELECT scope FROM scopes WHERE active=0)""")
                self.db.execute("UPDATE events SET status='pending',next_at=0 WHERE status='sending'")
        except BaseException:
            if self.db is not None:
                self.db.close()
                self.db = None
            raise

    def _validate_db(self,db):
        if (db.execute("PRAGMA application_id").fetchone()[0] != APP_ID or
                db.execute("PRAGMA user_version").fetchone()[0] != DB_VERSION):
            raise ValueError("Existing feedback state is not a recognized database.")
        tables = {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        expected = {"meta","scopes","events","sqlite_sequence"}
        if tables != expected:
            raise ValueError("Feedback state schema does not match.")
        cols = {"meta":{"key","value"},
                "scopes":{"scope","reviewer","study","destination","recipient","contributor","consent_version",
                          "private_analysis","aggregates","active","created_at","updated_at"},
                "events":{"seq","event_id","scope","kind","uid","revision","payload","status","attempts",
                          "cycle_attempts","transport_attempted","next_at","last_error"}}
        for name,allowed in cols.items():
            if {r[1] for r in db.execute(f"PRAGMA table_info({name})")} != allowed:
                raise ValueError("Feedback state column schema does not match.")
        prior = db.execute("SELECT value FROM meta WHERE key='study'").fetchone()
        if prior is None or prior[0] != self.study:
            raise ValueError("Feedback state is bound to another study.")

    def check_file(self):
        info = self.path.lstat()
        if (not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or
                (info.st_dev, info.st_ino) != self.file_identity):
            raise ValueError("Feedback state changed; no further sends.")

    def _active(self, reviewer):
        return self.db.execute("SELECT * FROM scopes WHERE reviewer=? AND study=? AND active=1",
                               (reviewer, self.study)).fetchone()

    def _matches(self, scope):
        return (scope is not None and self.transport is not None and
                scope["destination"] == self.transport.endpoint and scope["recipient"] == self.transport.recipient)

    def marker(self, reviewer):
        """Only effective consent can mark a *new* journal row for feedback."""
        with self.mu:
            self.check_file()
            scope = self._active(reviewer)
            return scope["scope"] if self._matches(scope) else None

    def set_consent(self, reviewer, enabled, version, private_analysis, public_aggregates):
        if (type(enabled) is not bool or type(version) is not int or version != CONSENT_VERSION or
                type(private_analysis) is not bool or type(public_aggregates) is not bool or
                private_analysis != enabled or (not enabled and public_aggregates)):
            raise ValueError("Explicit versioned feedback consent is required.")
        if enabled and self.transport is None:
            raise ValueError("No feedback collector is configured.")
        with self.mu, self.db:
            self.check_file()
            scope = self._active(reviewer)
            if enabled and self._matches(scope):
                if bool(scope["aggregates"]) != public_aggregates:
                    raise ValueError("Stop sharing before choosing a different consent scope.")
                return
            now = utc_now()
            if scope is not None:
                self.db.execute("UPDATE scopes SET active=0,updated_at=? WHERE scope=?", (now, scope["scope"]))
                self.db.execute("""UPDATE events SET status='cancelled',last_error='Sharing stopped.'
                    WHERE scope=? AND kind='rating' AND status IN ('pending','error')""", (scope["scope"],))
            if enabled:
                self.db.execute("INSERT INTO scopes VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
                                (secrets.token_hex(16), reviewer, self.study, self.transport.endpoint,
                                 self.transport.recipient,
                                 scoped_contributor(self.study, secrets.token_hex(16)),
                                 CONSENT_VERSION, 1, int(public_aggregates), 1, now, now))
        self.wake.set()
        if not enabled:
            # No new rating request may begin after this response. An attempt
            # which had already started is allowed to resolve before returning.
            with self.gate:
                pass

    @staticmethod
    def _date_after(timestamp, start):
        try:
            left = dt.datetime.fromisoformat(timestamp)
            right = dt.datetime.fromisoformat(start)
            return left.tzinfo is not None and right.tzinfo is not None and left >= right
        except (ValueError, TypeError):
            return False

    def reconcile(self, records):
        """Insert missing marked rows; not an import/backfill of legacy ratings."""
        inserted = {}
        with self.mu, self.db:
            self.check_file()
            for row in records:
                marker = row.get("feedback_scope")
                if not isinstance(marker, str) or not HEX32.fullmatch(marker):
                    continue
                scope = self.db.execute("SELECT * FROM scopes WHERE scope=? AND reviewer=? AND study=?",
                                        (marker, row.get("reviewer"), self.study)).fetchone()
                if scope is None or row.get("study") != self.study or not scope["active"]:
                    continue
                if not self._date_after(row.get("timestamp"), scope["created_at"]):
                    continue
                if type(row.get("revision")) is not int or row["revision"] < 1:
                    continue
                if row.get("a") not in LABELS or row.get("b") not in LABELS:
                    continue
                event = with_event_id(dict(schema_version=1, kind="rating", study=self.study,
                                           contributor=scope["contributor"], item_key=item_key(self.study,row["id"]),
                                           revision=row["revision"], a=row["a"], b=row["b"],
                                           consent=dict(version=CONSENT_VERSION, private_analysis=True,
                                                        public_aggregates=bool(scope["aggregates"]))))
                self.db.execute("""INSERT OR IGNORE INTO events(event_id,scope,kind,uid,revision,payload,status)
                    VALUES(?,?,?,?,?,?,'pending')""",
                    (event["event_id"], marker, "rating", row["id"], row["revision"], wire_bytes(event).decode("ascii")))
                inserted[(row["reviewer"],row["id"],row["revision"])] = event["event_id"]
        self.wake.set()
        return inserted

    def removal(self, reviewer, confirm):
        """An explicit separate action sends only revocation controls."""
        if confirm is not True:
            raise ValueError("Explicit confirmation of remote removal is required.")
        if self.transport is None:
            raise ValueError("Configure the original collector to request removal.")
        with self.mu, self.db:
            self.check_file()
            if self._active(reviewer) is not None:
                raise ValueError("Stop sharing before requesting remote removal.")
            rows = self.db.execute("""SELECT DISTINCT s.* FROM scopes s JOIN events e ON e.scope=s.scope
                WHERE s.reviewer=? AND s.study=? AND e.kind='rating' AND e.transport_attempted=1""",
                (reviewer,self.study)).fetchall()
            for scope in rows:
                if not self._matches(scope):
                    continue
                event = with_event_id(dict(schema_version=1,kind="revoke",study=self.study,
                                           contributor=scope["contributor"],
                                           consent=dict(version=CONSENT_VERSION,private_analysis=False,public_aggregates=False)))
                self.db.execute("""INSERT OR IGNORE INTO events(event_id,scope,kind,payload,status)
                    VALUES(?,?, 'revoke',?,'pending')""",
                    (event["event_id"],scope["scope"],wire_bytes(event).decode("ascii")))
                # Reconfirming an explicit removal may retry that failed
                # control only; never reactivate any inactive rating event.
                self.db.execute("""UPDATE events SET status='pending',cycle_attempts=0,next_at=0,last_error=NULL
                    WHERE event_id=? AND kind='revoke' AND status='error'""",(event["event_id"],))
        self.wake.set()

    def retry(self, reviewer):
        if self.transport is None:
            raise ValueError("No feedback collector is configured.")
        with self.mu, self.db:
            self.check_file()
            self.db.execute("""UPDATE events SET status='pending',cycle_attempts=0,next_at=0,last_error=NULL
                WHERE status='error' AND scope IN (
                    SELECT scope FROM scopes WHERE reviewer=? AND study=? AND destination=? AND recipient=?
                    AND (active=1 OR events.kind='revoke'))""",
                (reviewer,self.study,self.transport.endpoint,self.transport.recipient))
        self.wake.set()

    def status(self, reviewer):
        with self.mu:
            self.check_file()
            result = empty_status(self.transport is not None,
                                  self.transport.endpoint if self.transport else None,self.last_error)
            active = self._active(reviewer)
            current = self.db.execute("SELECT * FROM scopes WHERE reviewer=? AND study=? ORDER BY created_at DESC LIMIT 1",
                                      (reviewer,self.study)).fetchone()
            result["consent"].update(active=self._matches(active),
                                     stored_active=active is not None,
                                     private_analysis=self._matches(active),
                                     public_aggregates=bool(active["aggregates"]) if self._matches(active) else False,
                                     updated_at=current["updated_at"] if current else None)
            rows = self.db.execute("""SELECT e.* FROM events e JOIN scopes s ON e.scope=s.scope
                                  WHERE s.reviewer=? AND s.study=? ORDER BY e.seq""",
                                   (reviewer,self.study)).fetchall()
            for event in rows:
                status = "pending" if event["status"] == "sending" else event["status"]
                counts = result["counts"] if event["kind"] == "rating" else result["removal"]
                counts[status] += 1
                if event["last_error"] and status in ("error","pending"):
                    result["last_error"] = event["last_error"]
                if event["kind"] == "rating":
                    prev = result["latest_by_item"].get(event["uid"])
                    if prev is None or event["revision"] >= prev["revision"]:
                        result["latest_by_item"][event["uid"]] = dict(revision=event["revision"], status=status)
            scopes = self.db.execute("""SELECT DISTINCT s.* FROM scopes s JOIN events e ON e.scope=s.scope
                WHERE s.reviewer=? AND s.study=? AND e.kind='rating' AND e.transport_attempted=1
                AND NOT EXISTS (SELECT 1 FROM events r WHERE r.scope=s.scope AND r.kind='revoke' AND r.status='sent')""",
                (reviewer,self.study)).fetchall()
            result["removal"]["eligible_scopes"] = sum(self._matches(s) for s in scopes)
            result["removal"]["other_destinations"] = sum(not self._matches(s) for s in scopes)
            return result

    def start(self, preflight=None):
        with self.mu:
            if preflight is not None:
                self.preflight = preflight
            if (self.transport is not None and not self.closing.is_set() and
                    (self.worker is None or not self.worker.is_alive())):
                self.last_error = None
                self.worker = threading.Thread(target=self._run, name="feedback-outbox", daemon=True)
                self.worker.start()

    def _claim(self):
        with self.mu, self.db:
            self.check_file()
            row = self.db.execute("""SELECT e.* FROM events e JOIN scopes s ON e.scope=s.scope
                WHERE e.status='pending' AND e.next_at<=? AND s.destination=? AND s.recipient=?
                AND (e.kind='revoke' OR s.active=1) ORDER BY e.seq LIMIT 1""",
                (time.time(),self.transport.endpoint,self.transport.recipient)).fetchone()
            if row:
                self.db.execute("UPDATE events SET status='sending',attempts=attempts+1,cycle_attempts=cycle_attempts+1 WHERE seq=?",(row["seq"],))
            return row

    def _finish(self, row, outcome, error):
        with self.mu, self.db:
            self.check_file()
            scope = self.db.execute("SELECT * FROM scopes WHERE scope=?",(row["scope"],)).fetchone()
            attempts = row["cycle_attempts"] + 1
            if outcome == "revoked":
                self.db.execute("UPDATE scopes SET active=0,updated_at=? WHERE scope=?",(utc_now(),row["scope"]))
                self.db.execute("""UPDATE events SET status='cancelled',last_error='Collector scope revoked.'
                    WHERE scope=? AND kind='rating' AND status IN ('pending','error')""",(row["scope"],))
                outcome = "cancelled"
            if row["kind"] == "rating" and not scope["active"] and outcome != "sent":
                outcome = "cancelled"
                error = "Sharing stopped."
            next_at = 0
            if outcome == "retry":
                if attempts < MAX_ATTEMPTS:
                    outcome = "pending"
                    next_at = time.time() + min(MAX_BACKOFF,2 ** attempts)
                else:
                    outcome = "error"
            self.db.execute("UPDATE events SET status=?,next_at=?,last_error=? WHERE seq=?",
                            (outcome,next_at,error,row["seq"]))

    def _payload(self,row,scope):
        from feedback_collector import validate_event
        event = json.loads(row["payload"])
        validate_event(event)
        if (event["study"] != self.study or event["contributor"] != scope["contributor"] or
                event["kind"] != row["kind"] or event["event_id"] != row["event_id"]):
            raise ValueError("Feedback event does not match local scope.")
        if row["kind"] == "rating":
            if (event["item_key"] != item_key(self.study,row["uid"]) or event["revision"] != row["revision"] or
                    event["consent"]["public_aggregates"] != bool(scope["aggregates"]) or
                    event["consent"]["version"] != scope["consent_version"]):
                raise ValueError("Feedback event does not match its stored rating.")
        elif scope["active"]:
            raise ValueError("Stop sharing before removal.")
        return event

    def _run(self):
        while not self.closing.is_set():
            found = False
            try:
                with self.gate:
                    if self.closing.is_set():
                        return
                    row = self._claim()
                    if row is not None:
                        found = True
                        try:
                            with self.mu:
                                scope = self.db.execute("SELECT * FROM scopes WHERE scope=?",(row["scope"],)).fetchone()
                                event = self._payload(row,scope)
                            if row["kind"] == "rating" and self.preflight is not None:
                                self.preflight(row,scope,event)
                        except (OSError,ValueError,RuntimeError,TypeError,KeyError):
                            self._finish(row,"error","Local journal or feedback payload changed; no send. Restart after safe recovery.")
                            continue
                        # Stop can mark consent inactive while a journal check
                        # runs. Recheck immediately before the outbound attempt.
                        with self.mu,self.db:
                            self.check_file()
                            scope = self.db.execute("SELECT * FROM scopes WHERE scope=?",(row["scope"],)).fetchone()
                            allowed = self._matches(scope) and (row["kind"] == "revoke" or bool(scope["active"]))
                            if allowed and not self.closing.is_set():
                                self.db.execute("UPDATE events SET transport_attempted=1 WHERE seq=?",(row["seq"],))
                            else:
                                allowed = False
                        if not allowed:
                            self._finish(row,"cancelled","Sharing stopped.")
                            continue
                        outcome,error = self.transport.send(event)
                        self._finish(row,outcome,error)
            except (OSError,ValueError,sqlite3.Error,RuntimeError):
                # Stop the worker rather than risk sending under invalid state.
                self.last_error = "Feedback state unavailable; no further sends. Local ratings remain private."
                return
            if not found:
                self.wake.wait(.25)
                self.wake.clear()

    def close(self):
        self.closing.set()
        self.wake.set()
        if self.worker is not None:
            self.worker.join(timeout=3)
            if self.worker.is_alive():
                # Do not close a connection a finishing daemon still holds.
                return
            self.worker = None
        with self.mu:
            if self.db is not None:
                self.db.close()
                self.db = None
