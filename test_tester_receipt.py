from __future__ import annotations
import json
from pathlib import Path
import tempfile
import unittest
from unittest import mock
import paired_manifest_bridge as bridge
import tester_receipt as tr
import make_synthetic_example as example

class ReceiptTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(prefix="csc-private-tester-")
        self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name).resolve()
        src=example.make(self.root/"prepared")
        self.dataset=src/"review"
        bridge.bridge(src/"engine_a/a.jsonl",src/"engine_b/b.csv",src/"targets.tsv",src/"engine_a",src/"engine_b",self.dataset)
        self.manifest=self.dataset/"manifest.json"
        import server
        self.digest=server.compute_study_digest(self.manifest)
        self.ratings=self.root/"synthetic-test-ratings.jsonl"
        self.out=self.root/"private-receipt.json"
        self.records=[]
        for item,a,b in (("demo-1","incorrect","incorrect"),("demo-1","incorrect","correct"),
                         ("demo-2","correct","correct"),("demo-3","skip","incorrect")):
            self.records.append({"reviewer":"PRIVATE_TEST_REVIEWER_XYZ","id":item,"study":self.digest,
                                 "timestamp":"2020-01-02T03:04:05Z","a":a,"b":b,
                                 "note":"PRIVATE_NOTE_AND_PATH_XYZ /secret/source", "note_a":"PRIVATE_AUDIO_XYZ"})
        self.write()

    def write(self):
        self.ratings.write_text("".join(json.dumps(r)+"\n" for r in self.records),encoding="utf-8")

    def build(self,**kwargs):
        options={"evidence_kind":"synthetic-mechanics","acknowledge_private_output":True,"setup_seconds":12,"review_seconds":42}
        return tr.build_receipt(self.manifest,self.ratings,self.out,**(options|kwargs))

    def test_exact_aggregate_privacy_scope_and_counts(self):
        result=self.build()
        self.assertEqual(result,json.loads(self.out.read_bytes()))
        self.assertEqual(result["coverage"],dict(manifest_items=3,rated_items=3,reviewer_ids_with_records=1,
            latest_reviewer_item_rows=3,superseded_rows=1,reviewed_pairs_including_skips=3))
        self.assertEqual(result["paired"],dict(evaluable=2,b_improved=1,b_regressed=0,both_correct=1,both_incorrect=0,excluded_with_skip=1))
        self.assertEqual(result["versions"],{"a":dict(correct=1,incorrect=1,skip=1,evaluable=2),
                                            "b":dict(correct=2,incorrect=1,skip=0,evaluable=3)})
        self.assertEqual(result["timing"]["setup_seconds"],12);self.assertEqual(result["timing"]["review_seconds"],42)
        self.assertEqual(result["evidence"]["kind"],"synthetic-mechanics")
        self.assertTrue(result["evidence"]["exact_study_binding_verified"])
        self.assertFalse(result["evidence"]["linguistic_improvement_certified"])
        self.assertEqual(result["sharing"],"private_only_not_approved_for_publication")
        import server
        self.assertEqual(result["software"]["verification_tool_version"],server.VERSION)
        self.assertIn(result["software"]["os_family"],("Windows","Linux","macOS","Other"))
        text=self.out.read_text()
        for forbidden in ("PRIVATE_TEST_REVIEWER_XYZ","PRIVATE_NOTE_AND_PATH_XYZ","PRIVATE_AUDIO_XYZ","/secret/source","demo-1","demo-2","demo-3",
                          "2020-01-02","Fabricated","a-render-1.wav","b-render-1.wav","study_sha256",self.digest,str(self.root)):
            self.assertNotIn(forbidden,text)
        self.assertEqual(set(result),{"schema_version","kind","sharing","software","evidence","timing","coverage","paired","versions","interpretation"})

    def test_no_opt_in_no_reads_no_output(self):
        with mock.patch.object(bridge,"_bounded_read",side_effect=AssertionError("unexpected read")):
            with self.assertRaises(tr.ReceiptError):self.build(acknowledge_private_output=False)
        self.assertFalse(self.out.exists())

    def test_legacy_unbound_ratings_refused(self):
        for row in self.records:row.pop("study")
        self.write()
        with self.assertRaises(tr.ReceiptError):self.build()
        self.assertFalse(self.out.exists())

    def test_wrong_binding_refused(self):
        for row in self.records:row["study"]="0"*64
        self.write()
        with self.assertRaises(tr.ReceiptError):self.build()
        self.assertFalse(self.out.exists())

    def test_mixed_binding_refused(self):
        self.records[0]["study"]="0"*64;self.write()
        with self.assertRaises(tr.ReceiptError):self.build()
        self.assertFalse(self.out.exists())

    def test_changed_wav_refused(self):
        p=self.dataset/"audio/a/demo-1.wav";raw=bytearray(p.read_bytes());raw[-1]^=1;p.write_bytes(raw)
        with self.assertRaises(tr.ReceiptError):self.build()
        self.assertFalse(self.out.exists())

    def test_changed_ratings_during_report_refused(self):
        import analyze
        orig=analyze.analyze_study
        def changed(*args):
            result=orig(*args);self.ratings.write_bytes(self.ratings.read_bytes()+b"\n");return result
        with mock.patch.object(analyze,"analyze_study",side_effect=changed):
            with self.assertRaises(tr.ReceiptError):self.build()
        self.assertFalse(self.out.exists())

    def test_output_no_overwrite(self):
        self.out.write_text("sentinel")
        with self.assertRaises(tr.ReceiptError):self.build()
        self.assertEqual(self.out.read_text(),"sentinel")

    def test_no_fabricated_timing_or_rights(self):
        result=self.build(setup_seconds=None,review_seconds=None,evidence_kind="owner-authorized-speech")
        self.assertIsNone(result["timing"]["setup_seconds"])
        self.assertIsNone(result["timing"]["review_seconds"])
        self.assertEqual(result["evidence"]["classification"],"tester_selected_not_independently_certified")
        self.assertFalse(result["evidence"]["linguistic_improvement_certified"])

    def test_bad_timing_evidence_rejected(self):
        for options in ({"setup_seconds":True},{"setup_seconds":-1},{"review_seconds":90000},{"evidence_kind":"public-release"}):
            with self.subTest(options=options):
                with self.assertRaises(tr.ReceiptError):self.build(**options)
                self.assertFalse(self.out.exists())

    def test_empty_ratings_refused(self):
        self.ratings.write_bytes(b"")
        with self.assertRaises(tr.ReceiptError):self.build()
        self.assertFalse(self.out.exists())

    def test_sanitized_errors_no_identifiers(self):
        self.records[0]["id"]="SECRET_INPUT_ID_XYZ";self.write()
        with self.assertRaises(tr.ReceiptError) as err:self.build()
        self.assertNotIn("SECRET_INPUT_ID_XYZ",str(err.exception))
        self.assertNotIn(str(self.root),str(err.exception))

if __name__=="__main__":unittest.main()
