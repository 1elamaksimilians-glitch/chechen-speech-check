"""Deterministic tests for voluntary contribution handling (local fixtures only)."""
import copy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import wave

import analyze
import contribution as c
from server import compute_study_digest


ROOT = Path(__file__).resolve().parent
CONSENT = {"version": 1, "private_analysis": True, "public_aggregates": False}
KEY = "91" * 16


def item(uid, text):
    return {"id": uid, "text": text, "target_start": 0, "target_end": len(text.split(" ")[0]),
            "audio_a": "a.wav", "audio_b": "b.wav"}


class ContributionTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.manifest = self.base / "manifest.json"
        self.path = self.base / "package.json"
        self.out = self.base / "curator.jsonl"
        self.items = [item("i1", "target after"), item("i2", "target before"), item("i3", "word next")]
        self.save_manifest()
        self.wave("a.wav", 123)
        self.wave("b.wav", 234)
        self.digest = compute_study_digest(self.manifest)
        self.rows = [
            self.row("i1", "incorrect", "correct"),
            self.row("i2", "correct", "incorrect"),
            self.row("i3", "skip", "correct"),
        ]

    def save_manifest(self):
        self.manifest.write_text(json.dumps({"schema_version": 1, "items": self.items}), encoding="utf-8")

    def wave(self, filename, sample):
        with wave.open(str(self.base / filename), "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(8000)
            w.writeframes(sample.to_bytes(2, "little", signed=True) * 80)

    def row(self, uid, a, b):
        return {"reviewer": "PRIVATE-REVIEWER", "id": uid, "a": a, "b": b, "study": self.digest,
                "timestamp": "2027-01-01T00:00:00Z", "note": "PRIVATE FREE NOTE",
                "note_a": "PRIVATE NOTE A", "note_b": "PRIVATE NOTE B", "revision": 7,
                "left_source": "a", "text": "PRIVATE SENTENCE", "audio": "PRIVATE AUDIO"}

    def make(self, ids=None, rows=None, key=KEY, consent=None):
        return c.build_package(self.digest, ["i1", "i2"] if ids is None else ids,
                               self.rows if rows is None else rows, key,
                               CONSENT if consent is None else consent)

    def save(self, data=None, path=None):
        p = self.path if path is None else path
        p.write_text(json.dumps(self.make() if data is None else data), encoding="utf-8")
        return p

    def cli(self, *args):
        return subprocess.run([sys.executable, "-B", str(ROOT / "contribution.py"), "import",
                               "--dataset", str(self.manifest), "--package", str(self.path),
                               "--out", str(self.out), *map(str, args)], capture_output=True,
                              encoding="utf-8", check=False)

    def test_build_only_allowed_fields_no_private_data(self):
        package = self.make()
        self.assertEqual(set(package), c.PACKAGE_FIELDS)
        self.assertEqual(package["kind"], c.KIND)
        self.assertEqual(len(package["contributor"]), 64)
        self.assertEqual(package["consent"], CONSENT)
        by_key = {row["item_key"]: row for row in package["items"]}
        self.assertEqual(by_key[c.item_key(self.digest, "i1")], {"item_key": c.item_key(self.digest, "i1"),
                                                               "a": "incorrect", "b": "correct"})
        self.assertEqual(by_key[c.item_key(self.digest, "i2")], {"item_key": c.item_key(self.digest, "i2"),
                                                               "a": "correct", "b": "incorrect"})
        self.assertTrue(all(set(row) == c.ITEM_FIELDS for row in package["items"]))
        encoded = json.dumps(package)
        for token in ("PRIVATE", KEY, "timestamp", "left_source", "reviewer", "note", "revision"):
            self.assertNotIn(token, encoded)
        self.assertEqual(self.make(), self.make(ids=["i2", "i1"]))
        self.assertNotEqual(package["contributor"], self.make(key="82"*16)["contributor"])

    def test_distinct_studies_have_distinct_pseudonyms(self):
        one = self.make()["contributor"]
        digest = "f"*64
        rows = [dict(r, study=digest) for r in self.rows]
        other = c.build_package(digest, ["i1"], rows, KEY, CONSENT)["contributor"]
        self.assertNotEqual(one, other)

    def test_raw_identifier_never_appears_even_if_email_or_path(self):
        uid = "fake-reviewer@example.invalid/C:/EXAMPLE/PRIVATE.wav"
        self.items[0]["id"] = uid
        self.save_manifest()
        self.digest = compute_study_digest(self.manifest)
        rows = [self.row(uid, "correct", "incorrect")]
        package = self.make(ids=[uid], rows=rows)
        dump = json.dumps(package)
        self.assertNotIn(uid, dump)
        self.assertNotIn("example.invalid", dump)
        self.assertNotIn("EXAMPLE", dump)
        self.assertNotIn("PRIVATE", dump)
        self.save(package)
        c.import_packages(self.manifest, [self.path], self.out)
        row = json.loads(self.out.read_text(encoding="utf-8"))
        self.assertEqual(row["id"], uid)

    def test_build_requires_explicit_consents_and_exact_schema(self):
        for permission in ({}, dict(CONSENT, private_analysis=False),
                           dict(CONSENT, private_analysis=1), dict(CONSENT, public_aggregates=0),
                           dict(CONSENT, version=True), dict(CONSENT, training=True)):
            with self.subTest(permission=permission), self.assertRaises(ValueError):
                self.make(consent=permission)
        for key in ("", "A"*32, "0"*31):
            with self.subTest(key=key), self.assertRaises(ValueError):
                self.make(key=key)

    def test_build_selection_scope_and_binding_fail_closed(self):
        for ids in ([], ["i1","i1"], ["i3"], ["no-such-item"], "i1"):
            with self.subTest(ids=ids), self.assertRaises(ValueError):
                self.make(ids=ids)
        for rows in ([self.rows[0], self.rows[0]], [dict(self.rows[0], study="0"*64)],
                     [self.rows[0], dict(self.rows[1], reviewer="OTHER")]):
            with self.assertRaises(ValueError):
                self.make(ids=["i1"], rows=rows)

    def test_import_idempotent_and_analyst_readable(self):
        self.save()
        p = self.cli()
        self.assertEqual(p.returncode, 0, p.stderr)
        first = json.loads(p.stdout)
        self.assertEqual((first["imported_pairs"], first["total_pairs"]), (2, 2))
        old = self.out.read_bytes()
        again = self.cli()
        self.assertEqual(again.returncode, 0, again.stderr)
        self.assertEqual(json.loads(again.stdout)["duplicate_pairs_ignored"], 2)
        self.assertEqual(self.out.read_bytes(), old)
        report = analyze.analyze_study(self.manifest, self.out)
        self.assertEqual(report["dataset_binding"]["status"], "verified")
        self.assertEqual((report["overall"]["paired"]["b_improved"], report["overall"]["paired"]["b_regressed"]), (1,1))
        for line in old.splitlines():
            row = json.loads(line)
            self.assertEqual(row["consent"], CONSENT)
            self.assertEqual(row["timestamp_origin"], "local_import")
            self.assertNotIn("PRIVATE", line.decode())

    def test_multiple_packages_merge_and_keep_separate_opt_in(self):
        p1 = self.save(self.make(ids=["i1"]))
        p2 = self.save(self.make(ids=["i1","i2"], key="82"*16,
                                 consent=dict(CONSENT, public_aggregates=True)), self.base/"other.json")
        result = c.import_packages(self.manifest, [p1,p2,p1], self.out)
        self.assertEqual((result["imported_pairs"], result["duplicate_pairs_ignored"], result["total_pairs"]), (3,1,3))
        rows = [json.loads(line) for line in self.out.read_text(encoding="utf-8").splitlines()]
        self.assertEqual(sum(r["consent"]["public_aggregates"] for r in rows), 2)
        self.assertEqual(len({r["reviewer"] for r in rows}), 2)

    def test_conflict_or_consent_change_never_overwrites_or_partially_merges(self):
        self.save(self.make(ids=["i1"]))
        c.import_packages(self.manifest, [self.path], self.out)
        original = self.out.read_bytes()
        package = self.make()
        next(row for row in package["items"] if row["item_key"] == c.item_key(self.digest, "i1"))["a"] = "correct"
        for bad in (package, self.make(consent=dict(CONSENT, public_aggregates=True))):
            self.save(bad)
            with self.assertRaisesRegex(ValueError, "Conflicting"):
                c.import_packages(self.manifest, [self.path], self.out)
            self.assertEqual(self.out.read_bytes(), original)
        self.assertFalse(self.out.with_name(self.out.name+".curator-lock").exists())

    def test_invalid_packages_cannot_write_output(self):
        cases = []
        good = self.make()
        cases.extend([dict(good, notes="PRIVATE"), dict(good, study="0"*64),
                      dict(good, consent=dict(CONSENT, private_analysis=False)),
                      dict(good, contributor="wrong"), dict(good, schema_version=True)])
        for k, v in (("id", "unknown"), ("item_key", "0"*64), ("a", "skip"), ("raw_audio", "private")):
            bad = copy.deepcopy(good)
            bad["items"][0][k] = v
            cases.append(bad)
        bad = copy.deepcopy(good)
        bad["items"].append(copy.deepcopy(bad["items"][0]))
        cases.append(bad)
        for record in cases:
            with self.subTest(record=record):
                self.save(record)
                with self.assertRaises(ValueError):
                    c.import_packages(self.manifest, [self.path], self.out)
                self.assertFalse(self.out.exists())
        self.path.write_text('{"kind":"a","kind":"b"}', encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "Duplicate JSON"):
            c.import_packages(self.manifest, [self.path], self.out)
        self.assertFalse(self.out.exists())

    def test_mismatching_manifest_text_or_audio_rejects(self):
        self.save()
        self.items[0]["text"] = "target changed"
        self.save_manifest()
        self.assertIn("fingerprint", self.cli().stderr)
        self.assertFalse(self.out.exists())
        self.items[0]["text"] = "target after"
        self.save_manifest()
        self.wave("a.wav", 321)
        ret = self.cli()
        self.assertEqual(ret.returncode, 2)
        self.assertIn("fingerprint", ret.stderr)
        self.assertFalse(self.out.exists())

    def test_does_not_overwrite_unrelated_or_empty_journal_or_input(self):
        self.save()
        for content in (b"", (json.dumps(self.rows[0])+"\n").encode()):
            self.out.write_bytes(content)
            with self.assertRaises(ValueError):
                c.import_packages(self.manifest, [self.path], self.out)
            self.assertEqual(self.out.read_bytes(), content)
        self.out.unlink()
        package_jsonl = self.base / "argument.jsonl"
        self.save(path=package_jsonl)
        before = package_jsonl.read_bytes()
        with self.assertRaisesRegex(ValueError, "overwrite"):
            c.import_packages(self.manifest, [package_jsonl], package_jsonl)
        self.assertEqual(package_jsonl.read_bytes(), before)

    def test_output_lock_preserves_existing_lock(self):
        self.save()
        lock = self.out.with_name(self.out.name+".curator-lock")
        lock.write_text("external process", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "locked"):
            c.import_packages(self.manifest, [self.path], self.out)
        self.assertEqual(lock.read_text(encoding="utf-8"), "external process")
        self.assertFalse(self.out.exists())


if __name__ == "__main__":
    unittest.main()
