"""Standard-library tests; fixtures are synthetic tones, not speech."""
import csv
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import wave

import prepare_dataset as prep
from server import Study


def write_wav(path, first=0):
    with wave.open(str(path), "wb") as w:
        w.setparams((1, 2, 16000, 0, "NONE", "not compressed"))
        w.writeframes((first.to_bytes(2, "little", signed=True) + b"\x00\x00") * 160)


class PrepareDatasetTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()
        self.items = self.root / "items.tsv"
        self.a, self.b = self.root / "a", self.root / "b"
        self.dest = self.root / "new"
        self.a.mkdir()
        self.b.mkdir()
        self.rows([["item_1", "x \U0001f642 \u043c\u0430\u0436 \u043c\u0430\u0436", "8", "11"]])
        write_wav(self.a / "item_1.wav", 50)
        write_wav(self.b / "item_1.wav", 100)

    def rows(self, rows, header=prep.FIELDS):
        with self.items.open("w", encoding="utf-8-sig", newline="") as out:
            writer = csv.writer(out, delimiter="\t")
            writer.writerow(header)
            writer.writerows(rows)

    def prepare(self):
        return prep.prepare_dataset(self.items, self.a, self.b, self.dest)

    def reject(self):
        with self.assertRaises((ValueError, OSError, csv.Error)):
            self.prepare()
        self.assertFalse(self.dest.exists())

    def test_round_trip_manifest_and_study(self):
        manifest = self.prepare()
        self.assertEqual(manifest.name, "manifest.json")
        data = json.loads(manifest.read_text(encoding="utf-8"))
        self.assertEqual(data["schema_version"], 1)
        item = data["items"][0]
        self.assertEqual(item["text"][item["target_start"]:item["target_end"]], "\u043c\u0430\u0436")
        self.assertEqual(item["target_start"], 8)  # second occurrence after astral codepoint
        for side, source in (("a", self.a), ("b", self.b)):
            self.assertEqual(item["audio_" + side], f"audio/{side}/item_1.wav")
            self.assertEqual((self.dest / item["audio_" + side]).read_bytes(),
                             (source / "item_1.wav").read_bytes())
        with Study(manifest, self.root / "ratings.jsonl") as study:
            self.assertEqual(len(study.items), 1)
            self.assertFalse((self.root / "ratings.jsonl").exists())

    def test_existing_destination_untouched(self):
        self.dest.mkdir()
        keep = self.dest / "keep.txt"
        keep.write_text("unchanged", encoding="utf-8")
        with self.assertRaises(ValueError):
            self.prepare()
        self.assertEqual(keep.read_text(encoding="utf-8"), "unchanged")
        self.assertEqual(list(self.dest.iterdir()), [keep])

    def test_inside_repo_rejected_without_writing(self):
        dest = Path(prep.__file__).resolve().parent / "unused-private-output-for-test"
        with self.assertRaises(ValueError):
            prep.prepare_dataset(self.items, self.a, self.b, dest)

    def test_invalid_ids(self):
        for uid in ("../escape", "/absolute", "C:drive", "with.dot", "CON", "nul", "LPT1", "bad name", "bad\\name", "a" * 121):
            with self.subTest(uid=uid):
                self.rows([[uid, "one", "0", "3"]])
                self.reject()

    def test_case_colliding_ids(self):
        self.rows([["item_1", "one", "0", "3"], ["ITEM_1", "one", "0", "3"]])
        self.reject()

    def test_invalid_header_and_row(self):
        self.rows([["item_1", "one", "0", "3"]], ["id", "text", "start", "end"])
        self.reject()
        self.rows([["item_1", "one", "0", "3", "extra"]])
        self.reject()

    def test_invalid_utf8(self):
        self.items.write_bytes(b"id\ttext\ttarget_start\ttarget_end\nitem_1\t\xff\t0\t1\n")
        self.reject()

    def test_invalid_spans(self):
        for lo, hi in (("-1", "1"), ("0", "99"), ("1", "1"), ("1", "2"), ("1.0", "2")):
            with self.subTest(lo=lo, hi=hi):
                self.rows([["item_1", "a b", lo, hi]])
                self.reject()

    def test_missing_and_invalid_audio(self):
        target = self.b / "item_1.wav"
        target.unlink()
        self.reject()
        target.write_bytes(b"not audio" * 10)
        self.reject()

    def test_truncated_audio(self):
        target = self.b / "item_1.wav"
        target.write_bytes(target.read_bytes()[:-2])
        self.reject()

    def test_combining_mark_split_rejected(self):
        for lo, hi in (("0", "1"), ("1", "2")):
            self.rows([["item_1", "a\u0301 b", lo, hi]])
            self.reject()

    def test_same_size_same_mtime_mutation_before_copy(self):
        original = prep.copy_wav
        attempts = 0

        def changed_before_copy(src, fingerprint, dest, created):
            nonlocal attempts
            attempts += 1
            if attempts == 2:
                info = src.stat()
                old = src.read_bytes()
                src.write_bytes(old[:-1] + bytes([old[-1] ^ 1]))
                os.utime(src, ns=(info.st_atime_ns, info.st_mtime_ns))
            original(src, fingerprint, dest, created)

        with patch.object(prep, "copy_wav", side_effect=changed_before_copy):
            self.reject()

    def test_cleanup_of_own_failed_build(self):
        original = prep.copy_wav
        attempts = 0

        def interrupted(src, fingerprint, dest, created):
            nonlocal attempts
            attempts += 1
            original(src, fingerprint, dest, created)
            if attempts == 2:
                raise OSError("simulated failure")

        with patch.object(prep, "copy_wav", side_effect=interrupted):
            self.reject()
        self.assertTrue((self.a / "item_1.wav").is_file())
        self.assertTrue((self.b / "item_1.wav").is_file())


if __name__ == "__main__":
    unittest.main()
