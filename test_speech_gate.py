from __future__ import annotations
import hashlib,json,os,struct,subprocess,sys,tempfile,unittest,wave
from pathlib import Path
from unittest import mock
import paired_manifest_bridge as bridge
import speech_gate as sg

def file_sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def write_json(p,value):p.write_text(json.dumps(value,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
def wav(p,seed):
    with wave.open(str(p),"wb") as w:
        w.setparams((1,2,16000,0,"NONE","not compressed"))
        w.writeframes(struct.pack("<1600h",*((i*seed%1000)-500 for i in range(1600))))

class GateTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(prefix="csc-GATE_PRIVATE_PATH_SENTINEL-")
        self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name).resolve()
        src=self.root/"source";src.mkdir();a=src/"a";b=src/"b";a.mkdir();b.mkdir()
        self.ids=["GATE_PRIVATE_ID_"+str(i) for i in range(1,7)]
        manifest=[]
        for i,uid in enumerate(self.ids,1):
            pa=a/(uid+".wav");pb=b/(uid+".wav");wav(pa,11+i);wav(pb,41+i)
            text="GATE_PRIVATE_TEXT_SENTINEL 🧪 target "+str(i)
            lo=text.index("target")
            manifest.append(dict(id=uid,text=text,target_start=lo,target_end=lo+6,audio_a="a/"+pa.name,audio_b="b/"+pb.name))
        self.manifest=src/"manifest.json";write_json(self.manifest,{"schema_version":1,"items":manifest})
        _,_,server,_=sg._modules();self.digest=server.compute_study_digest(self.manifest)
        self.ratings=self.root/"ratings.jsonl";self.policy_path=self.root/"policy.json";self.provenance_path=self.root/"comparison.json";self.out=self.root/"gate-result.json"
        self.actor="GATE_PRIVATE_REVIEWER_SENTINEL"
        self.provenance={"schema_version":1,"kind":sg.PROVENANCE_KIND,"study_sha256":self.digest,"evidence_kind":"synthetic-mechanics",
           "operator_attestation":True,"versions":{"a":{"role":"baseline","model_revision":"GATE_PRIVATE_MODEL_A",
           "synthesis_config_sha256":"a"*64,"seed_schedule_sha256":"b"*64},"b":{"role":"candidate",
           "model_revision":"GATE_PRIVATE_MODEL_B","synthesis_config_sha256":"c"*64,"seed_schedule_sha256":"d"*64}},
           "intended_change":"GATE_PRIVATE_CHANGE_SENTINEL","source_scope":"GATE_PRIVATE_SOURCE_SENTINEL",
           "target_scope":"GATE_PRIVATE_TARGET_SENTINEL","heldout_description":"fabricated mechanics only"}
        self.policy={"schema_version":1,"kind":sg.POLICY_KIND,"expected_study_sha256":self.digest,
            "comparison_provenance_sha256":"","predeclared_policy":True,"assignment":{"reviewer":self.actor,"item_ids":list(self.ids),"sealed_canonical":True},
            "protected_item_ids":self.ids[:2],"thresholds":{"min_recorded_fraction_bps":10000,"min_evaluable_pairs":5,
            "min_paired_coverage_bps":8333,"max_any_skip_fraction_bps":1667,"max_a_skip_fraction_bps":1667,
            "max_b_skip_fraction_bps":1667,"min_paired_net_delta_bps":0,"max_regressed_pairs":1,
            "max_regressed_fraction_bps":2000,"min_protected_controls":2,"permitted_protected_regressions":0,
            "protected_must_be_evaluable":True,"min_relative_error_reduction_bps":5000}}
        pairs=[("correct","correct"),("correct","correct"),("incorrect","correct"),("incorrect","correct"),("correct","incorrect"),("skip","incorrect")]
        self.records=[dict(reviewer=self.actor,id=i,timestamp="2027-01-01T00:00:00+00:00",study=self.digest,revision=1 if j!=2 else 3,a=a,b=b,
                           note="GATE_PRIVATE_NOTE_SENTINEL",note_a="GATE_PRIVATE_NOTE_A",note_b="GATE_PRIVATE_NOTE_B")
                      for j,(i,(a,b)) in enumerate(zip(self.ids,pairs))]
        self.write()

    def write(self):
        write_json(self.provenance_path,self.provenance)
        self.policy["comparison_provenance_sha256"]=file_sha(self.provenance_path);write_json(self.policy_path,self.policy)
        self.ratings.write_text("".join(json.dumps(r,ensure_ascii=False)+"\n" for r in self.records),encoding="utf-8")

    def execute(self,out=True):return sg.gate(self.manifest,self.ratings,self.policy_path,self.provenance_path,self.out if out else None)
    def invalid(self,expected=None):
        with self.assertRaises(sg.GateError) as err:self.execute()
        if expected:self.assertEqual(err.exception.code,expected)
        self.assertFalse(self.out.exists())

    def ensure_redacted(self,raw):
        for secret in [*self.ids,self.actor,"GATE_PRIVATE_TEXT_SENTINEL","GATE_PRIVATE_NOTE_SENTINEL","GATE_PRIVATE_NOTE_A",
                       "GATE_PRIVATE_NOTE_B","GATE_PRIVATE_MODEL_A","GATE_PRIVATE_MODEL_B","GATE_PRIVATE_CHANGE_SENTINEL",
                       "GATE_PRIVATE_SOURCE_SENTINEL","GATE_PRIVATE_TARGET_SENTINEL","GATE_PRIVATE_PATH_SENTINEL",
                       self.digest,self.policy["comparison_provenance_sha256"],str(self.root),"Traceback"]:
            self.assertNotIn(secret,raw)

    def test_pass_exact_bound_counts_privacy_and_no_mutation(self):
        files={p:file_sha(p) for p in self.root.rglob("*") if p.is_file()}
        r=self.execute();self.assertEqual(r["status"],"PASS");self.assertEqual(r["exit_code"],0)
        self.assertEqual(r["coverage"]["expected_pairs"],6);self.assertEqual(r["coverage"]["recorded_pairs"],6)
        self.assertEqual(r["coverage"]["missing_pairs"],0);self.assertEqual(r["coverage"]["evaluable_pairs"],5)
        self.assertEqual(r["coverage"]["excluded_with_skip"],1);self.assertEqual(r["coverage"]["a_only_skip"],1)
        self.assertEqual(r["coverage"]["b_skips"],0);self.assertEqual(r["paired"]["b_improved"],2)
        self.assertEqual(r["paired"]["b_regressed"],1);self.assertEqual(r["paired"]["both_correct"],2)
        self.assertEqual(r["paired"]["net_delta"],.2);self.assertEqual(r["paired"]["relative_error_reduction"],.5)
        self.assertEqual(r["protected"],dict(expected=2,evaluable_confirmed_baseline=2,unresolved=0,regressions=0))
        self.assertTrue(all(v is True for v in r["threshold_checks"].values()))
        self.assertEqual(r["evidence"]["kind"],"synthetic-mechanics");self.assertFalse(r["evidence"]["all_language_quality_certified"])
        self.assertEqual(json.loads(self.out.read_bytes()),r);self.ensure_redacted(self.out.read_text())
        self.assertEqual(files,{p:file_sha(p) for p in files})
        self.assertEqual(r,self.execute(out=False))

    def test_protected_regression_blocks_despite_positive_net(self):
        self.records[0]["b"]="incorrect";self.records[4]["b"]="correct";self.write()
        r=self.execute();self.assertEqual(r["status"],"REGRESSION_FAIL");self.assertEqual(r["paired"]["net_delta"],.2)
        self.assertEqual(r["protected"]["regressions"],1);self.assertFalse(r["threshold_checks"]["protected_regression_limit"])
        self.assertIn("PROTECTED_REGRESSION_LIMIT_EXCEEDED",r["reason_codes"])

    def test_nonzero_protected_regression_allowance_refused(self):
        self.policy["thresholds"]["permitted_protected_regressions"]=1
        self.records[0]["b"]="incorrect";self.records[4]["b"]="correct";self.write()
        self.invalid("INVALID_POLICY")

    def test_hard_control_even_missing_evidence(self):
        self.records=self.records[:1];self.records[0]["b"]="incorrect";self.write()
        r=self.execute();self.assertEqual(r["exit_code"],1)
        self.assertIn("INSUFFICIENT_RECORDED_COVERAGE",r["reason_codes"])
        self.assertIn("PROTECTED_REGRESSION_LIMIT_EXCEEDED",r["reason_codes"])
        self.assertIsNone(r["threshold_checks"]["paired_net_delta"])

    def test_all_skip_insufficient(self):
        for r in self.records:r["a"]=r["b"]="skip"
        self.write();r=self.execute();self.assertEqual(r["exit_code"],3)
        self.assertEqual(r["coverage"]["evaluable_pairs"],0);self.assertEqual(r["coverage"]["both_skip"],6)
        self.assertIsNone(r["paired"]["net_delta"]);self.assertIsNone(r["paired"]["relative_error_reduction"])
        self.assertIn("NO_EVALUABLE_PAIRS",r["reason_codes"])

    def test_empty_valid_bound_study_insufficient_not_invalid(self):
        self.ratings.write_bytes(b"");r=self.execute();self.assertEqual(r["exit_code"],3)
        self.assertEqual(r["coverage"]["recorded_pairs"],0);self.assertEqual(r["coverage"]["missing_pairs"],6)
        self.assertTrue(r["evidence"]["exact_study_binding_verified"])

    def test_missing_coverage_not_threshold_inference(self):
        self.records=self.records[:3];self.write();r=self.execute();self.assertEqual(r["exit_code"],3)
        self.assertEqual(r["coverage"]["missing_pairs"],3);self.assertIsNone(r["threshold_checks"]["regression_count"])

    def test_unprotected_regression_quality_threshold(self):
        self.policy["thresholds"]["max_regressed_pairs"]=0;self.write()
        r=self.execute();self.assertEqual(r["exit_code"],1);self.assertIn("REGRESSION_COUNT_EXCEEDED",r["reason_codes"])

    def test_unequal_skips_excluded(self):
        self.policy["thresholds"]["max_a_skip_fraction_bps"]=1666;self.write()
        r=self.execute();self.assertEqual(r["exit_code"],3);self.assertIn("A_SKIP_LIMIT_EXCEEDED",r["reason_codes"])
        self.assertEqual(r["coverage"]["a_skips"],1);self.assertEqual(r["coverage"]["b_skips"],0)
        self.assertEqual(r["coverage"]["evaluable_pairs"],5);self.assertIsNone(r["threshold_checks"]["paired_net_delta"])

    def test_protected_baseline_drift_insufficient(self):
        self.records[0]["a"]="incorrect";self.write();r=self.execute();self.assertEqual(r["exit_code"],3)
        self.assertIn("PROTECTED_CONTROL_UNRESOLVED",r["reason_codes"]);self.assertEqual(r["protected"]["regressions"],0)

    def test_undefined_relative_baseline_insufficient(self):
        for r in self.records:r["a"]=r["b"]="correct"
        self.write();r=self.execute();self.assertEqual(r["exit_code"],3);self.assertIn("RELATIVE_BASELINE_UNDEFINED",r["reason_codes"])

    def test_unbound_nonempty_invalid(self):
        for r in self.records:r.pop("study")
        self.write();self.invalid("INVALID_RATINGS")

    def test_wrong_mixed_study_invalid(self):
        self.records[0]["study"]="0"*64;self.write();self.invalid("RATING_BINDING_MISMATCH")

    def test_duplicate_sealed_row_invalid(self):
        self.records.append(self.records[0]|{"revision":7});self.write();self.invalid("DUPLICATE_ASSIGNMENT")

    def test_unexpected_reviewer_invalid(self):
        self.records[0]["reviewer"]="someone_else";self.write();self.invalid("UNEXPECTED_ASSIGNMENT")

    def test_unexpected_item_invalid(self):
        self.records[0]["id"]="GATE_PRIVATE_UNKNOWN_ID";self.write();self.invalid("UNEXPECTED_ASSIGNMENT")

    def test_invalid_revision_and_extra_raw_journal_fields(self):
        for v in (0,-1,True,"1",2**54):
            with self.subTest(v=v):
                self.records[0]["revision"]=v;self.write();self.invalid("INVALID_RATINGS")
        self.records[0]["revision"]=1;self.records[0]["left_source"]="a";self.write();self.invalid("INVALID_RATINGS")

    def test_wrong_role_provenance_invalid(self):
        self.provenance["versions"]["a"]["role"]="candidate";self.write();self.invalid("INVALID_PROVENANCE")

    def test_unpinned_provenance_invalid(self):
        self.provenance_path.write_bytes(self.provenance_path.read_bytes()+b"\n");self.invalid("PROVENANCE_BINDING_MISMATCH")

    def test_manifest_target_text_change_invalid(self):
        m=json.loads(self.manifest.read_bytes());m["items"][0]["text"]+=" changed";write_json(self.manifest,m)
        self.invalid("STUDY_BINDING_MISMATCH")

    def test_wav_bytes_change_invalid(self):
        p=self.manifest.parent/"a"/(self.ids[0]+".wav");raw=bytearray(p.read_bytes());raw[-1]^=1;p.write_bytes(raw)
        self.invalid("STUDY_BINDING_MISMATCH")

    def test_assignment_manifest_must_match_exactly(self):
        self.policy["assignment"]["item_ids"].pop();self.policy["thresholds"]["min_evaluable_pairs"]=5
        self.policy["thresholds"]["max_regressed_pairs"]=1;self.write();self.invalid("ASSIGNMENT_MANIFEST_MISMATCH")

    def test_policy_impossible_and_malformed(self):
        th=self.policy["thresholds"]
        for key,v in (("min_evaluable_pairs",7),("min_paired_coverage_bps",10001),("max_a_skip_fraction_bps",True),
                      ("min_protected_controls",3),("protected_must_be_evaluable",False)):
            with self.subTest(key=key):
                old=th[key];th[key]=v;self.write();self.invalid("INVALID_POLICY");th[key]=old
        self.policy["protected_item_ids"].append("GATE_PRIVATE_UNKNOWN_ID");self.write();self.invalid("INVALID_POLICY")

    def test_output_no_overwrite(self):
        self.out.write_text("sentinel")
        with self.assertRaises(sg.GateError) as err:self.execute()
        self.assertEqual(err.exception.code,"OUTPUT_UNAVAILABLE");self.assertEqual(self.out.read_text(),"sentinel")

    def test_atomic_output_commit_failure_leaves_no_success_file(self):
        with mock.patch.object(sg.os,"link",side_effect=OSError("PRIVATE_ERROR_PATH_SENTINEL")):
            self.invalid("OUTPUT_UNAVAILABLE")
        self.assertFalse(any(self.root.glob(".csc-gate-*.tmp")))

    def test_input_changed_after_calculation(self):
        import analyze
        orig=analyze._summary
        def changed(*args):
            result=orig(*args);self.ratings.write_bytes(self.ratings.read_bytes()+b"\n");return result
        with mock.patch.object(analyze,"_summary",side_effect=changed):self.invalid("INPUT_CHANGED")

    def test_malformed_duplicate_json_keys(self):
        self.ratings.write_bytes(b'{"id":"one","id":"two"}\n');self.invalid("INVALID_RATINGS")

    def test_cli_status_exit_and_redaction_every_case(self):
        script=Path(sg.__file__)
        def cli(extra=()):
            args=[sys.executable,"-B",str(script),"--dataset",str(self.manifest),"--ratings",str(self.ratings),
                  "--policy",str(self.policy_path),"--provenance",str(self.provenance_path),"--quiet",*extra]
            p=subprocess.run(args,capture_output=True,encoding="utf-8",timeout=10)
            self.ensure_redacted(p.stdout+p.stderr);self.assertEqual(p.stderr,"")
            result=json.loads(p.stdout);self.assertEqual(set(result),{"status","reason_codes"})
            return p.returncode,result["status"]
        self.assertEqual(cli(),(0,"PASS"))
        self.records[0]["b"]="incorrect";self.write();self.assertEqual(cli(),(1,"REGRESSION_FAIL"))
        self.records=[];self.write();self.assertEqual(cli(),(3,"INSUFFICIENT"))
        self.provenance["study_sha256"]="0"*64;self.write();self.assertEqual(cli(),(2,"INVALID_INPUT"))
        self.assertEqual(cli(["--unexpected","GATE_PRIVATE_PATH_SENTINEL"]),(2,"INVALID_INPUT"))
        self.assertFalse(self.out.exists())

if __name__=="__main__":unittest.main()
