"""Dependency-free MMS adapter tests with fabricated model/engine and private temp files.

No actual model is loaded, downloaded or modified. Real inference is a separate
operator-controlled smoke check; these tests exercise the adapter contract.
"""
import csv
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
import wave

from mms_tts_adapter import (
    AdapterError, SOURCE_FIELDS, MAX_PAIRS, model_snapshot, prepare_mms_pairs,
    map_weight_norm_keys, speak_baseline,
)
from server import compute_study_digest


class FakeEngine:
    sampling_rate = 16000
    versions = {"engine":"fabricated-test", "device":"cpu"}

    def __init__(self, path):
        self.path = path
        self.calls = []

    def encode(self, text):
        # Deliberately imitate one tokenizer collapse without a real model.
        return [0] + [ord(c) for c in text.lower().replace(",", "") if c != "\u0301"] + [0]

    def render(self, ids, seed):
        self.calls.append((ids, seed))
        n = 0.1 if ids[-2] == ord("x") else 0.2
        return [n, -n] * 800


class MMSAdapterTest(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="csc-mms-adapter-test-")
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        self.model = self.root / "model"
        self.model.mkdir()
        (self.model / "config.json").write_text(json.dumps({"model_type":"vits","sampling_rate":16000}), encoding="utf-8")
        (self.model / "vocab.json").write_text(json.dumps({"\u0430":1,"\u043d":2,"\u0445":3,"\u04cf":4}), encoding="utf-8")
        (self.model / "model.safetensors").write_bytes(b"TEST-FIXTURE-NOT-MODEL-WEIGHTS")
        for f in ("tokenizer_config.json","special_tokens_map.json"):
            (self.model/f).write_text("{}",encoding="utf-8")
        self.items = self.root / "items.tsv"
        self.dest = self.root / "private-output"
        self.engine = None
        self.write_rows([["item-1","fixture \u04cf\u0431",8,10,"fixture x"],
                         ["item-2","dummy word",6,10,"dummy xxx"]])

    def write_rows(self, rows):
        with self.items.open("w",encoding="utf-8",newline="") as f:
            w = csv.writer(f, delimiter="\t")
            w.writerow(SOURCE_FIELDS)
            w.writerows(rows)

    def engine_factory(self, path):
        self.engine = FakeEngine(path)
        return self.engine

    def prepare(self, **kw):
        args = {"model_dir":self.model,"items":self.items,"output":self.dest,
                "seed":37,"authorized":True,"engine_factory":self.engine_factory}
        args.update(kw)
        return prepare_mms_pairs(**args)

    def test_rights_declaration_and_invalid_seed(self):
        for val in (False, None, 1):
            with self.assertRaises(AdapterError):
                self.prepare(authorized=val)
        for val in (-1, 2**32, True):
            with self.assertRaises(AdapterError):
                self.prepare(seed=val)
        self.assertFalse(self.dest.exists())

    def test_private_valid_pairs_pinned_hash_same_seed(self):
        source_before = self.items.read_bytes()
        model_before = model_snapshot(self.model)[1]
        manifest = self.prepare()
        self.assertEqual(manifest,self.dest/"manifest.json")
        data = json.loads(manifest.read_text(encoding="utf-8"))
        self.assertEqual(data["items"][0]["text"],"fixture \u04cf\u0431")
        self.assertEqual(data["items"][0]["text"][8:10],"\u04cf\u0431")
        self.assertNotIn("input_b",data["items"][0])
        self.assertNotEqual(data["items"][0]["audio_a"],data["items"][0]["audio_b"])
        for row in data["items"]:
            for side in ("a","b"):
                with wave.open(str(self.dest/row["audio_"+side]),"rb") as w:
                    self.assertEqual(w.getparams()[:4],(1,2,16000,1600))
                    self.assertEqual(len(w.readframes(1600)),3200)
        digest = compute_study_digest(manifest)
        self.assertTrue(digest)
        p = json.loads((self.dest/"provenance.private.json").read_text(encoding="utf-8"))
        self.assertTrue(p["private"])
        self.assertFalse(p["verified_pronunciation"])
        self.assertFalse(p["trained_weights"])
        self.assertEqual(p["model_files"],model_before)
        self.assertEqual(p["source_tsv"]["sha256"],hashlib.sha256(source_before).hexdigest())
        self.assertEqual(p["items"][0]["input_b"],"fixture x")
        self.assertFalse(p["items"][0]["identical_pcm_wav"])
        self.assertEqual([seed for _,seed in self.engine.calls],[37,37,38,38])
        self.assertEqual(self.items.read_bytes(),source_before)
        self.assertEqual(model_snapshot(self.model)[1],model_before)

    def test_existing_destination_and_model_directory_refused(self):
        self.dest.mkdir()
        marker = self.dest/"untouched"
        marker.write_bytes(b"keep")
        with self.assertRaises(ValueError):
            self.prepare()
        self.assertEqual(marker.read_bytes(),b"keep")
        inside = self.model/"private-output"
        with self.assertRaises(AdapterError):
            self.prepare(output=inside)
        self.assertFalse(inside.exists())

    def test_bad_ids_duplicates_spans_and_controls_refused(self):
        for rows in ([["../path","abc",0,1,"ax"]],
                     [["NUL","abc",0,1,"ax"]],
                     [["item","abc",0,1,"ax"],["ITEM","def",0,1,"dx"]],
                     [["item","a\u0301bc",0,1,"ax"]],
                     [["item","abc",0,5,"ax"]],
                     [["item","abc",0,1,"\n"]],
                     [["item","a"*501,0,1,"ax"]]):
            with self.subTest(rows=len(rows)):
                self.write_rows(rows)
                with self.assertRaises(AdapterError):
                    self.prepare()
                self.assertFalse(self.dest.exists())

    def test_tokenizer_identical_inputs_refused_before_any_output(self):
        for candidate in ("ABC","a\u0301bc","a,bc"):
            self.write_rows([["item","abc",0,1,candidate]])
            with self.assertRaisesRegex(AdapterError,"identical MMS token IDs"):
                self.prepare()
            self.assertFalse(self.dest.exists())
            self.assertEqual(self.engine.calls,[])

    def test_input_limit_refused(self):
        self.write_rows([[f"i{i}","test",0,1,"tx"] for i in range(MAX_PAIRS+1)])
        with self.assertRaises(AdapterError):
            self.prepare()
        self.assertFalse(self.dest.exists())

    def test_model_wrong_format_pickle_refused(self):
        p = self.model/"pytorch_model.bin"
        p.write_bytes(b"NOT A MODEL")
        with self.assertRaises(AdapterError):
            self.prepare()
        self.assertFalse(self.dest.exists())

    def test_invalid_wave_cleanup_new_files_only(self):
        class BrokenEngine(FakeEngine):
            def render(self, ids, seed):
                return [float("nan")]
        with self.assertRaises(AdapterError):
            self.prepare(engine_factory=BrokenEngine)
        self.assertFalse(self.dest.exists())
        self.assertTrue(self.items.exists())
        self.assertTrue((self.model/"model.safetensors").exists())

    def test_detect_changed_model_fixture(self):
        class ChangedFixtureEngine(FakeEngine):
            def render(self, ids, seed):
                # This mutation is intentionally restricted to our fabricated temp fixture.
                (self.path/"model.safetensors").write_bytes(b"CHANGED-FAKE-MODEL")
                return super().render(ids,seed)
        with self.assertRaisesRegex(AdapterError,"changed"):
            self.prepare(engine_factory=ChangedFixtureEngine)
        self.assertFalse(self.dest.exists())

    def test_identical_pcm_flag_not_approval(self):
        class SameWaveEngine(FakeEngine):
            def render(self,ids,seed):
                return [0.2,-0.2]*40
        self.prepare(engine_factory=SameWaveEngine)
        result=json.loads((self.dest/"provenance.private.json").read_text(encoding="utf-8"))
        self.assertTrue(result["items"][0]["identical_pcm_wav"])
        self.assertFalse(result["verified_pronunciation"])

    def test_strict_key_mapping_only_known_weight_norm_aliases(self):
        old = {"layer.weight_g":"g","layer.weight_v":"v","other":"same"}
        new = {"layer.parametrizations.weight.original0","layer.parametrizations.weight.original1","other"}
        mapped,count=map_weight_norm_keys(old,new)
        self.assertEqual(count,2)
        self.assertEqual(mapped["layer.parametrizations.weight.original0"],"g")
        reverse,revcount=map_weight_norm_keys(mapped,set(old))
        self.assertEqual(reverse,old)
        self.assertEqual(revcount,2)
        exact,none=map_weight_norm_keys(old,set(old))
        self.assertEqual(exact,old)
        self.assertEqual(none,0)
        for bad in ({"other":"same"}, dict(old,unknown="x"),
                    dict(old,**{"layer.parametrizations.weight.original0":"duplicate"})):
            with self.assertRaises(AdapterError):
                map_weight_norm_keys(bad,new)

    def test_speak_private_baseline_wave_and_no_overwrite(self):
        dest=self.root/"baseline.wav"
        source_before=model_snapshot(self.model)[1]
        args={"model_dir":self.model,"text":"fixture","output":dest,"seed":99,
              "authorized":True,"engine_factory":self.engine_factory}
        self.assertEqual(speak_baseline(**args),dest)
        with wave.open(str(dest),"rb") as f:
            self.assertEqual(f.getparams()[:4],(1,2,16000,1600))
        data=json.loads(dest.with_name(dest.name+".provenance.private.json").read_text(encoding="utf-8"))
        self.assertEqual(data["kind"],"mms-tts-che-baseline-wave")
        self.assertFalse(data["verified_pronunciation"])
        self.assertFalse(data["trained_weights"])
        self.assertEqual(data["seed"],99)
        self.assertEqual(data["input_sha256"],hashlib.sha256(b"fixture").hexdigest())
        self.assertNotIn("text",data)
        old=dest.read_bytes()
        with self.assertRaises(AdapterError):
            speak_baseline(**args)
        self.assertEqual(dest.read_bytes(),old)
        self.assertEqual(model_snapshot(self.model)[1],source_before)

    def test_speak_unsafe_destination_and_missing_consent_refused(self):
        opts={"model_dir":self.model,"text":"fiction","output":self.root/"baseline.wav",
              "authorized":True,"engine_factory":self.engine_factory}
        for change in ({"authorized":False},{"output":self.model/"baseline.wav"},
                       {"output":self.root/"NUL.wav"},{"text":"a"*501}):
            with self.assertRaises(ValueError):
                speak_baseline(**dict(opts,**change))
        self.assertFalse((self.root/"baseline.wav").exists())
        self.assertFalse((self.model/"baseline.wav").exists())


if __name__ == "__main__":
    unittest.main()

