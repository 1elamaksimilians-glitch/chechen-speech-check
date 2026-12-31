"""Deterministic tests for the standalone speech-check analytics CLI (stdlib only)."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import wave

import analyze


ROOT = Path(__file__).resolve().parent


def item(name, sentence, target):
    start = sentence.index(target)
    return dict(id=name, text=sentence, target_start=start, target_end=start + len(target),
                audio_a="baseline.wav", audio_b="candidate.wav")


def vote(name, a="correct", b="correct", reviewer="r1", timestamp="2026-01-01T12:00:00Z", **extra):
    return dict(reviewer=reviewer, id=name, a=a, b=b, timestamp=timestamp, **extra)


class ReportTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.dir = Path(self.temp.name)
        self.manifest = self.dir / "manifest.json"
        self.log = self.dir / "ratings.jsonl"
        self.make_wave("baseline.wav", 123)
        self.make_wave("candidate.wav", 456)
        self.rows = [
            item("i1", "\U0001f7e2 first target, next.", "target"),
            item("i2", "Second target now.", "target"),
            item("i3", "\u0410 target?", "target"),
            item("i4", "Other token here.", "token"),
        ]
        self.manifest.write_text(json.dumps({"schema_version": 1, "items": self.rows},
                                            ensure_ascii=False), encoding="utf-8")
        self.votes = [
            vote("i1", "incorrect", "correct"),
            vote("i1", "correct", "incorrect", timestamp="2020-01-01"),
            vote("i2", "incorrect", "correct"),
            vote("i3", "skip", "correct"),
            vote("i1", "incorrect", "incorrect", reviewer="r2"),
            vote("i2", "correct", "correct", reviewer="r2"),
        ]
        self.write_votes(self.votes)

    def write_votes(self, votes):
        self.log.write_text("".join(json.dumps(row) + "\n" for row in votes), encoding="utf-8")

    def make_wave(self, name, sample):
        with wave.open(str(self.dir / name), "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(8000)
            w.writeframes(sample.to_bytes(2, "little", signed=True) * 80)

    def read_report(self):
        return analyze.analyze_study(self.manifest, self.log)

    def cli(self, *args):
        return subprocess.run([sys.executable, "-B", str(ROOT / "analyze.py"),
                               "--dataset", str(self.manifest), "--ratings", str(self.log), *map(str, args)],
                              capture_output=True, encoding="utf-8", check=False)

    def test_paired_counts_latest_append_wins(self):
        report = self.read_report()
        coverage = report["coverage"]
        self.assertEqual(tuple(coverage[k] for k in ("manifest_items", "rated_items", "unrated_items", "reviewers", "rows_read", "latest_reviewer_item_rows", "superseded_rows")), (4, 3, 1, 2, 6, 5, 1))
        self.assertEqual((coverage["items_with_any_binary_rating"], coverage["items_with_complete_pair"], coverage["potential_not_recorded_slots"]), (3, 2, 3))
        p = report["overall"]["paired"]
        self.assertEqual(tuple(p[k] for k in ("evaluable", "b_improved", "b_regressed", "both_correct", "both_incorrect", "excluded_with_skip")),(4,1,1,1,1,1))
        self.assertEqual((p["a_correct_fraction"], p["b_correct_fraction"], p["net_delta"], p["discordant"]), (.5,.5,0,2))
        a, b = [report["overall"]["models"][s] for s in ("a", "b")]
        self.assertEqual((a["evaluable"], a["correct_fraction"], a["skip"]), (4, .5, 1))
        self.assertEqual((b["evaluable"], b["correct_fraction"]), (5, .6))

    def test_reviewer_disagreement_excludes_skip(self):
        r = self.read_report()["reviewer_disagreement"]
        self.assertEqual(r["a"]["items_with_multiple_evaluable_reviewers"], 2)
        self.assertEqual(r["a"]["disputed_item_ids"], ["i1", "i2"])
        self.assertEqual(r["b"]["disputed_item_count"], 0)

    def test_target_context_direction_punctuation_unicode(self):
        context = self.read_report()["by_target"][0]["context"]
        previous = {b["cue"]: b for b in context["previous_word"]["bins"]}
        self.assertEqual(set(previous), {"first", "second", "\u0430"})
        self.assertEqual(previous["first"]["distinct_items"], 1)
        self.assertEqual(previous["first"]["models"]["a"]["evaluable"], 2)
        self.assertEqual({b["cue"] for b in context["punctuation_after"]["bins"]}, {"", ",", "?"})
        self.assertEqual({b["cue"] for b in context["following_word"]["bins"]}, {"next", "now", ""})
        signal = context["punctuation_after"]["same_reviewer_contrast"]["a"]
        self.assertEqual((signal["reviewers_with_contrast"], signal["comparison_eligible_reviewers"]), (2, 2))
        self.assertNotEqual(signal["example"]["correct_item"], signal["example"]["incorrect_item"])

    def test_differing_raters_alone_are_not_context_evidence(self):
        self.write_votes([vote("i1", a="correct"), vote("i2", a="incorrect", reviewer="r2")])
        r = self.read_report()["by_target"][0]["context"]["previous_word"]["same_reviewer_contrast"]["a"]
        self.assertEqual(r, {"comparison_eligible_reviewers": 0, "reviewers_with_contrast": 0, "example": None})

    def test_missing_and_skip_not_errors(self):
        self.write_votes([vote("i1", a="skip", b="skip")])
        r = self.read_report()
        a = r["overall"]["models"]["a"]
        self.assertEqual((a["incorrect"], a["evaluable"], a["correct_fraction"]), (0, 0, None))
        self.assertEqual(r["overall"]["paired"]["evaluable"], 0)
        self.assertEqual(r["coverage"]["unrated_items"], 3)
        self.assertEqual(r["by_item"][-1]["reviewed_pairs_including_skips"], 0)
        self.write_votes([])
        self.assertEqual(self.read_report()["coverage"]["reviewers"], 0)

    def test_no_notes_reviewer_ids_or_audio_paths_exposed(self):
        self.write_votes([vote("i1", reviewer="PRIVATE_TEST_IDENTIFIER",
                               note="PRIVATE_TEST_NOTE", left_source="a")])
        data = json.dumps(self.read_report())
        for secret in ("PRIVATE_TEST_IDENTIFIER", "PRIVATE_TEST_NOTE", "baseline.wav", "candidate.wav"):
            self.assertNotIn(secret, data)

    def test_invalid_vote_errors_include_line_and_do_not_create_output(self):
        for row in (vote("no"), vote("i1", b=[]), {"id": "i1"},
                    vote("i1", reviewer=" "), vote("i1", timestamp="")):
            with self.subTest(row=row):
                self.write_votes([vote("i1"), row])
                report_path = self.dir / "report.json"
                p = self.cli("--out", report_path)
                self.assertEqual(p.returncode, 2)
                self.assertIn("ratings line 2:", p.stderr)
                self.assertFalse(report_path.exists())

    def test_duplicate_keys_and_invalid_lines_are_rejected(self):
        for raw in ('{"id":"i1","id":"i1"}', "{", "null", '{"a":NaN}'):
            with self.subTest(raw=raw):
                self.log.write_text(raw + "\n", encoding="utf-8")
                with self.assertRaisesRegex(ValueError, "ratings line 1:"):
                    self.read_report()

    def test_study_binding_and_mixed_rejection(self):
        from server import compute_study_digest
        key = compute_study_digest(self.manifest)
        self.write_votes([vote("i1", study=key), vote("i2", study=key)])
        report = self.read_report()
        self.assertEqual(report["study_fingerprint_reported_by_ratings"], key)
        self.assertEqual(report["dataset_binding"]["status"], "verified")
        self.assertEqual(self.cli().returncode, 0)
        for other in ({"study": "b" * 64}, {}, {"study": "not-a-fingerprint"}):
            self.write_votes([vote("i1", study=key), vote("i2", **other)])
            with self.assertRaisesRegex(ValueError, "ratings line 2:"):
                self.read_report()

    def test_changed_text_same_ids_cannot_produce_report(self):
        from server import compute_study_digest
        self.write_votes([vote("i1", study=compute_study_digest(self.manifest))])
        self.rows[0] = item("i1", "New target here!", "target")
        self.manifest.write_text(json.dumps({"schema_version": 1, "items": self.rows}), encoding="utf-8")
        path = self.dir / "report.json"
        p = self.cli("--out", path)
        self.assertEqual(p.returncode, 2)
        self.assertIn("study fingerprint mismatch", p.stderr)
        self.assertFalse(path.exists())

    def test_changed_wav_same_filename_cannot_produce_report(self):
        from server import compute_study_digest
        self.write_votes([vote("i1", study=compute_study_digest(self.manifest))])
        self.make_wave("candidate.wav", 789)
        p = self.cli()
        self.assertEqual(p.returncode, 2)
        self.assertIn("study fingerprint mismatch", p.stderr)

    def test_legacy_same_ids_explicitly_unverified(self):
        self.assertEqual(self.read_report()["dataset_binding"]["status"], "unverified")
        result = json.loads(self.cli().stdout)
        self.assertEqual(result["dataset_binding"]["status"], "unverified")
        self.assertIsNone(result["study_fingerprint_reported_by_ratings"])

    def test_unequal_skips_do_not_reverse_paired_conclusion(self):
        rows = [vote("i1", "correct", "incorrect"),
                vote("i2", "incorrect", "incorrect"),
                vote("i3", "skip", "correct"),
                vote("i4", "skip", "correct"),
                vote("i1", "skip", "correct", reviewer="r2")]
        self.write_votes(rows)
        r = self.read_report()["overall"]
        self.assertEqual((r["models"]["a"]["correct_fraction"], r["models"]["b"]["correct_fraction"]), (.5, .6))
        p = r["paired"]
        self.assertEqual((p["a_correct_fraction"], p["b_correct_fraction"], p["net_delta"]), (.5, 0, -.5))
        self.assertEqual((p["a_only_skip"], p["b_only_skip"], p["both_skip"]), (3, 0, 0))

    def test_partial_spans_and_combining_boundaries_are_not_context_evidence(self):
        self.rows = [item("i1", "First target.", "ar"), item("i2", "X cafe\u0301", "cafe"),
                     item("i3", "X cafe\u0301", "\u0301"), item("i4", "Y target. Z next.", "target")]
        self.manifest.write_text(json.dumps({"schema_version": 1, "items": self.rows}), encoding="utf-8")
        self.write_votes([vote(i, "incorrect", "correct") for i in ("i1","i2","i3","i4")])
        r = self.read_report()
        self.assertEqual(len(r["span_warnings"]), 3)
        self.assertEqual(r["overall"]["paired"]["b_improved"], 4)
        flagged = {i["id"] for i in r["span_warnings"]}
        self.assertEqual(flagged, {"i1","i2","i3"})
        for target in r["by_target"]:
            if target["context_excluded_items"]:
                self.assertEqual(target["context_excluded_reviewed_pairs"], 1)
                self.assertTrue(all(not axis["bins"] for axis in target["context"].values()))
        clean = next(x for x in r["by_target"] if x["target_key"] == "target")
        self.assertEqual(clean["context"]["following_word"]["bins"][0]["cue"], "")

    def test_queue_and_item_disagreements_are_descriptive(self):
        r = self.read_report()
        entry = r["review_queue"][0]
        self.assertEqual(entry["target_key"], "target")
        self.assertEqual(entry["paired_regressions"], 1)
        self.assertEqual(entry["distinct_error_items_b"], 1)
        self.assertEqual(entry["item_ids"][0], "i1")
        self.assertIn("Human follow-up only", entry["reason"])
        self.assertTrue(r["by_item"][0]["reviewer_disagreement"]["a"]["disputed"])
        self.assertIn("i1", r["contribution_eligible_item_ids"])
        self.assertNotIn("i3", r["contribution_eligible_item_ids"])

    def test_blank_lines_are_ignored_and_local_scope_is_private(self):
        from server import compute_study_digest
        key = compute_study_digest(self.manifest)
        self.log.write_text("\n " + json.dumps(vote("i1", study=key)) + "\n\n", encoding="utf-8")
        self.assertEqual(self.read_report()["coverage"]["rows_read"], 1)
        items = {x["id"]: x for x in self.rows}
        report = analyze.build_review_report(items, [vote("i1", study=key)], key)
        self.assertEqual(report["contribution_eligible_item_ids"], ["i1"])
        self.assertTrue(report["dataset_binding"]["status"] == "verified")
        self.assertEqual(analyze.build_review_report(items, [], key)["coverage"]["unrated_items"], 4)
        with self.assertRaisesRegex(ValueError, "exactly one reviewer scope"):
            analyze.build_review_report(items, [vote("i1", study=key), vote("i2", study=key, reviewer="r2")], key)
        with self.assertRaisesRegex(ValueError, "active study"):
            analyze.build_review_report(items, [vote("i1", study="0"*64)], key)

    def test_invalid_manifest_offsets_and_duplicates(self):
        self.rows[0]["target_start"] = True
        self.manifest.write_text(json.dumps({"schema_version": 1, "items": self.rows}), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "offsets"):
            self.read_report()
        self.rows[0] = self.rows[1]
        self.manifest.write_text(json.dumps({"schema_version": 1, "items": self.rows}), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "duplicate id"):
            self.read_report()

    def test_cli_stdout_file_equivalent_and_safe_output(self):
        p = self.cli()
        self.assertEqual(p.returncode, 0, p.stderr)
        path = self.dir / "report.json"
        q = self.cli("--out", path)
        self.assertEqual(q.returncode, 0, q.stderr)
        self.assertEqual(json.loads(path.read_text(encoding="utf-8")), json.loads(p.stdout))
        old = self.manifest.read_bytes()
        bad = self.cli("--out", self.manifest)
        self.assertEqual(bad.returncode, 2)
        self.assertEqual(old, self.manifest.read_bytes())


if __name__ == "__main__":
    unittest.main()
