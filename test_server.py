"""Localhost and journal regressions using temporary copies of non-speech fixtures."""
import json
import os
from pathlib import Path
import shutil
import socket
import time
import wave
import subprocess
import sys
import tempfile
import unittest
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import build_opener, ProxyHandler, Request

from server import compute_study_digest, hash_wave, MAX_WORKERS, SPOOL_RAM

ROOT = Path(__file__).resolve().parent
OPENER = build_opener(ProxyHandler({}))


class ServerTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="speech-check-qa-")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.ratings = self.root / "ratings.jsonl"
        self.dataset = self.root / "dataset"
        shutil.copytree(ROOT / "demo", self.dataset)
        self.manifest = self.dataset / "manifest.json"
        self.spec = json.loads(self.manifest.read_text(encoding="utf-8"))
        self.proc = None
        self.addCleanup(self.stop)
        self.start()

    def args(self):
        return [sys.executable, "-B", str(ROOT / "server.py"), "--dataset", str(self.manifest),
                "--ratings", str(self.ratings), "--port", "0"]

    def start(self):
        self.proc = subprocess.Popen(self.args(), cwd=ROOT, stdout=subprocess.PIPE,
                                     stderr=subprocess.PIPE, text=True, encoding="utf-8",
                                     env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"})
        line = self.proc.stdout.readline().strip()
        if "http://" not in line:
            self.proc.wait(timeout=10)
            raise RuntimeError("Server exited: " + self.proc.stderr.read())
        self.base = "http://" + line.split("http://", 1)[1].rstrip("/")
        self.assertEqual(self.request("/")[0], 200)

    def stop(self):
        if self.proc is not None:
            if self.proc.poll() is None:
                self.proc.terminate()
                try:
                    self.proc.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    self.proc.kill()
                    self.proc.wait()
            self.proc.stdout.close()
            self.proc.stderr.close()
            self.proc = None

    def request(self, path, data=None, headers=None, method=None):
        h = dict(headers or {})
        if data is not None:
            data = json.dumps(data).encode("utf-8")
            h.update({"Content-Type": "application/json", "Origin": self.base})
        req = Request(self.base + path, data=data, headers=h, method=method)
        try:
            resp = OPENER.open(req, timeout=5)
        except HTTPError as err:
            resp = err
        with resp:
            return resp.status, resp.read(), resp.headers

    def json_request(self, path, data=None):
        status, body, _ = self.request(path, data)
        return status, json.loads(body)

    def session(self, reviewer="qa"):
        status, data = self.json_request("/api/items?" + urlencode({"reviewer": reviewer}))
        self.assertEqual(status, 200, data)
        return data

    def payload(self, session, reviewer="qa", index=0, **overrides):
        item = session["items"][index]
        return dict({"reviewer": reviewer, "id": item["id"], "study": session["study"],
                     "epoch": session["epoch"], "revision": item["revision"],
                     "left": "correct", "right": "incorrect"}, **overrides)

    def scoped_url(self, route, session, reviewer="qa"):
        return route + "?" + urlencode({"reviewer": reviewer, "study": session["study"], "epoch": session["epoch"]})

    def test_blind_notes_revision_and_export(self):
        session = self.session()
        item = session["items"][0]
        self.assertEqual(item["revision"], 0)
        self.assertEqual(len(session["items"]), 3)
        self.assertNotIn("audio_a", item)
        self.assertNotIn("audio_b", item)
        spec = self.spec["items"][0]
        a = (self.dataset / spec["audio_a"]).read_bytes()
        b = (self.dataset / spec["audio_b"]).read_bytes()
        left, right = self.request(item["audio_left"])[1], self.request(item["audio_right"])[1]
        self.assertIn(left, (a, b))
        self.assertEqual(right, b if left == a else a)
        self.assertEqual(self.request(item["audio_left"], headers={"Range":"bytes=17-23"})[:2], (206,left[17:24]))
        self.assertEqual(item["audio_left"], self.session()["items"][0]["audio_left"])
        old = self.payload(session, note="general", note_left="left note", note_right="right note")
        self.assertEqual(self.json_request("/api/rate", old), (200, {"ok": True, "revision": 1, "feedback":{"status":"off"}}))
        now = self.session()
        self.assertEqual(now["items"][0]["ratings"], {"left":"correct","right":"incorrect","note":"general",
                                                     "note_left":"left note","note_right":"right note"})
        self.assertEqual(now["items"][0]["revision"], 1)
        before = self.ratings.read_bytes()
        status, body = self.json_request("/api/rate", old)
        self.assertEqual((status, body["code"]), (409,"revision_conflict"))
        self.assertEqual(self.ratings.read_bytes(), before)
        exported = json.loads(self.request(self.scoped_url("/api/export", now))[1])
        self.assertEqual(exported["a"], "correct" if left == a else "incorrect")
        self.assertEqual(exported["note_a"], "left note" if left == a else "right note")
        self.assertEqual(exported["note_b"], "right note" if left == a else "left note")
        self.assertEqual(exported["revision"], 1)
        self.assertNotIn("left_source", exported)
        self.assertEqual(self.request(self.scoped_url("/api/export", now, "other"))[1], b"")
        self.assertNotIn("ratings", self.session("other")["items"][0])
        self.assertEqual(self.json_request("/api/rate", self.payload(now, left="skip"))[1]["revision"], 2)
        latest = json.loads(self.request(self.scoped_url("/api/export", now))[1])
        self.assertIn("skip", (latest["a"], latest["b"]))
        self.assertEqual(len(self.ratings.read_bytes().splitlines()), 2)

    def test_stale_epoch_and_restart(self):
        session = self.session()
        payload = self.payload(session)
        for override in ({"epoch":"stale"},{"study":"stale"}):
            self.assertEqual(self.json_request("/api/rate",dict(payload,**override))[0],409)
        missing = dict(payload)
        missing.pop("revision")
        self.assertEqual(self.json_request("/api/rate",missing)[0],400)
        self.assertFalse(self.ratings.exists())
        self.assertEqual(self.json_request("/api/rate",payload)[0],200)
        audio = self.request(session["items"][0]["audio_left"])[1]
        before = self.ratings.read_bytes()
        self.stop()
        self.start()
        self.assertEqual(self.json_request("/api/rate",payload)[0],409)
        self.assertEqual(self.request(session["items"][0]["audio_left"])[0],409)
        self.assertEqual(self.request(self.scoped_url("/api/export",session))[0],409)
        self.assertEqual(self.request("/api/export?reviewer=qa")[0],409)
        self.assertEqual(self.ratings.read_bytes(), before)
        new = self.session()
        self.assertNotEqual(session["epoch"],new["epoch"])
        self.assertEqual(new["items"][0]["revision"],1)
        self.assertEqual(self.request(new["items"][0]["audio_left"])[1],audio)
        self.assertEqual(self.json_request("/api/rate",self.payload(new))[0],200)

    def test_exclusive_journal_lock_and_reuse(self):
        self.assertFalse(self.ratings.exists())
        other = subprocess.run(self.args(), cwd=ROOT, capture_output=True, timeout=10)
        self.assertEqual(other.returncode, 2)
        self.assertIn(b"Another server already uses",other.stderr)
        self.assertFalse(self.ratings.exists())
        self.stop()
        self.start()  # stale sidecar is harmless once the OS lease closes
        self.assertEqual(self.session()["items"][0]["revision"],0)

    def test_journal_removed_while_active(self):
        session = self.session()
        self.assertEqual(self.json_request("/api/rate",self.payload(session))[0],200)
        before = self.ratings.read_bytes()
        backup = self.root / "preserved.copy"
        self.ratings.rename(backup)  # temporary fixture only
        status, data = self.json_request("/api/rate",self.payload(session,index=1))
        self.assertEqual((status,data["code"]),(409,"journal_changed"))
        self.assertEqual(self.request(self.scoped_url("/api/export",session))[0],409)
        self.assertFalse(self.ratings.exists())
        self.assertEqual(backup.read_bytes(),before)

    def test_journal_same_size_edited_while_active(self):
        session = self.session()
        self.assertEqual(self.json_request("/api/rate",self.payload(session))[0],200)
        original = self.ratings.read_bytes()
        info = self.ratings.stat()
        changed = original.replace(b"correct",b"unknown",1)
        self.assertEqual(len(original),len(changed))
        self.ratings.write_bytes(changed)
        os.utime(self.ratings,ns=(info.st_atime_ns,info.st_mtime_ns))
        self.assertEqual(self.json_request("/api/rate",self.payload(session,index=1))[0],409)
        self.assertEqual(self.request("/api/items?reviewer=qa")[0],409)
        self.assertEqual(self.ratings.read_bytes(),changed)

    def test_v01_log_migration_export_allowlist_and_partial_tail(self):
        self.stop()
        uid = self.spec["items"][0]["id"]
        legacy={"reviewer":"qa","id":uid,"timestamp":"2026-01-01T00:00:00Z",
                "study":compute_study_digest(self.manifest),"left_source":"b",
                "a":"correct","b":"incorrect","note":"legacy note","private_extra":"never export"}
        old_line=json.dumps(legacy).encode("utf-8")
        self.ratings.write_bytes(old_line + b"\n\n")  # blank lines remain compatible
        self.start()
        session=self.session()
        self.assertEqual(session["items"][0]["revision"],1)
        self.assertEqual(session["items"][0]["ratings"]["left"],"incorrect")
        rec=json.loads(self.request(self.scoped_url("/api/export",session))[1])
        self.assertNotIn("private_extra",rec)
        self.assertNotIn("left_source",rec)
        self.assertEqual(rec["revision"],1)
        self.assertEqual(self.json_request("/api/rate",self.payload(session))[1]["revision"],2)
        self.assertTrue(self.ratings.read_bytes().startswith(old_line))
        self.stop()
        with self.ratings.open("ab") as out:
            out.write(b'{"truncated":')
        damaged=self.ratings.read_bytes()
        other=subprocess.run(self.args(),cwd=ROOT,capture_output=True,timeout=10)
        self.assertEqual(other.returncode,2)
        self.assertIn(b"preserve the original file",other.stderr)
        self.assertEqual(self.ratings.read_bytes(),damaged)

    def test_audio_mutation_and_validation(self):
        session=self.session()
        self.assertEqual(self.json_request("/api/rate",self.payload(session))[0],200)
        target=self.dataset / self.spec["items"][0]["audio_a"]
        old=target.read_bytes()
        info=target.stat()
        changed=old[:-1]+bytes([old[-1]^1])
        target.write_bytes(changed)
        os.utime(target,ns=(info.st_atime_ns,info.st_mtime_ns))
        matching=[path for path in (session["items"][0]["audio_left"],session["items"][0]["audio_right"]) if self.request(path)[0]==409]
        self.assertEqual(len(matching),1)
        before=self.ratings.read_bytes()
        status,msg=self.json_request("/api/rate",self.payload(self.session()))
        self.assertEqual((status,msg["code"]),(409,"study_changed"))
        self.assertEqual(self.ratings.read_bytes(),before)
        self.assertEqual(self.request(self.scoped_url("/api/report",session))[0],409)
        self.assertEqual(self.request(self.scoped_url("/api/export",session))[0],200)  # recover labels only
        invalid=self.dataset/"invalid.wav"
        invalid.write_bytes(b"RIFF"+b"\x00"*4+b"WAVE"+b"\x00"*32)
        bad=self.dataset/"bad.json"
        for overr in ({"audio_a":"invalid.wav"},{"id":" "},
                      {"text":"a\u0301 b","target_start":0,"target_end":1}):
            bad.write_text(json.dumps({"schema_version":1,"items":[dict(self.spec["items"][0],**overr)]}),encoding="utf-8")
            with self.assertRaises(ValueError):
                compute_study_digest(bad)

    def test_origin_and_paths(self):
        session=self.session()
        self.assertEqual(self.request("/api/items?reviewer=qa",headers={"Origin":"http://example.test"})[0],403)
        self.assertEqual(self.request("/api/items?reviewer=qa",headers={"Host":"example.test"})[0],403)
        self.assertEqual(self.request("/api/audio?reviewer=qa&id=anything&side=left")[0],409)
        self.assertEqual(self.request("/%2e%2e/server.py")[0],404)
        self.assertEqual(self.json_request("/api/rate",self.payload(session,left="unknown"))[0],400)
        self.assertEqual(self.json_request("/api/rate",self.payload(session,heard_left="true"))[0],400)
        self.assertFalse(self.ratings.exists())

    def test_spool_preserves_verified_bytes(self):
        big = self.root / "larger.wav"
        with wave.open(str(big), "wb") as w:
            w.setparams((1,2,16000,0,"NONE","not compressed"))
            w.writeframes(b"\x00" * (SPOOL_RAM + 1024))
        fingerprint, spool = hash_wave(big, snapshot=True, validate=True)
        with spool:
            self.assertTrue(spool._rolled)  # CPython SpooledTemporaryFile rollover
            self.assertEqual(spool.read(), big.read_bytes())
    def test_bounded_workers_return_503_and_recover(self):
        ports = []
        port = int(self.base.rsplit(":",1)[1])
        try:
            for _ in range(MAX_WORKERS):
                client = socket.create_connection(("127.0.0.1",port),timeout=2)
                # Incomplete headers hold exactly one normal worker each.
                client.sendall(b"GET / HTTP/1.1\r\nHost: 127.0.0.1\r\n")
                ports.append(client)
            # Hosts may schedule accept/worker startup differently. A probe
            # before saturation may finish normally; saturation itself MUST
            # return a real 503 to an ordinary HTTP client, not a reset.
            for _ in range(20):
                status, body, headers = self.request("/")
                if status == 503:
                    break
                self.assertEqual(status, 200)
                time.sleep(.05)
            else:
                self.fail("Server did not enforce its worker bound.")
            self.assertEqual(body, b"Local server busy; try again.")
            self.assertEqual(headers["Retry-After"], "1")
            # An extra connection can disconnect before sending its request.
            # It must not allocate a worker or block further busy responses.
            with socket.create_connection(("127.0.0.1",port),timeout=2):
                pass
            # A stalled excess peer that never sends headers must also be
            # discarded within the busy-path deadlines, not stall acceptance.
            with socket.create_connection(("127.0.0.1",port),timeout=2):
                status, body, _ = self.request("/")
                self.assertEqual((status,body),(503,b"Local server busy; try again."))
            for _ in range(3):
                status, body, headers = self.request("/")
                self.assertEqual(status,503)
                self.assertEqual(body,b"Local server busy; try again.")
                self.assertEqual(headers["Connection"],"close")
        finally:
            for client in ports:
                try:
                    client.shutdown(socket.SHUT_RDWR)
                except OSError:
                    pass
                client.close()
        for attempt in range(30):
            if self.request("/")[0] == 200:
                break
            time.sleep(.1)
        else:
            self.fail("Server did not release worker slots after clients disconnected.")

    def test_local_report_and_opt_in_contribution(self):
        session=self.session()
        self.assertEqual(self.json_request("/api/rate",self.payload(session,note="private note"))[0],200)
        self.assertEqual(self.json_request("/api/rate",self.payload(session,"other",index=1))[0],200)
        status, own=self.json_request(self.scoped_url("/api/report",session))
        self.assertEqual(status,200)
        self.assertEqual(own["coverage"]["rated_items"],1)
        ids=own["contribution_eligible_item_ids"]
        self.assertEqual(ids,[session["items"][0]["id"]])
        payload={"reviewer":"qa","study":session["study"],"epoch":session["epoch"],"selected_ids":ids,
                 "contributor_key":"a"*32,"consent":{"version":1,"private_analysis":True,"public_aggregates":False}}
        before=self.ratings.read_bytes()
        status,pkg=self.json_request("/api/contribution",payload)
        self.assertEqual(status,200,pkg)
        self.assertNotIn("private note",json.dumps(pkg))
        self.assertEqual(self.ratings.read_bytes(),before)
        self.assertEqual(self.json_request("/api/contribution",dict(payload,selected_ids=[session["items"][1]["id"]]))[0],400)


if __name__ == "__main__":
    unittest.main()
