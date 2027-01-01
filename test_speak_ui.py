"""Synthetic local tests for the ordinary-user MMS Speak utility."""
from __future__ import annotations

import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from unittest import mock
import wave

import speak_ui as ui


def pcm():
    buf=io.BytesIO()
    with wave.open(buf,"wb") as w:
        w.setnchannels(1);w.setsampwidth(2);w.setframerate(16000)
        w.writeframes((41).to_bytes(2,"little",signed=True)*1600)
    return buf.getvalue()


class Tests(unittest.TestCase):
    def web(self,synth,rate=6):
        srv=ui.SpeakServer(0,synth,per_minute=rate)
        thread=threading.Thread(target=srv.serve_forever,kwargs={"poll_interval":.05},daemon=True)
        thread.start()
        self.assertEqual(srv.server_address[0],"127.0.0.1")
        def stop():
            srv.shutdown();srv.server_close();thread.join(timeout=3)
            self.assertFalse(thread.is_alive())
        self.addCleanup(stop)
        return srv

    def request(self,srv,body=None,*,headers=None,raw=None,path=None):
        base=f"http://127.0.0.1:{srv.server_port}"
        if body is None and raw is None:
            req=urllib.request.Request(base+(path or "/"),headers=headers or {})
        else:
            h={"Content-Type":"application/json","Origin":base,"X-CSC-Speak-Nonce":srv.nonce}
            h.update(headers or {})
            req=urllib.request.Request(base+(path or "/api/speak"),data=json.dumps(body).encode("utf-8") if raw is None else raw,
                                       headers=h,method="POST")
        opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
        try:r=opener.open(req,timeout=5)
        except urllib.error.HTTPError as error:r=error
        with r:return r.status,r.headers.get("Content-Type"),r.read(),r.headers

    @staticmethod
    def body(text="Synthetic private text"):
        return {"text":text,"confirm_noncommercial_text_rights":True}

    def test_page_and_valid_audio(self):
        calls=[]
        srv=self.web(lambda text:(calls.append(text),pcm())[1])
        code,typ,body,headers=self.request(srv)
        self.assertEqual((code,typ),(200,"text/html; charset=utf-8"))
        self.assertIn(b"CC BY-NC 4.0",body)
        self.assertIn(b"facebook/mms-tts-che",body)
        self.assertIn("connect-src 'self'",headers["Content-Security-Policy"])
        self.assertIn("frame-ancestors 'none'",headers["Content-Security-Policy"])
        self.assertNotIn(b"https://",body)
        result=self.request(srv,self.body())
        self.assertEqual(result[:3],(200,"audio/wav",pcm()))
        self.assertEqual(calls,["Synthetic private text"])
        self.assertEqual(ui.checked_wav(result[2]),pcm())

    def test_wrong_host_origin_nonce_and_no_consent(self):
        calls=[]
        srv=self.web(lambda text:(calls.append(text),pcm())[1])
        for h in ({"Host":"malicious.invalid"},{"Origin":"https://malicious.invalid"},
                  {"X-CSC-Speak-Nonce":"0"*48}):
            self.assertEqual(self.request(srv,self.body(),headers=h)[0],403)
        self.assertEqual(self.request(srv,dict(self.body(),confirm_noncommercial_text_rights=False))[0],400)
        self.assertEqual(self.request(srv,dict(self.body(),confirm_noncommercial_text_rights=1))[0],400)
        self.assertEqual(calls,[])

    def test_reject_schema_text_and_body_limits(self):
        srv=self.web(lambda text:pcm())
        for value in (dict(self.body(),path="secret"),self.body(""),self.body("x"*501),
                      self.body("text\ncontrol"),self.body(None)):
            self.assertEqual(self.request(srv,value)[0],400)
        self.assertEqual(self.request(srv,raw=b"x"*(ui.MAX_BODY+1))[0],413)
        self.assertEqual(self.request(srv,raw=b'{"text":"a","text":"b","confirm_noncommercial_text_rights":true}')[0],400)
        self.assertEqual(self.request(srv,self.body(),headers={"Content-Type":"text/plain"})[0],415)

    def test_rate_limit(self):
        srv=self.web(lambda text:pcm(),rate=1)
        self.assertEqual(self.request(srv,self.body())[0],200)
        code,_,_,headers=self.request(srv,self.body())
        self.assertEqual(code,429)
        self.assertGreater(int(headers["Retry-After"]),0)

    def test_single_generation_and_no_queue(self):
        entered=threading.Event();release=threading.Event();results=[]
        calls=[]
        def slow(text):
            calls.append(text);entered.set()
            if not release.wait(5):raise RuntimeError("test timed out")
            return pcm()
        srv=self.web(slow)
        t=threading.Thread(target=lambda:results.append(self.request(srv,self.body())),daemon=True)
        t.start()
        try:
            self.assertTrue(entered.wait(2))
            self.assertEqual(self.request(srv,self.body("second"))[0],409)
            self.assertEqual(len(calls),1)
        finally:
            release.set();t.join(4)
        self.assertEqual(results[0][0],200)

    def test_synthesis_error_and_invalid_wav(self):
        for error,status in ((ui.SpeakError("generation_timeout"),504),(ui.SpeakError("not public detail"),503)):
            def broken(text,err=error):raise err
            srv=self.web(broken)
            code,_,raw,_=self.request(srv,self.body())
            self.assertEqual(code,status)
            self.assertNotIn(b"not public detail",raw)
        srv=self.web(lambda text:b"not WAV")
        self.assertEqual(self.request(srv,self.body())[0],503)

    def test_subprocess_uses_text_file_and_removes_private_temporary_files(self):
        with tempfile.TemporaryDirectory() as name:
            root=Path(name);model=root/"dummy";model.mkdir();adapter=root/"dummy_adapter.py"
            # Synthetic fake adapter ensures user text isn't on command line,
            # the input is unchanged, and output is generated under local temp.
            adapter.write_text("""
import sys,wave,os
from pathlib import Path
assert sys.argv[1]=='speak'
assert '--text' not in sys.argv
assert '--text-file' in sys.argv
assert os.environ['HF_HUB_OFFLINE']=='1'
assert os.environ['TRANSFORMERS_OFFLINE']=='1'
p=Path(sys.argv[sys.argv.index('--text-file')+1]);o=Path(sys.argv[sys.argv.index('--out')+1])
assert p.read_text(encoding='utf-8')=='Synthetic private text'
assert '--confirm-noncommercial-text-rights' in sys.argv
with wave.open(str(o),'wb') as w:
 w.setnchannels(1);w.setsampwidth(2);w.setframerate(16000);w.writeframes(b'\\x00\\x00'*160)
""".strip(),encoding="utf-8")
            synth=ui.SubprocessSynth(sys.executable,model,adapter=adapter,temp_root=root,timeout=10)
            raw=synth("Synthetic private text")
            self.assertEqual(ui.checked_wav(raw),raw)
            self.assertFalse(list(root.glob("csc-speak-*")))
            with mock.patch.object(ui.subprocess,"run",side_effect=subprocess.TimeoutExpired("synthetic",5)):
                self.assertRaises(ui.SpeakError,synth,"Synthetic private text")
            self.assertFalse(list(root.glob("csc-speak-*")))

    def test_wav_validation_reject_wrong_rate_and_other_shape(self):
        buf=io.BytesIO()
        with wave.open(buf,"wb") as w:
            w.setnchannels(1);w.setsampwidth(2);w.setframerate(8000);w.writeframes(b"\x00\x00"*80)
        self.assertRaises(ui.SpeakError,ui.checked_wav,buf.getvalue())
        self.assertRaises(ui.SpeakError,ui.checked_wav,b"x"*(ui.MAX_WAV_BYTES+1))


if __name__=="__main__":
    unittest.main()

