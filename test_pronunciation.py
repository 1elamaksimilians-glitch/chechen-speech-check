"""Text-only toy fixtures; these are not linguistic judgments or speech results."""
import json
from pathlib import Path
import tempfile
import unittest

import pronunciation as p


class PronunciationInspectorTests(unittest.TestCase):
    def kinds(self, result):
        return {w["kind"] for w in result["warnings"]}

    def rule(self, **kw):
        base = dict(id="toy-rule", target="\u043c\u0430\u0436",
                    replacement="\u043c\u0410\u0436",
                    left_context="\u0430 ", right_context=",",
                    status="candidate", provenance="fictional software fixture, no phonetic claim")
        return {**base, **kw}

    def document(self, *rows):
        return dict(schema_version=1, rules=list(rows))

    def test_internal_digit_and_true_capital_palochka(self):
        text = "\u0434" + "1" + "\u0430 \u04c0\u0430, \u0434\u04cf\u0430"
        r = p.inspect(text)
        self.assertEqual(r["original"], text)
        self.assertEqual(r["normalization_candidate"], "\u0434\u04cf\u0430 \u04cf\u0430, \u0434\u04cf\u0430")
        self.assertEqual([x["start"] for x in r["normalization_changes"]], [1, 4])
        self.assertTrue(r["normalization_changed"])

    def test_numbers_and_ambiguous_edges_unchanged(self):
        text = "2021 2027\u0448 1 1\u0433\u043e\u0434 \u0441\u043b\u043e\u0432\u043e1 \u0430" + "11" + "\u0431 3,14 \u0410" + "1" + "\u0411"
        r = p.inspect(text, plan_commas=True)
        self.assertEqual(r["normalization_candidate"], text)
        self.assertEqual(r["normalization_changes"], [])
        self.assertIn("ambiguous_digit_one", self.kinds(r))
        self.assertFalse(r["punctuation"]["commas"][0]["suitable_for_boundary_review"])

    def test_mixed_script_not_replaced(self):
        for middle in ("I", "l", "|", "\u0131", "\u0456", "\u0399", "\u03b9", "a"):
            with self.subTest(middle=middle):
                text = "\u0434" + middle + "\u0430"
                r = p.inspect(text)
                self.assertEqual(r["normalization_candidate"], text)
                self.assertIn("mixed_script_or_lookalike", self.kinds(r))

    def test_urls_email_paths_preserved(self):
        text = "https://example.test/\u0434" + "1" + "\u0430?q=1, www.demo.test/\u04c0\u0430, \u0434" + "1" + "\u0430@example.test \u0430/\u0434" + "1" + "\u0430"
        r = p.inspect(text, plan_commas=True)
        self.assertEqual(r["normalization_candidate"], text)
        self.assertIn("protected_token", self.kinds(r))
        self.assertEqual(r["punctuation"]["boundary_experiment"]["candidate_comma_indices"], [])

    def test_ordinary_capital_and_internal_markup_preserved(self):
        text = "\u041d\u043e\u0445\u0447\u0438\u0439\u043d \u041c\u0410\u0416, \u043c\u0410\u0436."
        r = p.inspect(text, plan_commas=True)
        self.assertEqual(r["normalization_candidate"], text)
        marks = [w for w in r["warnings"] if w["kind"] == "possible_internal_capital_markup"]
        self.assertEqual(len(marks), 1)
        self.assertEqual(text[marks[0]["start"]:marks[0]["end"]], "\u043c\u0410\u0436")
        self.assertTrue(r["punctuation"]["boundary_experiment"]["proposed_only"])
        self.assertEqual(r["punctuation"]["boundary_experiment"]["candidate_comma_indices"], [text.index(",")])

    def test_scoped_rule_exact_context_and_one_span(self):
        word = "\u043c\u0430\u0436"
        text = "\U0001f642 \u0430 " + word + ", \u0431 " + word + ", \u0430 " + word + "."
        r = p.inspect(text, self.document(self.rule()))
        self.assertEqual(r["original"], text)
        self.assertEqual(len(r["rule_candidates"]), 1)
        row = r["rule_candidates"][0]
        self.assertEqual(text[row["start"]:row["end"]], word)
        self.assertEqual(row["candidate_text"], text[:row["start"]] + "\u043c\u0410\u0436" + text[row["end"]:])
        self.assertEqual(r["normalization_candidate"], text)
        self.assertEqual(row["supporting_rules"][0]["status"], "candidate")

    def test_left_and_right_context_do_not_match_partial_other_word(self):
        word = "\u043c\u0430\u0436"
        # left literal "a " cannot match word ending a
        text = "\u0434\u0430 " + word + ","
        self.assertEqual(p.inspect(text, self.document(self.rule()))["rule_candidates"], [])
        rule = self.rule(left_context="", right_context=" \u0430")
        text = word + " \u0430\u043c"
        self.assertEqual(p.inspect(text, self.document(rule))["rule_candidates"], [])

    def test_select_second_occurrence(self):
        word = "\u043c\u0430\u0436"
        text = "\u0430 " + word + ", \u0430 " + word + ","
        start = text.rfind(word)
        self.assertEqual(len(p.inspect(text, self.document(self.rule()))["rule_candidates"]), 2)
        r = p.inspect(text, self.document(self.rule()), (start, start + len(word)))
        self.assertEqual(len(r["rule_candidates"]), 1)
        self.assertEqual(r["rule_candidates"][0]["start"], start)
        with self.assertRaises(ValueError):
            p.inspect(text, self.document(self.rule()), (start+1, start+len(word)))

    def test_no_context_invalid_and_rejected_rule_inactive(self):
        with self.assertRaises(ValueError):
            p.inspect("\u043c\u0430\u0436", self.document(self.rule(left_context="", right_context=" ")))
        text = "\u0430 \u043c\u0430\u0436,"
        r = p.inspect(text, self.document(self.rule(status="rejected")))
        self.assertEqual(r["rule_candidates"], [])
        r = p.inspect(text, self.document(self.rule(status="reference_only")))
        self.assertEqual(r["rule_candidates"], [])

    def test_conflicts_refused_consistent_rules_coalesce(self):
        text = "\u0430 \u043c\u0430\u0436,"
        with self.assertRaisesRegex(ValueError, "conflicting"):
            p.inspect(text, self.document(self.rule(), self.rule(id="second", replacement="\u043c\u0430\u0416")))
        result = p.inspect(text, self.document(self.rule(), self.rule(id="second", status="approved")))
        self.assertEqual(len(result["rule_candidates"]), 1)
        self.assertEqual(len(result["rule_candidates"][0]["supporting_rules"]), 2)

    def test_rule_candidate_separate_from_normalization(self):
        text = "\u0430 \u043c\u0430\u0436, \u0434" + "1" + "\u0430"
        r = p.inspect(text, self.document(self.rule()))
        self.assertTrue(r["normalization_changed"])
        self.assertTrue(r["normalization_candidate"].endswith("\u0434\u04cf\u0430"))
        self.assertTrue(r["rule_candidates"][0]["candidate_text"].endswith("\u04341\u0430"))

    def test_rule_validation_missing_provenance_duplicate_unknown_field(self):
        doc = self.rule()
        del doc["provenance"]
        for rules in [self.document(doc), self.document(self.rule(), self.rule()),
                      self.document(self.rule(unknown_field=True)), self.document(self.rule(provenance=" ")),
                      self.document(self.rule(replacement=""))]:
            with self.assertRaises(ValueError):
                p.inspect("\u0430 \u043c\u0430\u0436,", rules)

    def test_rule_json_duplicate_keys(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "rules.json"
            path.write_text('{"schema_version":1,"schema_version":1,"rules":[]}', encoding="utf-8")
            with self.assertRaises(ValueError):
                p.load_rules(path)
            path.write_text(json.dumps(self.document(self.rule())), encoding="utf-8")
            self.assertEqual(len(p.load_rules(path)), 1)


if __name__ == "__main__":
    unittest.main()
