"""Fake recognizer tests: no model inference, downloads, speech claims or real data."""
import copy
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
import wave

import asr_review as ar
import mms_asr_adapter as m


class AdapterTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.model = self.root / "local_model"
        self.model.mkdir()
        for name, value in {
            "config.json": {"model_type": "wav2vec2", "architectures": ["Wav2Vec2ForCTC"], "adapter_attn_dim": 16},
            "preprocessor_config.json": {"sampling_rate": 16000},
            "tokenizer_config.json": {"tokenizer_class": "Wav2Vec2CTCTokenizer"},
            "vocab.json": {"che": {"x": 0, "y": 1}},
        }.items():
            (self.model / name).write_text(json.dumps(value), encoding="utf-8")
        # These are inert fixtures; the fake recognizer below never opens them as model weights.
        (self.model / "model.safetensors").write_bytes(b"fixture, not a checkpoint")
        (self.model / "adapter.che.safetensors").write_bytes(b"fixture adapter, not model weights")
        self.wav = self.root / "clip.wav"
        self.write_wav()
        self.src = self.root / "clips.json"
        self.output = self.root / "suggestions.json"
        self.row = dict(id="item-a", audio="clip.wav", source_group="source-a",
                        start_ms=1000, end_ms=1600, domain="book",
                        rights=dict(private_review=True, training_use=False,
                                    redistribute_audio=False, publish_derived_model=False))
        self.rows = [self.row]
        self.write_source()
        self.calls = []

    def write_wav(self, rate=16000, chans=1, width=2):
        with wave.open(str(self.wav), "wb") as w:
            w.setparams((chans, width, rate, 0, "NONE", ""))
            w.writeframes(b"\x00" * int(rate*.6) * chans * width)

    def write_source(self):
        self.src.write_text(json.dumps(dict(schema_version=1, kind=m.INPUT_KIND,
                                            items=self.rows)), encoding="utf-8")

    def factory(self, root, language, device):
        self.calls.append((root, language, device))
        outer = self

        class FakeRecognizer:
            def transcribe(self, pcm):
                outer.assertEqual(len(pcm), 9600*2)
                outer.assertEqual(pcm[:2], b"\0\0")
                return "synthetic unreviewed output"
        return FakeRecognizer()

    def generate(self, **kw):
        args = dict(input_manifest=self.src, model_dir=self.model, model_id="local-mms",
                    revision="pinned-fixture", language="che", device="cpu",
                    recognizer_factory=self.factory)
        return m.generate_suggestions(**{**args, **kw})

    def test_roundtrip_into_asr_review_no_trainable_target(self):
        value = self.generate()
        self.assertEqual(value["kind"], ar.SOURCE_KIND)
        self.assertEqual(len(self.calls), 1)
        self.assertEqual(self.calls[0], (self.model.resolve(),"che","cpu"))
        row = value["items"][0]
        self.assertEqual(row["domain"], "book")
        self.assertEqual(row["rights"], self.row["rights"])
        self.assertIsNone(row["preferred_model"])
        self.assertIsNone(row["suggestions"][0]["confidence"])
        self.assertEqual(row["suggestions"][0]["text"], "synthetic unreviewed output")
        self.assertRegex(row["suggestions"][0]["revision"], r"^pinned-fixture@sha256:[a-f0-9]{64}$")
        self.assertNotIn(str(self.model), json.dumps(value))
        ar._write_new(self.output, value)
        review_doc = ar.prepare(self.output)
        review = self.root / "review.json"
        ar._write_new(review, review_doc)
        answers = self.root / "answers.json"
        ar._write_new(answers, ar.answer_template(review,"local-reviewer"))
        self.assertEqual(ar.ingest(review,answers), [])
        self.assertIsNone(json.loads(answers.read_text())["items"][0]["human_text"])

    def test_model_digest_pins_actual_fixture_asset(self):
        first=self.generate()["items"][0]["suggestions"][0]["revision"]
        (self.model/"adapter.che.safetensors").write_bytes(b"changed")
        second=self.generate()["items"][0]["suggestions"][0]["revision"]
        self.assertNotEqual(first,second)

    def test_private_review_required_before_recognizer(self):
        self.row["rights"]["private_review"]=False
        self.write_source()
        with self.assertRaises(ValueError):
            self.generate()
        self.assertEqual(self.calls,[])

    def test_unsupported_pcm_rejected_before_recognizer(self):
        for rate,chans,width in ((8000,1,2),(16000,2,2),(16000,1,1)):
            with self.subTest(rate=rate,chans=chans,width=width):
                self.write_wav(rate,chans,width)
                with self.assertRaises(ValueError):
                    self.generate()
        self.assertEqual(self.calls,[])

    def test_missing_local_adapter_and_vocab_no_recognizer(self):
        adapter=self.model/"adapter.che.safetensors"
        adapter.unlink()
        with self.assertRaises((ValueError,OSError)):
            self.generate()
        self.assertEqual(self.calls,[])
        adapter.write_bytes(b"fixture")
        (self.model/"vocab.json").write_text(json.dumps({"other":{"x":0}}),encoding="utf-8")
        with self.assertRaises(ValueError):
            self.generate()
        self.assertEqual(self.calls,[])

    def test_remote_code_config_and_pickle_only_refused(self):
        path=self.model/"config.json"
        cfg=json.loads(path.read_text())
        path.write_text(json.dumps({**cfg,"auto_map":{"AutoModel":"evil.py"}}),encoding="utf-8")
        with self.assertRaises(ValueError):
            self.generate()
        self.assertEqual(self.calls,[])
        path.write_text(json.dumps(cfg),encoding="utf-8")
        (self.model/"model.safetensors").unlink()
        (self.model/"pytorch_model.bin").write_bytes(b"not loading pickle")
        with self.assertRaises(ValueError):
            self.generate()
        self.assertEqual(self.calls,[])

    def test_shard_index_escapes_refused(self):
        (self.model/"model.safetensors").unlink()
        (self.model/"model.safetensors.index.json").write_text(
            json.dumps({"weight_map":{"x":"../outside.safetensors"}}),encoding="utf-8")
        with self.assertRaises(ValueError):
            self.generate()
        self.assertEqual(self.calls,[])

    def test_paths_not_revision_labels_and_explicit_device(self):
        for kw in (dict(model_id="C:/private/data"),dict(revision="../secret"),dict(device="auto"),dict(language="../che")):
            with self.subTest(kw=kw),self.assertRaises(ValueError):
                self.generate(**kw)
        self.assertEqual(self.calls,[])

    def test_clip_changes_during_model_load_abort(self):
        outer=self

        def factory(root,language,device):
            data=bytearray(outer.wav.read_bytes())
            data[-1]=1
            outer.wav.write_bytes(data)
            return outer.factory(root,language,device)

        with self.assertRaisesRegex(ValueError,"changed"):
            self.generate(recognizer_factory=factory)

    def test_model_changes_during_inference_abort(self):
        outer=self
        class Fake:
            def transcribe(self, pcm):
                (outer.model/"adapter.che.safetensors").write_bytes(b"unexpected change")
                return "unreviewed"
        with self.assertRaisesRegex(ValueError,"snapshot changed"):
            self.generate(recognizer_factory=lambda *args:Fake())

    def test_path_escape_audio_refused(self):
        self.row["audio"]="../outside.wav"
        self.write_source()
        with self.assertRaises((ValueError,OSError)):
            self.generate()
        self.assertEqual(self.calls,[])


if __name__ == "__main__":
    unittest.main()
