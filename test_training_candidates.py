"""Synthetic local tests: a curation queue never admits training data."""
from __future__ import annotations

import copy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import wave

import asr_review as asr
import training_candidates as tc

ROOT = Path(__file__).resolve().parent
SENTINEL = "PRIVATE synthetic exact heard text"


class CurationTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.source = self.root / "source.json"
        self.review = self.root / "review.json"
        self.rights = self.root / "rights.json"
        self.split = self.root / "split.json"
        self.first = self.root / "first.jsonl"
        self.second = self.root / "second.jsonl"
        self.group_data = [("book1", "train-book", "book", 0), ("video1", "train-video", "conversation", 0),
                           ("hold1", "hold-book", "book", 0)]
        self.source_items = []
        for n, (uid, group, domain, start) in enumerate(self.group_data):
            wav = f"clip{n}.wav"
            with wave.open(str(self.root / wav), "wb") as w:
                w.setnchannels(1)
                w.setsampwidth(2)
                w.setframerate(8000)
                w.writeframes((n + 10).to_bytes(2, "little", signed=True) * 4000)
            self.source_items.append({
                "id": uid, "audio": wav, "source_group": group, "start_ms": start, "end_ms": start + 500,
                "domain": domain, "preferred_model": "synthetic",
                "suggestions": [{"model": "synthetic", "revision": "r1", "text": "generated proposal", "confidence": None}],
                "rights": {"private_review": True, "training_use": True, "redistribute_audio": False,
                           "publish_derived_model": False},
            })
        self.prepare()

    @staticmethod
    def write_json(path, value):
        path.write_text(json.dumps(value, ensure_ascii=False), encoding="utf-8")

    def prepare(self):
        self.write_json(self.source, {"kind": asr.SOURCE_KIND, "schema_version": 1, "items": self.source_items})
        self.prepared = asr.prepare(self.source)
        self.write_json(self.review, self.prepared)
        self.study = self.prepared["study"]
        self.rights_data = {"kind": tc.RIGHTS_KIND, "schema_version": 1, "study": self.study, "items": []}
        for item in self.prepared["items"]:
            book = item["domain"] == "book"
            self.rights_data["items"].append({
                **{k: item[k] for k in ("id", "audio_sha256", "source_group", "start_ms", "end_ms")},
                "operator": "synthetic-operator", "checked_at": "2027-01-01T00:00:00+00:00",
                "evidence_ref": "synthetic-rights-evidence", "source_rights_verified": True,
                "speaker_consent_verified": True, "asr_training_permitted": True,
                "tts_voice_training_permitted": False, "speaker_group": None, "withdrawn": False,
                "source_kind": "ebook_audiobook" if book else "video_reference",
                "source_pair_ref": item["source_group"] if book else None,
                "ebook_audiobook_match_attested": book,
            })
        self.split_data = {"kind": tc.SPLIT_KIND, "schema_version": 1, "study": self.study,
                           "groups": [{"source_group": r[1], "split": "holdout" if r[0] == "hold1" else "candidate_pool"}
                                      for r in self.group_data],
                           "protected_source_groups": [], "protected_audio_sha256": []}
        self.save_policy()
        self.first_rows = self.ingest("reviewer-one", self.first)
        self.second_rows = self.ingest("reviewer-two", self.second)

    def save_policy(self):
        self.write_json(self.rights, self.rights_data)
        self.write_json(self.split, self.split_data)

    def ingest(self, reviewer, path, changes=None):
        answer = asr.answer_template(self.review, reviewer)
        for row in answer["items"]:
            row.update(status="corrected", selected_model=None, human_text=SENTINEL)
            if changes and row["id"] in changes:
                row.update(changes[row["id"]])
        file = self.root / (path.stem + "-answers.json")
        self.write_json(file, answer)
        rows = asr.ingest(self.review, file)
        self.write_journal(path, rows)
        return rows

    @staticmethod
    def write_journal(path, rows):
        path.write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows), encoding="utf-8")

    def build(self, *, purpose="asr", book=True, journals=None):
        return tc.build_queue(self.review, [self.first, self.second] if journals is None else journals,
                              self.rights, self.split, purpose, book_only=book)

    @staticmethod
    def by_id(value):
        return {r["id"]: r for r in value["queue"]}

    def test_book_only_and_generic_advisory_gates(self):
        report = self.build()
        rows = self.by_id(report)
        self.assertTrue(rows["book1"]["candidate_for_manual_admission"])
        self.assertFalse(rows["book1"]["training_eligible"])
        self.assertIn("book_only_requires_attested_matching_ebook_audiobook", rows["video1"]["reason_codes"])
        self.assertIn("source_group_not_in_candidate_pool", rows["hold1"]["reason_codes"])
        self.assertEqual(report["summary"]["candidate_items_requiring_manual_admission"], 1)
        self.assertEqual(report["summary"]["candidate_duration_ms_not_training_data"], 500)
        self.assertFalse(report["training_eligible"])
        self.assertFalse(report["training_started"])
        self.assertFalse(report["model_weights_changed"])
        self.assertEqual(report["summary"]["admitted_training_items"], 0)
        self.assertNotIn(SENTINEL, json.dumps(report))
        self.assertTrue(self.by_id(self.build(book=False))["video1"]["candidate_for_manual_admission"])

    def test_asr_vs_tts_explicit_voice_consent(self):
        report = self.by_id(self.build(purpose="tts"))
        self.assertIn("tts_voice_training_permission_or_speaker_group_missing", report["book1"]["reason_codes"])
        self.rights_data["items"][0].update(tts_voice_training_permitted=True, speaker_group="synthetic-speaker")
        self.save_policy()
        report = self.build(purpose="tts")
        self.assertTrue(self.by_id(report)["book1"]["candidate_for_manual_admission"])
        self.assertEqual(report["summary"]["candidate_tts_speaker_group_counts_private"], {"synthetic-speaker": 1})

    def test_single_reviewer_and_exact_duplicate_do_not_make_two(self):
        report = self.build(journals=[self.first, self.first])
        row = self.by_id(report)["book1"]
        self.assertEqual(row["full_transcript_reviewer_id_count"], 1)
        self.assertIn("needs_two_distinct_reviewer_ids_with_full_text", row["reason_codes"])
        self.assertEqual(report["coverage"]["exact_duplicate_rows_ignored"], 3)
        self.assertEqual(report["summary"]["candidate_items_requiring_manual_admission"], 0)

    def test_conflicting_reviewer_rows_and_different_native_text(self):
        changed = copy.deepcopy(self.first_rows)
        changed[0]["human_text"] = "different explicit text"
        self.write_journal(self.second, changed + self.second_rows)
        report = self.by_id(self.build())["book1"]
        self.assertIn("conflicting_rows_same_reviewer", report["reason_codes"])
        self.assertFalse(report["candidate_for_manual_admission"])
        different = self.ingest("reviewer-two", self.second, {"book1": {"human_text": "different native decision"}})
        self.assertEqual(len(different), 3)
        report = self.by_id(self.build())["book1"]
        self.assertIn("reviewer_transcript_disagreement", report["reason_codes"])

    def test_skip_unclear_disfluent_not_training(self):
        for status in ("skip", "unclear", "disfluent"):
            with self.subTest(status=status):
                self.ingest("reviewer-two", self.second, {"book1": {"status": status, "human_text": None}})
                row = self.by_id(self.build())["book1"]
                self.assertIn("nontranscript_skip_unclear_or_disfluent", row["reason_codes"])
                self.assertFalse(row["candidate_for_manual_admission"])

    def test_revoked_unverified_and_declared_no_training(self):
        self.rights_data["items"][0].update(withdrawn=True, source_rights_verified=False)
        self.save_policy()
        row = self.by_id(self.build())["book1"]
        self.assertIn("consent_withdrawn", row["reason_codes"])
        self.assertIn("source_rights_or_speaker_consent_not_attested", row["reason_codes"])
        self.source_items[0]["rights"]["training_use"] = False
        self.prepare()
        self.assertIn("review_declared_no_training_use", self.by_id(self.build())["book1"]["reason_codes"])

    def test_book_pair_match_and_protected_whole_book(self):
        self.rights_data["items"][0]["ebook_audiobook_match_attested"] = False
        self.save_policy()
        self.assertIn("book_only_requires_attested_matching_ebook_audiobook",
                      self.by_id(self.build())["book1"]["reason_codes"])
        self.rights_data["items"][0]["ebook_audiobook_match_attested"] = True
        self.rights_data["items"][2]["source_pair_ref"] = self.rights_data["items"][0]["source_pair_ref"]
        self.save_policy()
        self.assertIn("matched_book_pair_has_protected_group",
                      self.by_id(self.build())["book1"]["reason_codes"])

    def test_holdout_audio_duplicates_overlap_and_missing_protection(self):
        self.split_data["protected_audio_sha256"] = [self.prepared["items"][0]["audio_sha256"]]
        self.save_policy()
        self.assertIn("protected_or_non_candidate_audio_hash", self.by_id(self.build())["book1"]["reason_codes"])
        self.split_data["protected_audio_sha256"] = []
        self.split_data["groups"][2]["split"] = "development"
        self.save_policy()
        self.assertIn("no_explicit_protected_holdout_policy", self.by_id(self.build())["book1"]["reason_codes"])
        # Exact same audio in a protected group: quarantine both copies.
        self.source_items[2]["audio"] = self.source_items[0]["audio"]
        self.prepare()
        rows = self.by_id(self.build())
        self.assertIn("duplicate_audio_requires_manual_dedup", rows["book1"]["reason_codes"])
        self.assertIn("protected_or_non_candidate_audio_hash", rows["book1"]["reason_codes"])
        items = {"a": {"audio_sha256": "1"*64, "source_group": "x", "start_ms": 0, "end_ms": 1000},
                 "b": {"audio_sha256": "2"*64, "source_group": "x", "start_ms": 500, "end_ms": 700},
                 "c": {"audio_sha256": "3"*64, "source_group": "x", "start_ms": 1000, "end_ms": 1200}}
        flags = tc.collisions(items, {"x": "candidate_pool"}, set(), set())
        self.assertIn("overlapping_source_segment", flags["a"])
        self.assertIn("overlapping_source_segment", flags["b"])
        self.assertNotIn("overlapping_source_segment", flags.get("c", ()))

    def test_binding_and_schema_reject_forged_or_word_rows(self):
        for field, altered in (("study", "1"*64), ("audio_sha256", "2"*64),
                               ("start_ms", False), ("training_eligible", True),
                               ("human_text", ""), ("status", "confirmed")):
            with self.subTest(field=field):
                rows = copy.deepcopy(self.second_rows)
                rows[0][field] = altered
                self.write_journal(self.second, rows)
                self.assertRaises(ValueError, self.build)
        self.write_journal(self.second, [{"id": "book1", "a": "correct", "b": "incorrect"}])
        self.assertRaises(ValueError, self.build)
        self.write_journal(self.second, self.second_rows)
        self.rights_data["items"][0]["audio_sha256"] = "4"*64
        self.save_policy()
        self.assertRaises(ValueError, self.build)

    def test_cli_writes_new_private_report_only(self):
        out = self.root / "private-queue.json"
        cmd = [sys.executable, "-B", str(ROOT / "training_candidates.py"), "--review", str(self.review),
               "--transcripts", str(self.first), "--transcripts", str(self.second), "--rights", str(self.rights),
               "--split", str(self.split), "--purpose", "asr", "--book-only", "--out", str(out)]
        p = subprocess.run(cmd, capture_output=True, encoding="utf-8", timeout=15)
        self.assertEqual(p.returncode, 0, p.stderr)
        summary = json.loads(p.stdout)
        self.assertEqual(summary["candidate_items_requiring_manual_admission"], 1)
        self.assertEqual(summary["admitted_training_items"], 0)
        original = out.read_bytes()
        self.assertNotIn(SENTINEL.encode("utf-8"), original)
        p = subprocess.run(cmd, capture_output=True, encoding="utf-8", timeout=15)
        self.assertNotEqual(p.returncode, 0)
        self.assertEqual(out.read_bytes(), original)


if __name__ == "__main__":
    unittest.main()

