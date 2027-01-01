"""Synthetic-only tests for durable opt-in feedback and local collector integration."""
from pathlib import Path
from contextlib import closing
import hashlib
import json
import sqlite3
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import build_opener, ProxyHandler, Request
import wave

import feedback_collector as collector
import feedback_outbox as outbox
from server import Study, compute_study_digest

ROOT = Path(__file__).resolve().parent
REVIEWER = "localRawReviewer"
UID = "actual-raw-item@example.invalid"
NOTE = "private note fixture"
TEXT = "Secret native phrase word."
OPENER = build_opener(ProxyHandler({}))


class FeedbackTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="csc-feedback-qa-")
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.manifest = self.root / "manifest.json"
        self.cfg = self.root / "collector-secret.json"
        self.log = self.root / "ratings.jsonl"
        self.db = self.root / "operator.sqlite3"
        self.sidecar = self.root / "ratings.jsonl.feedback.sqlite3"
        items = [dict(id=UID,text=TEXT,target_start=21,target_end=25,audio_a="a.wav",audio_b="b.wav"),
                 dict(id="second",text="Other word.",target_start=6,target_end=10,audio_a="a.wav",audio_b="b.wav")]
        self.manifest.write_text(json.dumps(dict(schema_version=1,items=items)),encoding="utf-8")
        for name,value in (("a.wav",31),("b.wav",47)):
            with wave.open(str(self.root/name),"wb") as w:
                w.setparams((1,2,16000,0,"NONE","not compressed"))
                w.writeframes(value.to_bytes(2,"little",signed=True)*160)
        self.digest = collector.init_config(self.manifest,self.cfg)
        self.assertEqual(self.digest,compute_study_digest(self.manifest))
        self.endpoint = "http://127.0.0.1:12349/v1/events"

    def study(self, endpoint=None):
        return Study(self.manifest,self.log,endpoint or self.endpoint,self.cfg)

    def enable(self, study, public=False):
        result = study.set_feedback_consent(REVIEWER,True,1,True,public)
        self.assertTrue(result["consent"]["active"],result)

    def stop(self, study):
        result = study.set_feedback_consent(REVIEWER,False,1,False,False)
        self.assertFalse(result["consent"]["active"],result)
        return result

    @staticmethod
    def wait(predicate, timeout=5):
        until = time.monotonic()+timeout
        while time.monotonic()<until:
            value = predicate()
            if value:
                return value
            time.sleep(.025)
        raise AssertionError("Expected feedback state did not arrive.")

    def vote(self, study, revision, enabled=False, uid=UID, left="correct", right="incorrect"):
        return study.save(REVIEWER,uid,left,right,NOTE,revision,feedback_enabled=enabled)

    def test_default_off_and_unrelated_db_unchanged(self):
        with Study(self.manifest,self.log) as study:
            self.assertEqual(self.vote(study,0,True)[1],{"status":"off"})
            self.assertFalse(study.feedback_status(REVIEWER)["configured"])
            self.assertFalse(self.sidecar.exists())
        with closing(sqlite3.connect(self.sidecar)) as unrelated:
            with unrelated:
                unrelated.execute("CREATE TABLE unrelated(n INTEGER)")
                unrelated.execute("INSERT INTO unrelated VALUES(42)")
        original = self.sidecar.read_bytes()
        with self.study() as study:
            self.assertIsNone(study.feedback)
            self.assertEqual(self.vote(study,1,True)[1]["status"],"error")
            self.assertFalse(study.feedback_status(REVIEWER)["configured"])
        self.assertEqual(self.sidecar.read_bytes(),original)

    def test_future_only_scope_skip_revision_stop_and_removal(self):
        sent=[]
        def deliver(transport,payload):
            collector.validate_event(payload)
            sent.append(payload)
            return "sent",None
        with patch.object(outbox.Transport,"send",autospec=True,side_effect=deliver):
            with self.study() as study:
                self.assertEqual(self.vote(study,0,True)[1]["status"],"off")
                self.enable(study)
                self.assertEqual(study.feedback_status(REVIEWER)["counts"]["pending"],0)
                self.assertEqual(self.vote(study,1,False)[1]["status"],"off")
                self.assertEqual(len(sent),0)
                self.assertEqual(self.vote(study,2,True)[1]["status"],"queued")
                self.wait(lambda: study.feedback_status(REVIEWER)["counts"]["sent"]==1)
                self.assertEqual(sent[0]["revision"],3)
                study.save(REVIEWER,UID,"skip","correct",NOTE,3,feedback_enabled=True)
                self.wait(lambda: study.feedback_status(REVIEWER)["counts"]["sent"]==2)
                self.assertEqual(sent[1]["revision"],4)
                self.assertIn("skip",(sent[1]["a"],sent[1]["b"]))
                self.assertEqual(sent[0]["contributor"],sent[1]["contributor"])
                for event in sent:
                    wire=outbox.wire_bytes(event)
                    for raw in (UID,REVIEWER,NOTE,TEXT):
                        self.assertNotIn(raw.encode(),wire)
                self.stop(study)
                self.assertEqual(self.vote(study,4,True)[1]["status"],"off")
                self.assertEqual(len(sent),2) # local stop sends nothing
                with self.assertRaises(ValueError):
                    study.remove_feedback(REVIEWER,False)
                before=self.log.read_bytes()
                study.remove_feedback(REVIEWER,True)
                self.wait(lambda: study.feedback_status(REVIEWER)["removal"]["sent"]==1)
                self.assertEqual(sent[-1]["kind"],"revoke")
                self.assertNotIn("a",sent[-1])
                self.assertEqual(self.log.read_bytes(),before)
                self.enable(study,public=True)
                study.save(REVIEWER,UID,"correct","correct",NOTE,5,feedback_enabled=True)
                self.wait(lambda: len(sent)==4)
                self.assertNotEqual(sent[-1]["contributor"],sent[0]["contributor"])
                self.assertTrue(sent[-1]["consent"]["public_aggregates"])

    def test_bounded_retry_and_local_stop(self):
        attempts=[]
        def offline(transport,event):
            attempts.append(event["event_id"])
            return "retry","Collector temporarily unavailable."
        with patch.object(outbox.Transport,"send",autospec=True,side_effect=offline), \
                patch.object(outbox,"MAX_ATTEMPTS",2),patch.object(outbox,"MAX_BACKOFF",.01):
            with self.study() as study:
                self.enable(study)
                self.vote(study,0,True)
                self.wait(lambda: study.feedback_status(REVIEWER)["counts"]["error"]==1)
                self.assertEqual(len(attempts),2)
                self.assertEqual(attempts[0],attempts[1])
                study.retry_feedback(REVIEWER)
                self.wait(lambda: len(attempts)==4)
                self.wait(lambda: study.feedback_status(REVIEWER)["counts"]["error"]==1)
                status=self.stop(study)
                self.assertEqual(status["counts"]["cancelled"],1)
                self.assertEqual(status["removal"]["eligible_scopes"],1)
                study.retry_feedback(REVIEWER)
                self.vote(study,1,True)
                time.sleep(.15)
                self.assertEqual(len(attempts),4)

    def test_crash_reconciles_only_marked_future_rating(self):
        with patch.object(outbox.FeedbackOutbox,"start"):
            with self.study() as study:
                self.vote(study,0,False)
                self.enable(study)
                self.vote(study,1,False)
                # Simulate crash/failure between durable append and queue insert.
                with patch.object(study.feedback,"reconcile",side_effect=OSError("simulated failure")):
                    revision,result=self.vote(study,2,True)
                self.assertEqual((revision,result["status"]),(3,"error"))
        rows=[json.loads(line) for line in self.log.read_text().splitlines()]
        self.assertEqual([("feedback_scope" in row) for row in rows],[False,False,True])
        sent=[]
        def deliver(transport,event):
            sent.append(event)
            return "sent",None
        with patch.object(outbox.Transport,"send",autospec=True,side_effect=deliver):
            with self.study() as reopened:
                self.wait(lambda: reopened.feedback_status(REVIEWER)["counts"]["sent"]==1)
                self.assertEqual(len(sent),1)
                self.assertEqual(sent[0]["revision"],3)
            with self.study() as again:
                time.sleep(.2)
                self.assertEqual(len(sent),1)

    def test_live_tampered_payload_never_hits_transport(self):
        original_start=outbox.FeedbackOutbox.start
        with patch.object(outbox.FeedbackOutbox,"start"):
            study=self.study()
        self.addCleanup(study.close)
        with patch.object(outbox.FeedbackOutbox,"start"):
            self.enable(study)
        self.vote(study,0,True)
        self.vote(study,1,True)
        rows=study.feedback.db.execute("SELECT event_id,payload FROM events ORDER BY seq").fetchall()
        malformed=json.loads(rows[0]["payload"])
        malformed["raw_note"]=NOTE
        malformed["raw_reviewer"]=REVIEWER
        malformed.pop("event_id")
        malformed=outbox.with_event_id(malformed)
        altered=json.loads(rows[1]["payload"])
        altered["a"]="skip"
        altered.pop("event_id")
        altered=outbox.with_event_id(altered)
        with study.feedback.db:
            for original,bad in zip(rows,(malformed,altered)):
                study.feedback.db.execute("UPDATE events SET event_id=?,payload=? WHERE event_id=?",
                    (bad["event_id"],outbox.wire_bytes(bad).decode("ascii"),original["event_id"]))
        with patch.object(outbox.Transport,"send",autospec=True) as deliver:
            original_start(study.feedback,study._verify_feedback_journal)
            self.wait(lambda: study.feedback_status(REVIEWER)["counts"]["error"]==2)
            self.assertFalse(deliver.called)
            self.assertEqual(study.feedback_status(REVIEWER)["counts"]["sent"],0)

    def test_endpoint_change_invalidates_effective_consent(self):
        sent=[]
        def deliver(transport,event):
            sent.append(event);return "sent",None
        with patch.object(outbox.Transport,"send",autospec=True,side_effect=deliver):
            with self.study() as study:
                self.enable(study)
                self.vote(study,0,True)
                self.wait(lambda: study.feedback_status(REVIEWER)["counts"]["sent"]==1)
            with self.study("http://127.0.0.1:12350/v1/events") as other:
                consent=other.feedback_status(REVIEWER)["consent"]
                self.assertTrue(consent["stored_active"])
                self.assertFalse(consent["active"])
                self.assertEqual(self.vote(other,1,True)[1]["status"],"off")
                self.enable(other)
                self.vote(other,2,True)
                self.wait(lambda: len(sent)==2)
                self.assertNotEqual(sent[0]["contributor"],sent[1]["contributor"])

    def test_stop_cancels_pending_without_blocking_local_rating(self):
        entered=threading.Event()
        release=threading.Event()
        stopped=threading.Event()
        payloads=[]
        def deliver(transport,event):
            payloads.append(event)
            entered.set()
            if not release.wait(3):
                raise RuntimeError("test release timed out")
            return "sent",None
        with patch.object(outbox.Transport,"send",autospec=True,side_effect=deliver):
            with self.study() as study:
                self.enable(study)
                self.vote(study,0,True)
                self.assertTrue(entered.wait(2))
                self.vote(study,0,True,uid="second")
                def stop_it():
                    self.stop(study)
                    stopped.set()
                thread=threading.Thread(target=stop_it)
                thread.start()
                try:
                    self.wait(lambda: not study.feedback_status(REVIEWER)["consent"]["active"])
                    # A different local save is not waiting for network I/O.
                    self.vote(study,1,False)
                    self.assertFalse(stopped.is_set())
                finally:
                    release.set();thread.join(timeout=3)
                self.assertTrue(stopped.is_set())
                time.sleep(.15)
                self.assertEqual(len(payloads),1)
                self.assertEqual(study.feedback_status(REVIEWER)["counts"]["cancelled"],1)

    def test_explicit_removal_error_can_retry_without_rating_reactivation(self):
        calls=[]
        def deliver(transport,event):
            calls.append(event)
            if event["kind"]=="revoke" and sum(e["kind"]=="revoke" for e in calls)==1:
                return "error","Collector did not confirm the event."
            return "sent",None
        with patch.object(outbox.Transport,"send",autospec=True,side_effect=deliver):
            with self.study() as study:
                self.enable(study)
                self.vote(study,0,True)
                self.wait(lambda: study.feedback_status(REVIEWER)["counts"]["sent"]==1)
                self.stop(study)
                original=self.log.read_bytes()
                study.remove_feedback(REVIEWER,True)
                self.wait(lambda: study.feedback_status(REVIEWER)["removal"]["error"]==1)
                study.remove_feedback(REVIEWER,True)
                self.wait(lambda: study.feedback_status(REVIEWER)["removal"]["sent"]==1)
                self.assertEqual([x["kind"] for x in calls],["rating","revoke","revoke"])
                self.assertEqual(calls[1]["event_id"],calls[2]["event_id"])
                self.assertFalse(study.feedback_status(REVIEWER)["consent"]["active"])
                self.assertEqual(self.log.read_bytes(),original)

    def test_transport_refuses_non_loopback_or_ambiguous_endpoint(self):
        token="a"*64
        for url in ("http://localhost:8765/v1/events","https://127.0.0.1:8765/v1/events",
                    "http://127.0.0.2:8765/v1/events","http://127.0.0.1:8765/v1/events?x=1",
                    "http://127.0.0.1:8765/other","http://user@127.0.0.1:8765/v1/events"):
            with self.subTest(url=url),self.assertRaises(ValueError):
                outbox.Transport(url,token)

    def test_actual_loopback_collector_and_http_review(self):
        def start(args):
            proc=subprocess.Popen([sys.executable,"-B",*map(str,args)],cwd=ROOT,
                                  stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,encoding="utf-8")
            self.addCleanup(stop,proc)
            line=proc.stdout.readline().strip()
            if "http://" not in line:
                proc.wait(timeout=10)
                raise AssertionError(proc.stderr.read())
            return proc,line.split("http://",1)[1]
        def stop(proc):
            if proc.poll() is None:
                proc.terminate();proc.wait(timeout=5)
            proc.stdout.close();proc.stderr.close()
        cp,endpoint=start([ROOT/"feedback_collector.py","serve","--config",self.cfg,"--db",self.db,"--port","0"])
        rp,host=start([ROOT/"server.py","--dataset",self.manifest,"--ratings",self.log,"--port","0",
                       "--feedback-endpoint","http://"+endpoint,"--feedback-token-file",self.cfg])
        base="http://"+host.rstrip("/")
        def request(path,payload=None):
            data=None if payload is None else json.dumps(payload).encode()
            req=Request(base+path,data=data,headers={"Content-Type":"application/json"} if data else {})
            try: response=OPENER.open(req,timeout=5)
            except HTTPError as error:response=error
            with response:return response.status,json.loads(response.read())
        _,session=request("/api/items?reviewer="+REVIEWER)
        ctx=dict(reviewer=REVIEWER,study=session["study"],epoch=session["epoch"])
        query="?"+urlencode(ctx)
        _,before=request("/api/adaptive"+query)
        self.assertFalse(before["gate"]["production_rules_written"])
        self.assertEqual(request("/api/feedback/status"+query)[1]["counts"]["sent"],0)
        status,body=request("/api/feedback/consent",dict(ctx,enabled=True,version=1,private_analysis=True,public_aggregates=False))
        self.assertEqual(status,200)
        self.assertTrue(body["consent"]["active"])
        status,body=request("/api/rate",dict(ctx,id=UID,revision=0,left="incorrect",right="correct",feedback_enabled=True,note=NOTE))
        self.assertEqual(status,200)
        self.assertEqual(body["feedback"]["status"],"queued")
        self.wait(lambda: request("/api/feedback/status"+query)[1]["counts"]["sent"]==1)
        _,after=request("/api/adaptive"+query)
        self.assertNotEqual(before,after)
        self.assertFalse(after["gate"]["weights_trained"])
        studies=collector.load_config(self.cfg)
        with collector.CollectorStore(self.db) as store:
            remote=list(store.export_rows(studies[self.digest]))
            self.assertEqual(len(remote),1)
            self.assertEqual(remote[0]["revision"],1)
            live=collector.build_live_report(store,studies[self.digest])
            self.assertEqual(live["active_latest_rows"],1)
            self.assertFalse(live["model_changed"])
        original=self.log.read_bytes()
        self.assertEqual(request("/api/feedback/consent",dict(ctx,enabled=False,version=1,private_analysis=False,public_aggregates=False))[0],200)
        with collector.CollectorStore(self.db) as store:
            self.assertEqual(len(list(store.export_rows(studies[self.digest]))),1)
        self.assertEqual(request("/api/feedback/remove",dict(ctx,confirm=False))[0],400)
        self.assertEqual(request("/api/feedback/remove",dict(ctx,confirm=True))[0],200)
        self.wait(lambda: request("/api/feedback/status"+query)[1]["removal"]["sent"]==1)
        with collector.CollectorStore(self.db) as store:
            self.assertEqual(list(store.export_rows(studies[self.digest])),[])
        self.assertEqual(self.log.read_bytes(),original)


if __name__ == "__main__":
    unittest.main()
