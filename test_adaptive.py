"""Synthetic tests: candidate priority must never become model approval."""
import json
from pathlib import Path
import tempfile
import unittest
import wave

import adaptive as a
from server import compute_study_digest


STUDY = "e" * 64
BASE = "a" * 64
B1, B2 = "b" * 64, "c" * 64


def item(uid="one", text="toy word, yes", start=4, end=8):
    return dict(id=uid, text=text, target_start=start, target_end=end)


def vote(uid="one", reviewer="local-1", revision=1, first="incorrect", second="correct", **kw):
    return dict(id=uid, reviewer=reviewer, revision=revision, a=first, b=second,
                timestamp="synthetic-time", study=STUDY, **kw)


def collector(uid="one", reviewer="feedback-c1", revision=1, first="incorrect", second="correct", event="event-1"):
    return vote(uid, reviewer, revision, first, second, source="automatic_opt_in_feedback",
                event_id=event, consent=dict(version=1, private_analysis=True, public_aggregates=False))


class PriorityTests(unittest.TestCase):
    def group(self, rows, votes, hashes=None):
        return a.build_priority_report(rows, votes, STUDY, hashes)

    def cand(self, report, uid):
        return next(c for g in report["contexts"] for c in g["candidates"] if uid in c["item_ids"])

    def test_priority_changes_and_reverses_as_labels_change(self):
        rows = [item("one"), item("two")]
        hashes = {"one": {"a": BASE, "b": B1}, "two": {"a": BASE, "b": B2}}
        initial = self.group(rows, [], hashes)
        self.assertEqual(self.cand(initial, "one")["status"], "pending_evidence")
        v = [vote("two")]
        result = self.group(rows, v, hashes)
        self.assertEqual(self.cand(result, "two")["rank_for_retest"], 1)
        self.assertEqual(self.cand(result, "two")["status"], "candidate_to_retest")
        v += [vote("two", revision=2, first="correct", second="incorrect"), vote("one")]
        result = self.group(rows, v, hashes)
        self.assertEqual(self.cand(result, "one")["rank_for_retest"], 1)
        self.assertEqual(self.cand(result, "two")["status"], "regression_evidence")
        self.assertFalse(result["gate"]["automatic_promotion"])
        self.assertFalse(self.cand(result, "one")["verified_correction"])

    def test_revision_and_retry_idempotency_even_out_of_order(self):
        rows = [item()]
        updated = vote(revision=2, first="correct", second="incorrect")
        previous = vote()
        result = self.group(rows, [updated, previous, previous, updated])
        c = self.cand(result, "one")
        self.assertEqual(c["evidence"]["complete_pairs"], 1)
        self.assertEqual(c["evidence"]["b_regressed"], 1)
        self.assertEqual(result["journal"]["latest_rows"], 1)
        self.assertEqual(result["journal"]["repeated_rows"], 2)
        self.assertEqual(result["journal"]["lower_or_superseded_revisions"], 1)
        self.assertEqual(c["preview_policy"], "abstain")  # no supplied WAV identities

    def test_conflicting_same_revision_and_event_rejected(self):
        with self.assertRaisesRegex(a.FeedbackError, "Conflicting reuse"):
            self.group([item()], [vote(), vote(first="correct", second="incorrect")])
        with self.assertRaisesRegex(a.FeedbackError, "Conflicting reuse"):
            self.group([item()], [collector(), collector(revision=2)])
        r = self.group([item()], [collector(), collector()])
        self.assertEqual(r["journal"]["latest_collector_rows"], 1)

    def test_invalid_study_item_and_revision_refused(self):
        cases = [
            {**vote(), "study": "0"*64},
            {**vote(), "id": "unknown"},
            {**vote(), "revision": 0},
            {**vote(), "revision": True},
            {**vote(), "a": "maybe"},
        ]
        for row in cases:
            with self.subTest(row=row), self.assertRaises(ValueError):
                self.group([item()], [row])

    def test_consent_required_and_private_only_report(self):
        for row in [
            {**collector(), "consent": {"version":1,"private_analysis":False,"public_aggregates":True}},
            {**collector(), "consent": {"version":1,"private_analysis":1,"public_aggregates":True}},
            {**collector(), "consent": None},
            {**collector(), "source": "unknown-source"},
            {**collector(), "reviewer": "local-1"},
            vote(reviewer="feedback-c1")
        ]:
            with self.assertRaises(ValueError):
                self.group([item()], [row])
        r = self.group([item()], [{**collector(), "note":"PRIVATE TEST NOTE"}])
        self.assertEqual(r["journal"]["latest_collector_rows"], 1)
        encoded = json.dumps(r)
        self.assertNotIn("PRIVATE TEST NOTE", encoded)
        self.assertNotIn("feedback-c1", encoded)
        self.assertNotIn("event-1", encoded)

    def test_skip_missing_and_unchanged_do_not_turn_into_errors(self):
        rows = [item("one"), item("two")]
        v = [vote("one", first="skip", second="incorrect"),
             vote("one", reviewer="local-2", first="correct", second="correct"),
             vote("two", reviewer="local-3", first="incorrect", second="incorrect")]
        r = self.group(rows, v)
        c = self.cand(r,"one")["evidence"]
        self.assertEqual(c["complete_pairs"], 1)
        self.assertEqual(c["excluded_with_skip"], 1)
        self.assertEqual(c["both_correct"], 1)
        self.assertEqual(c["b_regressed"], 0)
        self.assertEqual(c["missing_among_observed_reviewers"], 1)
        self.assertEqual(self.cand(r,"two")["evidence"]["both_incorrect"], 1)

    def test_same_spelling_different_context_or_baseline_is_not_combined(self):
        rows = [item("one"), item("two", "toy word, no"), item("three")]
        hashes = {"one":{"a":BASE,"b":B1}, "two":{"a":BASE,"b":B1},
                  "three":{"a":"f"*64,"b":B1}}
        r = self.group(rows, [vote("one")], hashes)
        self.assertEqual(len(r["contexts"]), 3)
        self.assertEqual(self.cand(r,"two")["evidence"]["complete_pairs"], 0)
        self.assertEqual(self.cand(r,"three")["evidence"]["complete_pairs"], 0)

    def test_repeated_exact_audio_dedup_and_disagreement_quarantine(self):
        rows = [item("one"), item("two")]
        hashes = {"one":{"a":BASE,"b":B1}, "two":{"a":BASE,"b":B1}}
        r = self.group(rows, [vote("one"),vote("two")], hashes)
        self.assertEqual(self.cand(r,"one")["evidence"]["complete_pairs"], 1)
        self.assertEqual(self.cand(r,"one")["item_ids"], ["one","two"])
        r = self.group(rows, [vote("one"),vote("two",first="correct",second="incorrect")], hashes)
        c = self.cand(r,"one")
        self.assertEqual(c["evidence"]["complete_pairs"], 0)
        self.assertEqual(c["evidence"]["conflicting_repeated_context_reviewers"], 1)
        self.assertEqual(c["status"], "quarantine_disagreement")
        self.assertEqual(c["preview_policy"], "abstain")

    def test_many_aliases_and_conflicting_control_cannot_approve(self):
        rows = [item()]
        hashes = {"one":{"a":BASE,"b":B1}}
        v = [vote(reviewer=f"fake-id-{i}") for i in range(50)]
        r = self.group(rows,v,hashes)
        self.assertEqual(self.cand(r,"one")["status"], "candidate_to_retest")
        self.assertEqual(self.cand(r,"one")["approval_status"], "unverified")
        self.assertFalse(r["gate"]["automatic_promotion"])
        # One opposing complete label is visible even if net positive.
        r = self.group(rows, v + [vote(reviewer="local-control",first="correct",second="incorrect")], hashes)
        c = self.cand(r,"one")
        self.assertEqual(c["status"], "quarantine_disagreement")
        self.assertEqual(c["preview_policy"], "abstain")
        self.assertFalse(c["verified_correction"])

    def test_identical_audio_opposed_label_quarantined(self):
        r = self.group([item()], [vote()], {"one":{"a":BASE,"b":BASE}})
        self.assertEqual(self.cand(r,"one")["status"], "quarantine_disagreement")
        self.assertEqual(self.cand(r,"one")["preview_policy"], "abstain")


class LocalPreviewTests(unittest.TestCase):
    def setUp(self):
        root = tempfile.TemporaryDirectory()
        self.addCleanup(root.cleanup)
        self.dir = Path(root.name)
        for key,value in (("a",10),("b",20)):
            with wave.open(str(self.dir/(key+".wav")), "wb") as w:
                w.setparams((1,2,16000,0,"NONE",""))
                w.writeframes((value.to_bytes(2,"little",signed=True)+b"\x00\x00")*160)
        self.manifest=self.dir/"manifest.json"
        self.ratings=self.dir/"ratings.jsonl"
        self.manifest.write_text(json.dumps({"schema_version":1,"items":[dict(item(),audio_a="a.wav",audio_b="b.wav")]}),encoding="utf-8")
        self.study=compute_study_digest(self.manifest)

    def write(self,*rows):
        self.ratings.write_text("".join(json.dumps({**r,"study":self.study})+"\n" for r in rows),encoding="utf-8")

    def test_explicit_preview_exact_context_and_revised_preference(self):
        self.write(vote())
        with self.assertRaisesRegex(a.FeedbackError,"explicit"):
            a.select_preview(self.manifest,self.ratings,"one")
        r=a.select_preview(self.manifest,self.ratings,"one",experimental=True)
        self.assertEqual(Path(r["wav_path"]),self.dir.resolve()/"b.wav")
        self.assertFalse(r["verified_correction"])
        self.assertFalse(r["automatic_playback"])
        with self.assertRaisesRegex(a.FeedbackError,"Unknown exact"):
            a.select_preview(self.manifest,self.ratings,"word",experimental=True)
        self.write(vote(),vote(revision=2,first="correct",second="incorrect"))
        r=a.select_preview(self.manifest,self.ratings,"one",experimental=True)
        self.assertEqual(Path(r["wav_path"]),self.dir.resolve()/"a.wav")
        self.write(vote(),vote(reviewer="local-2",first="correct",second="incorrect"))
        r=a.select_preview(self.manifest,self.ratings,"one",experimental=True)
        self.assertEqual(r["status"],"abstain")
        self.assertIsNone(r["wav_path"])

    def test_modified_wave_rejects_bound_votes(self):
        self.write(vote())
        path=self.dir/"b.wav"
        data=bytearray(path.read_bytes());data[-1]^=1;path.write_bytes(data)
        with self.assertRaisesRegex(a.FeedbackError,"does not match"):
            a.select_preview(self.manifest,self.ratings,"one",experimental=True)

    def test_no_ratings_missing_explicit_and_neither_correct(self):
        r=a.select_preview(self.manifest,self.ratings,"one",experimental=True,allow_missing=True)
        self.assertIsNone(r["wav_path"])
        self.write(vote(first="incorrect",second="incorrect"))
        r=a.select_preview(self.manifest,self.ratings,"one",experimental=True)
        self.assertIsNone(r["wav_path"])


if __name__ == "__main__":
    unittest.main()
