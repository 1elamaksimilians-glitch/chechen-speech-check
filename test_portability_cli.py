
"""Synthetic clean-checkout CLI regression under legacy Windows encoding.

No actual data or models. Tests copy the exact adjacent source into a fresh local tree.
"""
from __future__ import annotations
import ast,hashlib,json,os,shutil,subprocess,sys,tempfile,unittest
from pathlib import Path

HERE=Path(__file__).resolve().parent
SCRIPTS=("paired_manifest_bridge.py","make_synthetic_example.py","tester_receipt.py",
         "speech_gate.py","make_gate_mechanics_example.py")
CORE=("prepare_dataset.py","validation.py","server.py","analyze.py","journal.py",
      "feedback_outbox.py","contribution.py")

class PortabilityCLI(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(prefix="csc-clean-portability-")
        self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name).resolve()
        folder=self.root/"Clean checkout with spaces";folder.mkdir()
        self.bridge=folder/"portable source";self.bridge.mkdir()
        self.other=self.root/"Unrelated cwd";self.other.mkdir()
        self.assertTrue(all((HERE/n).is_file() for n in CORE),"Exact adjacent core files are required; no downloads.")
        for n in SCRIPTS+CORE:
            ast.parse((HERE/n).read_text("utf8"),feature_version=(3,10))
            shutil.copyfile(HERE/n,self.bridge/n)
        self.env=os.environ.copy();self.env["PYTHONIOENCODING"]="cp1251"
    def run_cli(self,name,*args,expected=0):
        proc=subprocess.run([sys.executable,"-B",str(self.bridge/name),*map(str,args)],
                 cwd=self.other,env=self.env,capture_output=True,timeout=60)
        self.assertEqual(proc.returncode,expected,(name,proc.returncode,proc.stdout,proc.stderr))
        self.assertNotIn(b"UnicodeEncodeError",proc.stdout+proc.stderr)
        self.assertNotIn(b"Traceback",proc.stdout+proc.stderr)
        proc.stdout.decode("ascii")
        return proc
    def fixture(self):
        source=self.root/"Synthetic input \U0001F9EA"
        out=self.root/"Synthetic output \U0001F680"
        proc=self.run_cli("make_synthetic_example.py","--out",source)
        self.assertTrue((source/"engine_a/a.jsonl").is_file())
        self.assertNotIn(str(source).encode("utf-8"),proc.stdout)
        args=["--a",source/"engine_a/a.jsonl","--b",source/"engine_b/b.csv","--targets",source/"targets.tsv",
              "--audio-root-a",source/"engine_a","--audio-root-b",source/"engine_b","--output",out]
        return source,out,args
    def test_missing_adjacent_core_never_imports_decoy(self):
        isolated=self.root/"missing core";isolated.mkdir()
        decoy=self.root/"unrelated adjacent project";decoy.mkdir()
        shutil.copyfile(self.bridge/"paired_manifest_bridge.py",isolated/"paired_manifest_bridge.py")
        sentinel=self.root/"decoy-imported"
        for name in ("prepare_dataset.py","validation.py"):
            (decoy/name).write_text("from pathlib import Path\nPath("+repr(str(sentinel))+").touch()\n",encoding="utf-8")
        env=self.env.copy();env["PYTHONPATH"]=str(decoy)
        code=("import paired_manifest_bridge as pb; "
              "exec('try:\\n pb.existing_importer()\\nexcept pb.BridgeError as e:\\n assert \"adjacent\" in str(e)\\nelse:\\n raise AssertionError(\"fallback occurred\")')")
        result=subprocess.run([sys.executable,"-B","-c",code],cwd=isolated,env=env,capture_output=True,timeout=20)
        self.assertEqual(result.returncode,0,(result.stdout,result.stderr));self.assertFalse(sentinel.exists())

    def test_legacy_console_unicode_paths_default_redaction_and_exclusive_output(self):
        source,out,args=self.fixture()
        for flags,kind in [(["--dry-run"],"VALIDATED"),([],"PREPARED")]:
            result=json.loads(self.run_cli("paired_manifest_bridge.py",*args,*flags).stdout)
            self.assertEqual(result["status"],kind)
            self.assertFalse(result["private_details_included"])
            self.assertEqual(result["items"],3)
            self.assertEqual(result["identical_pcm_control_pairs"],1)
            self.assertFalse(set(result)&{"manifest","manifest_sha256","planned_manifest_sha256","source_manifest_sha256"})
            if flags:self.assertFalse(out.exists())
        manifest=out/"manifest.json";receipt=json.loads((out/"bridge_receipt.json").read_bytes())
        self.assertEqual(receipt["manifest_sha256"],hashlib.sha256(manifest.read_bytes()).hexdigest())
        self.assertEqual(receipt["verified_items"],3);self.assertEqual(len(list((out/"audio").rglob("*.wav"))),6)
        snapshot={p:p.read_bytes() for p in out.rglob("*") if p.is_file()}
        retry=self.run_cli("paired_manifest_bridge.py",*args,expected=2)
        self.assertEqual(snapshot,{p:p.read_bytes() for p in out.rglob("*") if p.is_file()})
        self.assertNotIn(str(out).encode("utf-8"),retry.stderr)
    def test_explicit_private_details_ascii_json_preserves_bindings(self):
        source,out,args=self.fixture()
        result=json.loads(self.run_cli("paired_manifest_bridge.py",*args,"--private-details").stdout)
        self.assertTrue(result["private_details_included"])
        self.assertEqual(Path(result["manifest"]),out/"manifest.json")
        self.assertEqual(result["manifest_sha256"],hashlib.sha256((out/"manifest.json").read_bytes()).hexdigest())
        self.assertTrue(result["source_manifest_sha256"])
    def test_malformed_argument_or_source_redaction(self):
        sentinel="PRIVATE_ARG_SENTINEL"
        for name in ("make_synthetic_example.py","paired_manifest_bridge.py"):
            bad=self.run_cli(name,"--bad-flag",sentinel,expected=2)
            self.assertNotIn(sentinel.encode(),bad.stdout+bad.stderr)
        for name,args in (
            ("tester_receipt.py",["--manifest","x","--ratings","y","--output","z","--evidence-kind","synthetic-mechanics"]),
            ("make_gate_mechanics_example.py",["--out","dummy"])):
            bad=self.run_cli(name,*args,"--unknown="+sentinel,expected=2)
            self.assertNotIn(sentinel.encode(),bad.stdout+bad.stderr)
        _,out,args=self.fixture()
        (self.root/"Synthetic input \U0001F9EA"/"engine_a/a.jsonl").write_text('{"private":"PRIVATE_RAW_SENTINEL"}\n',encoding="utf-8")
        bad=self.run_cli("paired_manifest_bridge.py",*args,expected=2)
        self.assertNotIn(b"PRIVATE_RAW_SENTINEL",bad.stdout+bad.stderr);self.assertFalse(out.exists())
    def test_gate_and_receipt_clean_checkout_all_cli_exit_codes(self):
        for case,code,status in (("pass",0,"PASS"),("protected-regression",1,"REGRESSION_FAIL"),("all-skip",3,"INSUFFICIENT")):
            trial=self.root/(case+" \U0001F9EA")
            self.run_cli("make_gate_mechanics_example.py","--out",trial,"--case",case)
            manifest=trial/"study/manifest.json";ratings=trial/"fabricated-ratings.jsonl"
            out=trial/"gate-out.json"
            args=["--dataset",manifest,"--ratings",ratings,"--policy",trial/"gate-policy.json",
                  "--provenance",trial/"comparison-provenance.json","--out",out]
            r=self.run_cli("speech_gate.py",*args,expected=code)
            self.assertEqual(json.loads(r.stdout)["status"],status)
            self.assertTrue(out.is_file())
            r2=self.run_cli("speech_gate.py",*args,expected=2)
            self.assertEqual(json.loads(r2.stdout)["status"],"INVALID_INPUT")
            rec=trial/"tester-receipt.json"
            r3=self.run_cli("tester_receipt.py","--manifest",manifest,"--ratings",ratings,"--output",rec,
                "--evidence-kind","synthetic-mechanics","--acknowledge-private-output")
            body=json.loads(rec.read_bytes());self.assertEqual(body["sharing"],"private_only_not_approved_for_publication")
            for raw in (r.stdout,out.read_bytes(),r2.stdout,r3.stdout,rec.read_bytes()):
                self.assertNotIn(b"fabricated-mechanics",raw)
                self.assertNotIn(b"demo-1",raw)
                self.assertNotIn(b"fabricated-baseline-not-a-model",raw)
                self.assertNotIn(str(trial).encode("utf8"),raw)

if __name__=="__main__":unittest.main()
