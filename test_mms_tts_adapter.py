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
from pronunciation_overrides import model_revision_digest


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


    def write_override(self, *, status="approved_for_exact_preview", revision=None,
                       replacement="wordx", scope=None):
        path = self.root / "rules.json"
        doc = {"schema_version":1,"rules":[{
            "id":"rule-1","status":status,"target":"word","replacement":replacement,
            "scope":scope or {"exact_text":"fixture word","target_start":8,"target_end":12},
            "provenance":{"id":"synthetic-review","study":"f"*64,
                          "model_revision":revision or model_revision_digest(model_snapshot(self.model)[1])},
        }]}
        path.write_text(json.dumps(doc),encoding="utf-8")
        return path

    def speak_preview(self, text="fixture word", rules=None, enabled=True,
                      filename="preview.wav", **change):
        dest = self.root / filename
        args = {"model_dir":self.model,"text":text,"output":dest,"seed":99,
                "authorized":True,"engine_factory":self.engine_factory,
                "overrides":rules,"enable_approved_exact_preview":enabled}
        result = speak_baseline(**dict(args,**change))
        data=json.loads(dest.with_name(dest.name+".provenance.private.json").read_bytes())
        return result,data

    def test_exact_preview_opt_in_and_verified_snapshot(self):
        path=self.write_override()
        original=path.read_bytes()
        for rules,enabled in ((path,False),(None,True),(path,1)):
            with self.assertRaisesRegex(AdapterError,"both"):
                self.speak_preview(rules=rules,enabled=enabled)
            self.assertFalse((self.root/"preview.wav").exists())
        _,p=self.speak_preview(rules=path)
        self.assertEqual(p["kind"],"mms-tts-che-exact-preview-wave")
        self.assertEqual(p["model_revision"],model_revision_digest(model_snapshot(self.model)[1]))
        self.assertEqual(p["override_audit"]["status"],"applied")
        self.assertEqual(p["override_audit"]["applied"][0]["rule_id"],"rule-1")
        self.assertEqual(p["display_sha256"],hashlib.sha256(b"fixture word").hexdigest())
        self.assertEqual(p["input_sha256"],hashlib.sha256(b"fixture wordx").hexdigest())
        self.assertEqual(self.engine.calls,[(self.engine.encode("fixture wordx"),99)])
        self.assertTrue(p["display_text_unchanged"])
        self.assertFalse(p["trained_weights"])
        self.assertFalse(p["verified_pronunciation"])
        self.assertNotIn("text",p)
        self.assertEqual(path.read_bytes(),original)

    def test_exact_preview_wrong_model_candidate_disabled_and_other_context(self):
        scenarios = [
            ({"revision":"e"*64}, "fixture word"),
            ({"status":"candidate"}, "fixture word"),
            ({"status":"disabled"}, "fixture word"),
            ({}, "different word"),
        ]
        for i,(kw,text) in enumerate(scenarios):
            path=self.write_override(**kw)
            _,p=self.speak_preview(text=text,rules=path,filename=f"no-match-{i}.wav")
            self.assertEqual(p["kind"],"mms-tts-che-baseline-wave")
            self.assertEqual(p["override_audit"]["status"],"no_match")
            self.assertEqual(p["input_sha256"],p["display_sha256"])
            self.assertEqual(self.engine.calls,[(self.engine.encode(text),99)])

    def test_selected_model_changes_even_without_weight_change(self):
        path=self.write_override()
        (self.model/"tokenizer_config.json").write_text('{"changed":true}',encoding="utf-8")
        _,p=self.speak_preview(rules=path)
        self.assertEqual(p["override_audit"]["status"],"no_match")
        self.assertEqual(p["input_sha256"],p["display_sha256"])

    def test_preview_dotdot_sibling_and_model_subpath(self):
        path=self.write_override()
        _,p=self.speak_preview(rules=self.model/".."/path.name)
        self.assertEqual(p["override_audit"]["status"],"applied")
        inside=self.model/"private-rules.json"
        inside.write_bytes(path.read_bytes())
        with self.assertRaisesRegex(AdapterError,"outside"):
            self.speak_preview(rules=self.model/".."/self.model.name/inside.name,
                               filename="inside-refuse.wav")
        self.assertFalse((self.root/"inside-refuse.wav").exists())
        link=self.root/"redirect.json"
        try:
            link.symlink_to(inside)
        except OSError:
            # Some Windows CI accounts cannot create symlinks.
            return
        with self.assertRaisesRegex(AdapterError,"redirected"):
            self.speak_preview(rules=link,filename="link-refuse.wav")
        self.assertFalse((self.root/"link-refuse.wav").exists())

    def test_preview_identical_tokens_and_changed_rules_fail_closed(self):
        path=self.write_override(replacement="WORD")
        with self.assertRaisesRegex(AdapterError,"identical MMS token IDs"):
            self.speak_preview(rules=path)
        self.assertFalse((self.root/"preview.wav").exists())
        self.assertEqual(self.engine.calls,[])
        path=self.write_override()
        class ChangingRules(FakeEngine):
            def render(self,ids,seed):
                path.write_bytes(b"CHANGED-FAKE-RULES")
                return super().render(ids,seed)
        with self.assertRaisesRegex(AdapterError,"Override file changed"):
            self.speak_preview(rules=path,engine_factory=ChangingRules)
        self.assertFalse((self.root/"preview.wav").exists())
        self.assertFalse((self.root/"preview.wav.provenance.private.json").exists())

    def test_preview_never_passes_conflicting_rules_to_engine(self):
        path=self.write_override()
        doc=json.loads(path.read_bytes())
        other=dict(doc["rules"][0]);other.update(id="rule-2",replacement="wordy")
        doc["rules"].append(other)
        path.write_text(json.dumps(doc),encoding="utf-8")
        with self.assertRaisesRegex(ValueError,"overlapping"):
            self.speak_preview(rules=path)
        self.assertIsNone(self.engine)
        self.assertFalse((self.root/"preview.wav").exists())


if __name__ == "__main__":
    unittest.main()

