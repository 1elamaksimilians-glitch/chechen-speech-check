"""Quickstart tests use only synthetic fixtures and isolated loopback ports."""
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from urllib.parse import urlencode
from urllib.request import build_opener, ProxyHandler

import quickstart

ROOT = Path(__file__).resolve().parent
OPENER = build_opener(ProxyHandler({}))
UTF8_ENV = {**os.environ,"PYTHONUTF8":"1","PYTHONIOENCODING":"utf-8"}


class QuickstartTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="csc-quickstart-qa-")
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.ratings = self.root / "ratings.jsonl"

    def args(self,*extra):
        return [sys.executable,"-B",str(ROOT/"quickstart.py"),"--no-browser",*map(str,extra)]

    def run_cli(self,*extra):
        return subprocess.run(self.args(*extra),cwd=ROOT,capture_output=True,text=True,
                              encoding="utf-8",env=UTF8_ENV,timeout=10)

    def test_synthetic_quickstart_actual_loopback(self):
        proc=subprocess.Popen(self.args("--ratings",self.ratings),cwd=ROOT,stdout=subprocess.PIPE,
                              stderr=subprocess.PIPE,text=True,encoding="utf-8",env=UTF8_ENV)
        try:
            label=proc.stdout.readline().strip()
            self.assertIn("Synthetic non-speech demo",label)
            self.assertIn("sharing is off",proc.stdout.readline())
            line=proc.stdout.readline().strip()
            self.assertIn("http://127.0.0.1:",line)
            base=line.split("http://",1)[1]
            url="http://"+base.rstrip("/")
            with OPENER.open(url+"/",timeout=5) as response:
                self.assertEqual(response.status,200)
            with OPENER.open(url+"/api/items?reviewer=quickstart-qa",timeout=5) as response:
                data=json.load(response)
            self.assertEqual(len(data["items"]),3)
            query=urlencode(dict(reviewer="quickstart-qa",study=data["study"],epoch=data["epoch"]))
            with OPENER.open(url+"/api/feedback/status?"+query,timeout=5) as response:
                feedback=json.load(response)
            self.assertFalse(feedback["configured"])
            self.assertFalse(self.ratings.exists())
            self.assertFalse(self.ratings.with_name("ratings.jsonl.feedback.sqlite3").exists())
        finally:
            if proc.poll() is None:
                proc.terminate();proc.wait(timeout=5)
            proc.stdout.close();proc.stderr.close()

    def test_invalid_paths_fail_without_private_writes(self):
        absent=self.root/"missing.json"
        result=self.run_cli("--dataset",absent,"--ratings",self.ratings)
        self.assertEqual(result.returncode,2)
        self.assertFalse(self.ratings.exists())
        forbidden=ROOT/"unused-quickstart-private-test.jsonl"
        self.assertFalse(forbidden.exists())
        result=self.run_cli("--ratings",forbidden)
        self.assertEqual(result.returncode,2)
        self.assertFalse(forbidden.exists())
        self.assertFalse(forbidden.with_name(forbidden.name+".lock").exists())

    def test_busy_explicit_port_never_kills_other_listener(self):
        with socket.socket() as other:
            other.bind(("127.0.0.1",0));other.listen(1)
            port=other.getsockname()[1]
            result=self.run_cli("--ratings",self.ratings,"--port",port)
            self.assertEqual(result.returncode,2)
            self.assertFalse(self.ratings.exists())
            with socket.create_connection(("127.0.0.1",port),timeout=2):
                other.settimeout(2)
                peer,_=other.accept();peer.close()

    def test_external_endpoint_rejected_before_receiving_ratings(self):
        secret=self.root/"token.txt"
        secret.write_text("a"*64,encoding="ascii")
        result=self.run_cli("--ratings",self.ratings,"--feedback-endpoint",
                            "http://example.invalid:8765/v1/events","--feedback-token-file",secret)
        self.assertEqual(result.returncode,2)
        self.assertFalse(self.ratings.exists())
        self.assertFalse(self.ratings.with_name("ratings.jsonl.feedback.sqlite3").exists())

    def test_browser_helper_mocked(self):
        with patch.object(quickstart.webbrowser,"open",return_value=True) as browser:
            quickstart.open_local_page("http://127.0.0.1:32123/")
            browser.assert_called_once_with("http://127.0.0.1:32123/",new=2)


if __name__ == "__main__":
    unittest.main()
