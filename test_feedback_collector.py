"""Local-only synthetic tests for opt-in feedback collector and live ranking."""
from __future__ import annotations

import copy
from contextlib import closing
import http.client
import json
from pathlib import Path
import queue
import socket
import sqlite3
import subprocess
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
import wave

import analyze
import feedback_collector as fc

ROOT = Path(__file__).resolve().parent
SENTINEL_ID = "test-person@example.invalid"
SENTINEL_TEXT = "PRIVATE word in fixture"
CLIENT_KEY = "31" * 16


class CollectorTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.manifest = self.base / "manifest.json"
        self.cfg = self.base / "secret.json"
        self.db = self.base / "collector.sqlite3"
        self.items = [
            {"id": SENTINEL_ID, "text": SENTINEL_TEXT, "target_start": 8, "target_end": 12,
             "audio_a": "a.wav", "audio_b": "b.wav"},
            {"id": "second", "text": "Other word here.", "target_start": 6, "target_end": 10,
             "audio_a": "a.wav", "audio_b": "b.wav"},
        ]
        self.manifest.write_text(json.dumps({"schema_version": 1, "items": self.items}), encoding="utf-8")
        for filename, sample in (("a.wav", 73), ("b.wav", 131)):
            self.write_wav(filename, sample)
        self.digest = fc.init_config(self.manifest, self.cfg)
        self.studies = fc.load_config(self.cfg)
        self.study = self.studies[self.digest]
        self.contributor = fc.scoped_contributor(self.digest, CLIENT_KEY)

    def write_wav(self, name, sample):
        with wave.open(str(self.base / name), "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(8000)
            w.writeframes(sample.to_bytes(2, "little", signed=True) * 80)

    def rating(self, *, uid=SENTINEL_ID, revision=1, a="incorrect", b="correct",
               contributor=None, public=False):
        body = {"schema_version": 1, "kind": "rating", "study": self.digest,
                "contributor": contributor or self.contributor,
                "item_key": fc.item_key(self.digest, uid), "revision": revision,
                "a": a, "b": b, "consent": {"version": 1, "private_analysis": True,
                                           "public_aggregates": public}}
        body["event_id"] = fc.make_event_id(body)
        return body

    def revoke(self, contributor=None):
        value = {"schema_version": 1, "kind": "revoke", "study": self.digest,
                 "contributor": contributor or self.contributor,
                 "consent": {"version": 1, "private_analysis": False, "public_aggregates": False}}
        value["event_id"] = fc.make_event_id(value)
        return value

    def fix_id(self, event):
        event.pop("event_id", None)
        event["event_id"] = fc.make_event_id(event)
        return event

    def cli(self, *args):
        return subprocess.run([sys.executable, "-B", str(ROOT / "feedback_collector.py"),
                               *map(str, args)], capture_output=True, text=True,
                              encoding="utf-8", timeout=15)

    def test_config_pinned_media_and_no_overwrite(self):
        self.assertEqual(len(self.study.lookup), 2)
        self.assertEqual(len(self.study.token), 64)
        self.assertNotIn(self.study.token, repr(self.study))
        self.assertEqual(self.study.lookup[fc.item_key(self.digest, SENTINEL_ID)], SENTINEL_ID)
        self.assertRaises(FileExistsError, fc.init_config, self.manifest, self.cfg)
        self.write_wav("b.wav", 9)
        self.assertRaises(ValueError, fc.load_config, self.cfg)

    def test_init_cli_never_prints_token(self):
        other = self.base / "other.json"
        p = self.cli("init-config", "--dataset", self.manifest, "--out", other)
        self.assertEqual(p.returncode, 0, p.stderr)
        created = json.loads(other.read_text(encoding="utf-8"))
        self.assertNotIn(created["studies"][0]["token"], p.stdout + p.stderr)
        self.assertFalse(json.loads(p.stdout)["token_printed"])

    def test_event_id_and_reject_nonallowlisted_fields(self):
        v = self.rating()
        self.assertEqual(fc.validate_event(v), v)
        self.assertNotIn(SENTINEL_ID, json.dumps(v))
        self.assertNotIn(SENTINEL_TEXT, json.dumps(v))
        self.assertNotIn(CLIENT_KEY, json.dumps(v))
        corrupt = dict(v, a="correct")
        self.assertRaises(ValueError, fc.validate_event, corrupt)
        for k, val in (("note", "PRIVATE NOTE"), ("id", SENTINEL_ID), ("text", SENTINEL_TEXT),
                       ("audio", "not allowed"), ("revision", True), ("a", "unknown"),
                       ("schema_version", True)):
            with self.subTest(field=k):
                self.assertRaises(ValueError, fc.validate_event, self.fix_id(dict(v, **{k: val})))
        for consent in ({"version": 1, "private_analysis": False, "public_aggregates": False},
                        {"version": 1, "private_analysis": 1, "public_aggregates": False},
                        {"version": 1, "private_analysis": True, "public_aggregates": False,
                         "training": True},
                        {"version": 2, "private_analysis": True, "public_aggregates": False}):
            self.assertRaises(ValueError, fc.validate_event, self.fix_id(dict(v, consent=consent)))

    def test_ingest_retry_latest_and_conflict(self):
        first = self.rating()
        later = self.rating(revision=3, a="correct", b="incorrect")
        with fc.CollectorStore(self.db, create=True) as db:
            self.assertEqual(db.ingest(self.study, first), (200, {"status": "accepted", "event_id": first["event_id"]}))
            self.assertEqual(db.ingest(self.study, copy.deepcopy(first))[1]["status"], "duplicate")
            self.assertEqual(db.ingest(self.study, later)[1]["status"], "accepted")
            self.assertEqual(db.ingest(self.study, first)[1]["status"], "duplicate")
            stale = self.rating(revision=2)
            self.assertEqual(db.ingest(self.study, stale)[0:1], (409,))
            self.assertEqual(db.ingest(self.study, stale)[1]["status"], "stale")
            conflict = self.rating(revision=3, a="correct", b="correct")
            self.assertEqual(db.ingest(self.study, conflict)[1]["status"], "conflict")
            rows = list(db.export_rows(self.study))
            self.assertEqual(len(rows), 1)
            self.assertEqual((rows[0]["a"], rows[0]["b"], rows[0]["revision"]), ("correct", "incorrect", 3))
            self.assertEqual(db.status(self.studies)["studies"][0]["accepted_event_metadata_rows"], 2)

    def test_unknown_item_and_study_rejected(self):
        with fc.CollectorStore(self.db, create=True) as db:
            self.assertRaises(ValueError, db.ingest, self.study, self.rating(uid="unknown"))
            other = self.fix_id(dict(self.rating(), study="f" * 64))
            self.assertRaises(ValueError, db.ingest, self.study, other)
            self.assertEqual(list(db.export_rows(self.study)), [])
            self.assertEqual(db.status(self.studies)["studies"][0]["accepted_event_metadata_rows"], 0)

    def test_scope_and_skips_export_analyzer(self):
        another = fc.scoped_contributor(self.digest, "ab" * 16)
        with fc.CollectorStore(self.db, create=True) as db:
            db.ingest(self.study, self.rating())
            # Permission cannot silently broaden with later/reordered events.
            self.assertEqual(db.ingest(self.study, self.rating(revision=2, public=True))[1]["status"], "conflict")
            db.ingest(self.study, self.rating(uid="second", contributor=another, public=True,
                                              a="skip", b="correct"))
            all_rows = list(db.export_rows(self.study))
            restricted = list(db.export_rows(self.study, aggregate_permission_only=True))
            self.assertEqual(len(all_rows), 2)
            self.assertEqual(len(restricted), 1)
            self.assertTrue(restricted[0]["consent"]["public_aggregates"])
            self.assertEqual(restricted[0]["a"], "skip")
            out = self.base / "private.jsonl"
            out.write_bytes(b"".join(fc.canonical(r) + b"\n" for r in all_rows))
            report = analyze.analyze_study(self.manifest, out)
            self.assertEqual(report["dataset_binding"]["status"], "verified")
            self.assertEqual(report["overall"]["paired"]["evaluable"], 1)
            self.assertEqual(report["overall"]["paired"]["b_improved"], 1)
            self.assertEqual(report["overall"]["paired"]["excluded_with_skip"], 1)
            self.assertEqual(db.status(self.studies)["studies"][0]["complete_pairs"], 1)

    def test_withdrawal_removes_rating_hashes_and_blocks_delayed_retry(self):
        first = self.rating()
        with fc.CollectorStore(self.db, create=True) as db:
            db.ingest(self.study, first)
            db.ingest(self.study, self.rating(revision=2))
            self.assertEqual(db.ingest(self.study, self.revoke())[1]["status"], "accepted")
            self.assertEqual(db.ingest(self.study, self.revoke())[1]["status"], "duplicate")
            self.assertEqual(db.ingest(self.study, first)[1]["status"], "revoked")
            self.assertEqual(db.ingest(self.study, self.rating(revision=4))[0], 410)
            self.assertEqual(list(db.export_rows(self.study)), [])
            kinds = [r[0] for r in db.conn.execute("SELECT kind FROM events")]
            self.assertEqual(kinds, ["revoke"])
            another = fc.scoped_contributor(self.digest, "ac" * 16)
            self.assertEqual(db.ingest(self.study, self.rating(contributor=another))[1]["status"], "accepted")
            self.assertEqual(len(list(db.export_rows(self.study))), 1)
            summary = db.status(self.studies)["studies"][0]
            self.assertEqual((summary["active_contributor_keys"], summary["revoked_contributor_keys"]), (1, 1))

    def test_revoke_first_prevents_late_rating(self):
        with fc.CollectorStore(self.db, create=True) as db:
            db.ingest(self.study, self.revoke())
            self.assertEqual(db.ingest(self.study, self.rating())[0], 410)
            self.assertEqual(list(db.export_rows(self.study)), [])

    def test_storage_privacy_and_db_guard(self):
        with fc.CollectorStore(self.db, create=True) as db:
            db.ingest(self.study, self.rating())
        raw = self.db.read_bytes()
        for value in (SENTINEL_ID, SENTINEL_TEXT, self.study.token, CLIENT_KEY):
            self.assertNotIn(value.encode("utf-8"), raw)
        existing = self.base / "unrelated.sqlite3"
        with closing(sqlite3.connect(existing)) as old:
            old.execute("CREATE TABLE unrelated (x TEXT)")
            old.commit()
        self.assertRaises(ValueError, fc.CollectorStore, existing, create=True)
        self.assertRaises(ValueError, fc.CollectorStore, self.base / "unknown.sqlite3")

    def get_candidate(self, report, uid=SENTINEL_ID):
        return next(c for g in report["ranking"]["contexts"] for c in g["candidates"]
                    if uid in c["item_ids"])

    def test_live_report_immediately_changes_only_from_valid_latest_rows(self):
        gain = self.rating(revision=2)
        with fc.CollectorStore(self.db, create=True) as db:
            before = fc.build_live_report(db, self.study)
            self.assertEqual(self.get_candidate(before)["status"], "pending_evidence")
            db.ingest(self.study, gain)
            after = fc.build_live_report(db, self.study)
            self.assertEqual(after["active_latest_rows"], 1)
            self.assertEqual(self.get_candidate(after)["status"], "candidate_to_retest")
            self.assertFalse(after["production_approval"])
            self.assertFalse(after["model_changed"])
            self.assertEqual(db.ingest(self.study, gain)[1]["status"], "duplicate")
            self.assertEqual(db.ingest(self.study, self.rating(revision=1))[1]["status"], "stale")
            disallowed = self.fix_id(dict(gain, consent={"version": 1, "private_analysis": False,
                                                        "public_aggregates": False}))
            self.assertRaises(ValueError, db.ingest, self.study, disallowed)
            self.assertEqual(fc.build_live_report(db, self.study), after)
            # Later skip retracts binary evidence; revoke removes the row.
            db.ingest(self.study, self.rating(revision=3, a="skip", b="correct"))
            self.assertEqual(self.get_candidate(fc.build_live_report(db, self.study))["status"], "pending_evidence")
            db.ingest(self.study, self.revoke())
            self.assertEqual(fc.build_live_report(db, self.study)["active_latest_rows"], 0)

    def test_cli_status_report_and_export_are_local_snapshots(self):
        with fc.CollectorStore(self.db, create=True) as db:
            db.ingest(self.study, self.rating())
        common = ("--config", self.cfg, "--db", self.db)
        report = self.cli("report", *common, "--study", self.digest)
        self.assertEqual(report.returncode, 0, report.stderr)
        payload = json.loads(report.stdout)
        self.assertEqual(self.get_candidate(payload)["status"], "candidate_to_retest")
        self.assertNotIn(self.study.token, report.stdout + report.stderr)
        status = self.cli("status", *common)
        self.assertEqual(status.returncode, 0, status.stderr)
        self.assertNotIn(SENTINEL_ID, status.stdout)
        out = self.base / "private.jsonl"
        p = self.cli("export", *common, "--study", self.digest, "--out", out)
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertTrue(json.loads(p.stdout)["private_snapshot"])
        original = out.read_bytes()
        self.assertEqual(json.loads(original)["id"], SENTINEL_ID)
        overwrite = self.cli("export", *common, "--study", self.digest, "--out", out)
        self.assertNotEqual(overwrite.returncode, 0)
        self.assertEqual(out.read_bytes(), original)

    def test_rate_limit_deterministic(self):
        limiter = fc.RateLimiter(2)
        self.assertEqual(limiter.delay(1), 0)
        self.assertEqual(limiter.delay(2), 0)
        self.assertEqual(limiter.delay(3), 58)
        self.assertEqual(limiter.delay(61), 0)

    def start_http(self, rate=120):
        ready = queue.Queue()
        errors = []
        def run():
            try:
                with fc.CollectorStore(self.db, create=True) as store:
                    with fc.CollectorHTTPServer(0, store, self.studies, rate) as srv:
                        ready.put(srv)
                        srv.serve_forever(poll_interval=0.05)
            except BaseException as e:
                errors.append(e)
                if ready.empty():
                    ready.put(e)
        worker = threading.Thread(target=run, daemon=True)
        worker.start()
        server = ready.get(timeout=8)
        if isinstance(server, BaseException):
            raise server
        def stop():
            server.shutdown()
            worker.join(timeout=8)
            self.assertFalse(worker.is_alive())
            self.assertFalse(errors)
        self.addCleanup(stop)
        self.assertEqual(server.server_address[0], "127.0.0.1")
        return server.server_port

    def post(self, port, value, token=None, raw=None, **extra_headers):
        headers = {"Authorization": "Bearer " + (self.study.token if token is None else token),
                   "Content-Type": "application/json"}
        headers.update(extra_headers)
        data = fc.canonical(value) if raw is None else raw
        req = urllib.request.Request(f"http://127.0.0.1:{port}/v1/events", data=data,
                                     headers=headers, method="POST")
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        try:
            response = opener.open(req, timeout=5)
        except urllib.error.HTTPError as error:
            response = error
        with response:
            return response.status, json.loads(response.read())

    def test_http_actual_loopback_auth_retry_revoke_and_no_leak(self):
        port = self.start_http()
        v = self.rating()
        self.assertEqual(self.post(port, v, token="d" * 64)[0], 401)
        self.assertEqual(self.post(port, self.fix_id(dict(v, study="f" * 64)))[0], 401)
        self.assertEqual(self.post(port, self.rating(uid="not-allowed"))[0], 400)
        self.assertEqual(self.post(port, self.fix_id(dict(v, note="PRIVATE NOTE")))[0], 400)
        raw = fc.canonical(v)[:-1] + b',"a":"correct"}'
        self.assertEqual(self.post(port, v, raw=raw)[0], 400)
        self.assertEqual(self.post(port, v, raw=b"x" * (fc.MAX_EVENT_BYTES + 1))[0], 413)
        self.assertEqual(self.post(port, v, Origin="https://unrelated.invalid")[0], 404)
        code, result = self.post(port, v)
        self.assertEqual((code, result), (200, {"status": "accepted", "event_id": v["event_id"]}))
        self.assertEqual(self.post(port, v)[1]["status"], "duplicate")
        self.assertEqual(self.post(port, self.revoke())[1]["status"], "accepted")
        self.assertEqual(self.post(port, v)[0], 410)
        for value in (SENTINEL_ID, SENTINEL_TEXT, self.study.token, CLIENT_KEY):
            self.assertNotIn(value, json.dumps(result))

    def test_http_rate_limit(self):
        port = self.start_http(rate=1)
        self.assertEqual(self.post(port, self.rating())[0], 200)
        self.assertEqual(self.post(port, self.rating())[0], 429)

    def split_rejected_post(self, port, status, request_headers, body):
        headers = ["POST /v1/events HTTP/1.1", f"Host: 127.0.0.1:{port}",
                   *request_headers, "Connection: close", "", ""]
        with socket.create_connection(("127.0.0.1", port), timeout=2) as conn:
            conn.sendall("\r\n".join(headers).encode("ascii") + body[:1])
            with closing(http.client.HTTPResponse(conn)) as response:
                # Rejection must be delivered even before the rest of the
                # body arrives. The peer may still send already-pending data.
                response.begin()
                self.assertEqual(response.status, status)
                conn.sendall(body[1:])
                conn.shutdown(socket.SHUT_WR)
                result = json.loads(response.read())
                if status == 429:
                    self.assertGreater(int(response.getheader("Retry-After")), 0)
                return result

    def test_http_rate_limit_split_body_preserves_status_and_store(self):
        port = self.start_http(rate=1)
        self.assertEqual(self.post(port, self.rating())[0], 200)
        body = fc.canonical(self.rating(revision=2))
        headers = [f"Authorization: Bearer {self.study.token}",
                   "Content-Type: application/json", f"Content-Length: {len(body)}"]
        for _ in range(8):
            self.assertEqual(self.split_rejected_post(port, 429, headers, body),
                             {"status": "rate_limited"})
        with fc.CollectorStore(self.db) as store:
            self.assertEqual([r["revision"] for r in store.export_rows(self.study)], [1])

    def test_http_early_rejections_split_body_do_not_ingest(self):
        port = self.start_http()
        body = fc.canonical(self.rating())
        auth = f"Authorization: Bearer {self.study.token}"
        content = "Content-Type: application/json"
        length = f"Content-Length: {len(body)}"
        cases = [(401, [content, length], body),
                 (404, [auth, content, length, "Origin: https://unrelated.invalid"], body),
                 (400, [auth, content, length, "Transfer-Encoding: chunked"], body),
                 (400, [auth, content, length, length], body),
                 (415, [auth, length, "Content-Type: text/plain"], body),
                 (413, [auth, content, f"Content-Length: {fc.MAX_EVENT_BYTES + 1}"],
                  b"x" * (fc.MAX_EVENT_BYTES + 1))]
        for status, headers, raw in cases:
            with self.subTest(status=status):
                self.split_rejected_post(port, status, headers, raw)
        with fc.CollectorStore(self.db) as store:
            self.assertEqual(list(store.export_rows(self.study)), [])
        self.assertEqual(self.post(port, self.rating())[0], 200)

    def test_http_early_rejection_withheld_body_does_not_block_worker(self):
        port = self.start_http()
        body = fc.canonical(self.rating())
        # A peer sends a valid length but no body and remains connected.
        # A second valid request must still complete within its socket timeout;
        # the rejection's input drain cannot use the usual 4-second timeout.
        with socket.create_connection(("127.0.0.1", port), timeout=2) as conn:
            conn.sendall((f"POST /v1/events HTTP/1.1\r\nHost: 127.0.0.1:{port}\r\n"
                          f"Content-Length: {len(body)}\r\nConnection: close\r\n\r\n").encode("ascii"))
            with closing(http.client.HTTPResponse(conn)) as rejected:
                rejected.begin()
                self.assertEqual(rejected.status, 401)
                self.assertEqual(json.loads(rejected.read()), {"status": "unauthorized"})
                with closing(http.client.HTTPConnection("127.0.0.1", port, timeout=2)) as good:
                    good.request("POST", "/v1/events", body=body,
                                 headers={"Authorization": "Bearer " + self.study.token,
                                          "Content-Type": "application/json"})
                    with good.getresponse() as accepted:
                        self.assertEqual(accepted.status, 200)
                        self.assertEqual(json.loads(accepted.read())["status"], "accepted")


if __name__ == "__main__":
    unittest.main()

