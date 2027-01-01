"""Synthetic, dependency-free exact override contract and safety regressions."""
from __future__ import annotations

import copy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import pronunciation_overrides as overrides


MODEL = overrides.model_revision_digest({"checkpoint.safe": {"size": 42, "sha256": "a" * 64}})
OTHER = "b" * 64
STUDY = "c" * 64


def rule(text, target, replacement, *, uid="rule01", occurrence=0,
         status="approved_for_exact_preview", digest=MODEL):
    lo = -1
    for _ in range(occurrence + 1):
        lo = text.index(target, lo + 1)
    return {
        "id": uid, "target": target, "replacement": replacement, "status": status,
        "provenance": {"id": "review01", "study": STUDY, "model_revision": digest},
        "scope": {"exact_text": text, "target_start": lo, "target_end": lo + len(target)},
    }


def adjacent(target, replacement, *, left="", right="", uid="adjacent",
             status="approved_for_exact_preview"):
    return {
        "id": uid, "target": target, "replacement": replacement, "status": status,
        "provenance": {"id": "review02", "study": STUDY, "model_revision": MODEL},
        "scope": {"left_context": left, "right_context": right},
    }


def document(*rules):
    return {"schema_version": 1, "rules": list(rules)}


class OverrideTests(unittest.TestCase):
    def apply(self, text, doc, **kwargs):
        return overrides.apply_overrides(text, doc, model_revision=MODEL,
                                         enabled=kwargs.pop("enabled", True), **kwargs)

    def test_phrase_join_preserves_display_and_only_explicit_span(self):
        text = "\U0001f7e2  \u0430\u0431\u0430 \u0434\u0430\u0440,\r\n  \u0437\u0443\u043d!"
        target = "\u0430\u0431\u0430 \u0434\u0430\u0440"
        replacement = "\u0430\u0431\u0430\u0434\u0430\u0440"
        doc = document(rule(text, target, replacement))
        before = copy.deepcopy(doc)
        result = self.apply(text, doc)
        self.assertEqual(result["display_text"], text)
        self.assertEqual(result["synthesis_text"], text.replace(target, replacement))
        self.assertEqual(doc, before)
        change = result["applied"][0]
        self.assertEqual(text[change["start"]:change["end"]], target)
        self.assertEqual(result["synthesis_text"][change["synthesis_start"]:change["synthesis_end"]],
                         replacement)
        self.assertEqual(change["start"], 3)  # emoji is one Unicode codepoint
        self.assertEqual(result["audit"]["status"], "applied")
        self.assertFalse(result["audit"]["model_weights_changed"])
        self.assertFalse(result["audit"]["linguistic_quality_verified"])

    def test_operator_explicit_opt_in(self):
        text = "alpha beta, gamma."
        doc = document(rule(text, "alpha beta", "alphabeta"))
        off = overrides.apply_overrides(text, doc, model_revision=MODEL)
        self.assertEqual(off["synthesis_text"], text)
        self.assertEqual(off["audit"]["status"], "off")
        self.assertEqual(off["applied"], [])
        self.assertEqual(self.apply(text, doc)["synthesis_text"], "alphabeta, gamma.")
        with self.assertRaises(ValueError):
            self.apply(text, doc, enabled="true")

    def test_candidate_disabled_wrong_version_never_promoted(self):
        text = "alpha beta."
        for status in ("candidate", "disabled"):
            doc = document(rule(text, "alpha beta", "alphabeta", status=status))
            with self.subTest(status=status):
                got = self.apply(text, doc, rule_ids=["rule01"])
                self.assertEqual(got["synthesis_text"], text)
                self.assertEqual(got["audit"]["status"], "no_match")
        doc = document(rule(text, "alpha beta", "alphabeta", digest=OTHER))
        got = self.apply(text, doc)
        self.assertEqual(got["synthesis_text"], text)
        self.assertEqual(got["audit"]["eligible_rule_count"], 0)

    def test_exact_scope_no_case_normalization_or_punctuation_fallback(self):
        text = "Alpha beta."
        doc = document(rule(text, "Alpha beta", "Alphabeta"))
        for other in ("alpha beta.", "Alpha beta!", "Alpha  beta.", " Alpha beta.", "Alpha beta. "):
            with self.subTest(other=other):
                self.assertEqual(self.apply(other, doc)["synthesis_text"], other)
        text = "caf\u00e9 tea"
        doc = document(rule(text, "caf\u00e9 tea", "caf\u00e9tea"))
        decomposed = "cafe\u0301 tea"
        self.assertEqual(self.apply(decomposed, doc)["synthesis_text"], decomposed)

    def test_exact_offsets_distinguish_repetition(self):
        text = "alpha beta, alpha beta."
        got = self.apply(text, document(rule(text, "alpha beta", "alphabeta", occurrence=1)))
        self.assertEqual(got["synthesis_text"], "alpha beta, alphabeta.")
        self.assertEqual(got["applied"][0]["start"], 12)

    def test_adjacent_literal_scope_and_context_outer_boundaries(self):
        doc = document(adjacent("alpha beta", "alphabeta", left="before ", right=" after"))
        self.assertEqual(self.apply("before alpha beta after.", doc)["synthesis_text"],
                         "before alphabeta after.")
        for text in ("unbefore alpha beta after.", "before alpha beta aftermath.",
                     "before  alpha beta after.", "before alpha beta  after.",
                     "before xalpha beta after.", "before alpha betay after."):
            with self.subTest(text=text):
                self.assertEqual(self.apply(text, doc)["synthesis_text"], text)
        doc = document(adjacent("alpha beta", "alphabeta", right=", after"))
        self.assertEqual(self.apply("alpha beta, after", doc)["synthesis_text"], "alphabeta, after")
        self.assertEqual(self.apply("alpha beta; after", doc)["synthesis_text"], "alpha beta; after")
        with self.assertRaises(ValueError):
            overrides.validate_rules(document(adjacent("alpha", "other", left=" \t")))
        with self.assertRaises(ValueError):
            overrides.validate_rules(document(adjacent("alpha", "other", left="before")))

    def test_protected_identifiers_untouched(self):
        for text in ("https://alpha beta", "me@alpha beta", "folder/alpha beta",
                     "folder\\alpha beta", "alpha.example beta"):
            r = adjacent("alpha", "other", right=" beta")
            self.assertEqual(self.apply(text, document(r))["synthesis_text"], text)
        with self.assertRaises(ValueError):
            overrides.validate_rules(document(rule("https://alpha beta", "alpha", "other")))

    def test_reject_partial_word_or_punctuation_splits(self):
        for text, target in (
            ("alphabet beta", "alpha"), ("beta alphabet", "abet"),
            ("alpha-beta.", "alpha"), ("alpha's beta", "alpha"),
            ("alpha_beta.", "beta"), ("alpha\u0301 beta", "alpha"),
            ("alpha, beta", "alpha, beta"), ("alpha beta", " alpha"),
            ("alpha  beta", "alpha  beta "),
        ):
            with self.subTest(text=text,target=target):
                try:
                    r = rule(text, target, "new")
                except ValueError:
                    # Explicitly create invalid offsets to test scope validation.
                    r = rule("alpha beta", "alpha beta", "new")
                    r["target"] = target
                    r["scope"] = {"exact_text": text, "target_start": 0, "target_end": len(target)}
                with self.assertRaises(ValueError):
                    overrides.validate_rules(document(r))
        for replacement in ("other,", " new", "new\nnext", "new_name", "new|name"):
            with self.subTest(replacement=replacement):
                with self.assertRaises(ValueError):
                    overrides.validate_rules(document(rule("alpha", "alpha", replacement)))

    def test_combining_marks_and_valid_cyrillic_are_preserved(self):
        text = "\u0430\u0301\u0431  \u0434\u0430\u0440"
        target = "\u0430\u0301\u0431"
        got = self.apply(text, document(rule(text, target, "\u0430\u0431")))
        self.assertEqual(got["synthesis_text"], "\u0430\u0431  \u0434\u0430\u0440")
        with self.assertRaises(ValueError):
            overrides.validate_rules(document(rule("\u0301x test", "\u0301x", "x")))

    def test_overlapping_rules_are_atomic_error_not_arbitrary_choice(self):
        text = "alpha beta gamma"
        r1 = rule(text, "alpha beta", "alphabeta", uid="first")
        for r2 in (rule(text, "beta gamma", "betagamma", uid="second"),
                   rule(text, "alpha beta", "another", uid="second"),
                   rule(text, "alpha beta", "alphabeta", uid="second")):
            doc = document(r1, r2)
            before = copy.deepcopy(doc)
            with self.assertRaisesRegex(ValueError, "overlap"):
                self.apply(text, doc)
            self.assertEqual(doc, before)
            self.assertEqual(self.apply(text, doc, rule_ids=["first"])["synthesis_text"],
                             "alphabeta gamma")
        # A candidate overlap cannot override a truly opted-in approved rule.
        pending = rule(text, "beta gamma", "betagamma", uid="second", status="candidate")
        self.assertEqual(self.apply(text, document(r1, pending))["synthesis_text"], "alphabeta gamma")

    def test_nonoverlap_output_offsets_and_no_cascade(self):
        text = "alpha beta, gamma."
        r1 = rule(text, "alpha beta", "x", uid="first")
        r2 = rule(text, "gamma", "word longer", uid="second")
        r3 = adjacent("x", "new", right=", gamma.", uid="would-cascade")
        result = self.apply(text, document(r2, r3, r1))
        self.assertEqual(result["synthesis_text"], "x, word longer.")
        self.assertEqual([x["rule_id"] for x in result["applied"]], ["first", "second"])
        for change, expected in zip(result["applied"], ["x", "word longer"]):
            self.assertEqual(result["synthesis_text"][change["synthesis_start"]:change["synthesis_end"]], expected)

    def test_audit_has_no_literal_text_and_known_provenance(self):
        text = "secretword privatephrase."
        r = rule(text, "secretword privatephrase", "privatejoined")
        result = self.apply(text, document(r))
        encoded = json.dumps(result["audit"])
        for secret in ("secretword", "privatephrase", "privatejoined"):
            self.assertNotIn(secret, encoded)
        self.assertEqual(result["applied"][0]["provenance_id"], "review01")
        self.assertEqual(result["applied"][0]["study"], STUDY)
        self.assertEqual(result["applied"][0]["model_revision"], MODEL)
        self.assertEqual(result["audit"]["scope"], "local_exact_preview_only")

    def test_schema_rejects_bad_extra_fields_digests_and_ids(self):
        text = "alpha beta"
        base = document(rule(text, "alpha beta", "alphabeta"))
        cases = [
            ("extra", True), ("status", "approved"), ("status", []),
            ("id", "../rule"), ("target", "alpha; beta"),
            ("replacement", "alpha beta"), ("scope", {}),
            ("scope", {"left_context": "before ", "exact_text": text}),
            ("scope", {"exact_text": text, "target_start": True, "target_end": 10}),
            ("provenance", {"id": "proof", "study": "A" * 64, "model_revision": MODEL}),
            ("provenance", {"id": "proof", "study": STUDY, "model_revision": "a" * 63}),
            ("provenance", {"id": "proof", "study": STUDY, "model_revision": MODEL,
                            "rating": "correct"}),
        ]
        for key, value in cases:
            with self.subTest(key=key):
                doc = copy.deepcopy(base)
                doc["rules"][0][key] = value
                with self.assertRaises(ValueError):
                    overrides.validate_rules(doc)
        both = document(base["rules"][0], dict(base["rules"][0], id="RULE01"))
        with self.assertRaises(ValueError):
            overrides.validate_rules(both)
        with self.assertRaises(ValueError):
            overrides.validate_rules({"schema_version": True, "rules": []})
        with self.assertRaises(ValueError):
            self.apply(text + "\u0000", base)

    def test_selection_validation_and_empty_document_falls_back(self):
        text = "alpha beta"
        doc = document(rule(text, "alpha beta", "alphabeta"))
        for ids in ([], ["missing"], ["rule01","rule01"], ["../rule01"], "rule01", [True]):
            with self.subTest(ids=ids):
                with self.assertRaises(ValueError):
                    self.apply(text, doc, rule_ids=ids)
        self.assertEqual(self.apply(text, document())["synthesis_text"], text)
        with self.assertRaises(ValueError):
            overrides.apply_overrides(text, doc, model_revision="not-digest", enabled=True)

    def test_model_digest_pins_filename_size_and_hash_independent_order(self):
        first = {"checkpoint.safe": {"size": 42, "sha256": "a" * 64},
                 "vocab.json": {"size": 17, "sha256": "b" * 64}}
        second = dict(reversed(list(first.items())))
        digest = overrides.model_revision_digest(first)
        self.assertEqual(digest, overrides.model_revision_digest(second))
        for name, value in (("size", 43), ("sha256", "d" * 64)):
            altered = copy.deepcopy(first)
            altered["checkpoint.safe"][name] = value
            self.assertNotEqual(digest, overrides.model_revision_digest(altered))
        renamed = dict(first)
        renamed["different.safe"] = renamed.pop("checkpoint.safe")
        self.assertNotEqual(digest, overrides.model_revision_digest(renamed))
        for invalid in ({}, {"x":{"size":True,"sha256":"a"*64}},
                        {"../x":{"size":2,"sha256":"a"*64}},
                        {"x":{"size":2,"sha256":"A"*64}}):
            with self.subTest(invalid=invalid):
                with self.assertRaises(ValueError):
                    overrides.model_revision_digest(invalid)

    def test_load_strict_bounded_json_and_no_silent_duplicate(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "rules.json"
            doc = document(rule("alpha beta", "alpha beta", "alphabeta"))
            path.write_text(json.dumps(doc), encoding="utf-8")
            self.assertEqual(overrides.load_rules(path), doc)
            invalids = (
                b'{"schema_version":1,"schema_version":1,"rules":[]}',
                b'{"schema_version":1,"rules":[{"bad":NaN}]}',
                b'{"schema_version":1,"rules":[],"extra":0}',
                b'\xff\xfe',
                b'[' * 5000,
                b' ' * (overrides.MAX_RULE_FILE + 1),
            )
            for invalid in invalids:
                with self.subTest(size=len(invalid)):
                    path.write_bytes(invalid)
                    with self.assertRaises(ValueError):
                        overrides.load_rules(path)

    def test_match_and_output_limits_fail_closed(self):
        doc = document(adjacent("alpha", "x", right=" beta"))
        text = "alpha beta " * (overrides.MAX_MATCHES + 1)
        with self.assertRaisesRegex(ValueError, "Too many"):
            self.apply(text, doc)
        doc = document(adjacent("a", "x" * overrides.MAX_PHRASE, right=" b"))
        with self.assertRaisesRegex(ValueError, "size limit"):
            self.apply("a b " * 40, doc)

    def test_cli_audit_only_no_literal_and_no_file_changes(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "rules.json"
            source = Path(root) / "source.txt"
            text = "privateword alpha."
            source.write_text(text, encoding="utf-8")
            doc = document(rule(text, "privateword alpha", "privatewordalpha"))
            path.write_text(json.dumps(doc), encoding="utf-8")
            before = (path.read_bytes(), source.read_bytes())
            cmd = [
                sys.executable, "-B", str(Path(overrides.__file__)), "--text-file", str(source),
                "--rules", str(path), "--model-revision", MODEL, "--enable-exact-preview",
            ]
            raw = subprocess.check_output(cmd + ["--audit-only"])
            report = json.loads(raw)
            self.assertEqual(report["status"], "applied")
            self.assertNotIn(b"privateword", raw)
            result = json.loads(subprocess.check_output(cmd))
            self.assertEqual(result["display_text"], text)
            self.assertEqual(result["synthesis_text"], "privatewordalpha.")
            self.assertEqual((path.read_bytes(), source.read_bytes()), before)


if __name__ == "__main__":
    unittest.main()
