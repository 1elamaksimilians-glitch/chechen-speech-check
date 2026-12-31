"""Local-only ASR transcript adapter tests on fabricated transcripts and PCM."""
import copy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import wave

import asr_review as a


ROOT = Path(__file__).resolve().parent


class Tests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.source = self.root / "suggestions.json"
        self.review = self.root / "review.json"
        self.answers = self.root / "answers.json"
        self.out = self.root / "human.jsonl"
        self.wave(123)
        self.item = {"id": "sample1", "audio": "clip.wav", "source_group": "source-a",
                     "start_ms": 1500, "end_ms": 2000, "domain": "conversation",
                     "preferred_model": "speech-v9",
                     "suggestions": [
                         {"model": "speech-v9", "revision": "sample-v9", "text": "first suggestion", "confidence": None},
                         {"model": "book-v15", "revision": "sample-v15", "text": "second suggestion", "confidence": .2},
                     ],
                     "rights": {"private_review": True, "training_use": False,
                                "redistribute_audio": False, "publish_derived_model": False}}
        self.items = [self.item, dict(self.item, id="sample2", preferred_model=None)]
        self.write_source()

    def wave(self, sample):
        with wave.open(str(self.root / "clip.wav"), "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(8000)
            w.writeframes(sample.to_bytes(2, "little", signed=True) * 4000)

    def write_source(self):
        self.source.write_text(json.dumps({"schema_version": 1, "kind": a.SOURCE_KIND,
                                           "items": self.items}), encoding="utf-8")

    def cli(self, *args):
        return subprocess.run([sys.executable, "-B", str(ROOT / "asr_review.py"), *map(str, args)],
                              capture_output=True, encoding="utf-8", check=False)

    def prepared(self):
        data = a.prepare(self.source)
        self.review.write_text(json.dumps(data), encoding="utf-8")
        return data

    def template(self):
        self.prepared()
        data = a.answer_template(self.review, "local-reviewer")
        self.save_answers(data)
        return data

    def save_answers(self, data):
        self.answers.write_text(json.dumps(data), encoding="utf-8")

    def test_cli_pipeline_requires_explicit_human_text(self):
        for command in (("prepare", "--dataset", self.source, "--out", self.review),
                        ("template", "--review", self.review, "--reviewer", "local-reviewer", "--out", self.answers)):
            r = self.cli(*command)
            self.assertEqual(r.returncode, 0, r.stderr)
        answers = json.loads(self.answers.read_text())
        self.assertTrue(all(row["status"] == "pending" and row["human_text"] is None for row in answers["items"]))
        self.assertEqual(a.ingest(self.review, self.answers), [])
        answers["items"][0].update(status="confirmed", selected_model="book-v15", human_text="second suggestion")
        answers["items"][1].update(status="corrected", selected_model="speech-v9", human_text="native correction")
        self.save_answers(answers)
        result = self.cli("ingest", "--review", self.review, "--answers", self.answers, "--out", self.out)
        self.assertEqual(result.returncode, 0, result.stderr)
        rows = [json.loads(line) for line in self.out.read_text(encoding="utf-8").splitlines()]
        self.assertEqual([x["human_text"] for x in rows], ["second suggestion", "native correction"])
        self.assertEqual(rows[0]["selected_revision"], "sample-v15")
        self.assertEqual((rows[0]["start_ms"], rows[0]["end_ms"], rows[0]["source_group"]), (1500, 2000, "source-a"))
        self.assertTrue(all(row["training_eligible"] is False for row in rows))
        self.assertNotEqual(rows[0]["study"], "")
        self.assertEqual(len(rows[0]["audio_sha256"]), 64)

    def test_no_training_even_if_declared_rights(self):
        self.item["rights"]["training_use"] = True
        self.item["rights"]["publish_derived_model"] = True
        self.write_source()
        ans = self.template()
        ans["items"][0].update(status="corrected", selected_model=None, human_text="reviewed text")
        self.save_answers(ans)
        row = a.ingest(self.review, self.answers)[0]
        self.assertTrue(row["rights_declared"]["training_use"])
        self.assertFalse(row["training_eligible"])

    def test_skip_unclear_disfluency_and_pending_not_transcripts(self):
        ans = self.template()
        for status in ("skip", "unclear", "disfluent"):
            ans["items"][0].update(status=status, selected_model=None, human_text=None)
            self.save_answers(ans)
            rows = a.ingest(self.review, self.answers)
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0]["status"], status)
            self.assertIsNone(rows[0]["human_text"])
            self.assertFalse(rows[0]["training_eligible"])
        ans["items"][0]["human_text"] = "machine guess"
        self.save_answers(ans)
        with self.assertRaisesRegex(ValueError, "must not become"):
            a.ingest(self.review, self.answers)

    def test_wrong_confirmation_or_answer_study_rejected(self):
        ans = self.template()
        ans["items"][0].update(status="confirmed", selected_model="book-v15", human_text="first suggestion")
        self.save_answers(ans)
        with self.assertRaisesRegex(ValueError, "Confirmed text"):
            a.ingest(self.review, self.answers)
        ans["study"] = "0"*64
        self.save_answers(ans)
        with self.assertRaisesRegex(ValueError, "different transcript study"):
            a.ingest(self.review, self.answers)

    def test_reused_id_changed_wav_or_suggestion_rejected(self):
        self.template()
        self.wave(234)
        with self.assertRaisesRegex(ValueError, "no longer matches"):
            a.ingest(self.review, self.answers)
        self.wave(123)
        review = json.loads(self.review.read_text())
        review["items"][0]["suggestions"][1]["text"] = "changed"
        self.review.write_text(json.dumps(review))
        with self.assertRaisesRegex(ValueError, "no longer matches"):
            a.ingest(self.review, self.answers)

    def test_missing_rights_wrong_duration_and_path_rejected(self):
        original = copy.deepcopy(self.item)
        for changes in ({"rights": dict(self.item["rights"], private_review=False)},
                        {"end_ms": 1800}, {"audio": "../clip.wav"}, {"preferred_model": "unknown"},
                        {"suggestions": [dict(self.item["suggestions"][0], confidence=2.0)]},
                        {"suggestions": [dict(self.item["suggestions"][0], unexpected="private")]},
                        {"source_group": ""}):
            self.items[0] = dict(original, **changes)
            self.write_source()
            with self.assertRaises((ValueError, OSError)):
                a.prepare(self.source)

    def test_immutable_output_and_duplicate_decisions(self):
        ans = self.template()
        original = self.review.read_bytes()
        result = self.cli("prepare", "--dataset", self.source, "--out", self.review)
        self.assertEqual(result.returncode, 2)
        self.assertEqual(self.review.read_bytes(), original)
        ans["items"].append(copy.deepcopy(ans["items"][0]))
        self.save_answers(ans)
        with self.assertRaisesRegex(ValueError, "duplicate transcript item"):
            a.ingest(self.review, self.answers)


if __name__ == "__main__":
    unittest.main()
