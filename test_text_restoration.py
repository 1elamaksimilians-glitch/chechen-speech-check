import hashlib
import json
from pathlib import Path
import tempfile
import unittest
import text_restoration as tr


class TestTextRestoration(unittest.TestCase):
    def setUp(self):
        self.books={"one":"alpha, beta gamma. alpha, beta delta", "two":"alpha, beta eta", "three":"alpha, beta gamma"}

    def test_exact_punctuation_without_lexical_change(self):
        result=tr.Baseline().fit(self.books).suggest("Alpha  beta gamma")
        self.assertEqual(result["candidate"],"Alpha,  beta gamma")
        self.assertEqual(result["original"],"Alpha  beta gamma")
        self.assertEqual(result["lexical_changes"],0)
        self.assertEqual(result["case_changes"],0)
        self.assertTrue(result["needs_human_review"])
        self.assertEqual(result["edits"][0]["offset"],5)

    def test_context_disagreement_abstains(self):
        b={"one":"alpha, beta gamma", "two":"alpha beta gamma", "three":"alpha; beta gamma", "four":"alpha, beta gamma"}
        self.assertEqual(tr.Baseline().fit(b).suggest("alpha beta gamma")["edits"],[])

    def test_one_book_repetition_not_multiple_sources(self):
        b={"one":"alpha, beta alpha, beta alpha, beta alpha, beta"}
        self.assertEqual(tr.Baseline().fit(b).suggest("alpha beta")["candidate"],"alpha beta")

    def test_existing_punctuation_preserved(self):
        m=tr.Baseline().fit(self.books)
        for text in ("Alpha! beta", "Alpha — beta", "Alpha \"beta\"", "alpha😺beta", "alpha,beta", "alpha? beta"):
            self.assertEqual(m.suggest(text)["candidate"],text)

    def test_numbers_and_edge_cases_unchanged(self):
        m=tr.Baseline().fit({"one":"xx, 2027 yy. xx, 2027", "two":"xx, 2027", "three":"xx, 2027"})
        for text in ("xx 2027 yy", "xx", "", "3.14", "https://example.com"):
            self.assertEqual(m.suggest(text)["candidate"],text)

    def test_cyrillic_palochka_kept(self):
        b={"one":"тӏ, а тӏ, а", "two":"тӏ, а", "three":"тӏ, а"}
        r=tr.Baseline().fit(b).suggest("Тӏ а")
        self.assertEqual(r["candidate"],"Тӏ, а")

    def test_unseen_context_no_hallucination(self):
        self.assertEqual(tr.Baseline().fit(self.books).suggest("unseen context")['candidate'],"unseen context")

    def test_source_heldout_and_metrics(self):
        b={"one":"alpha, beta alpha, beta", "two":"alpha, beta alpha, beta", "three":"alpha, beta alpha, beta"}
        report=tr.evaluate(b)
        self.assertEqual(report["books"],3)
        self.assertEqual(len(report["folds"]),3)
        self.assertEqual(report["gold"],6)
        self.assertEqual(report["correct"],6)
        self.assertEqual(report["precision"],1.0)
        self.assertEqual(report["recall"],1.0)
        self.assertNotIn("alpha",json.dumps(report))
        self.assertNotIn("beta",json.dumps(report))
        with self.assertRaises(ValueError):tr.evaluate({"one":"a,b","two":"a b"})

    def test_no_holdout_leakage(self):
        b={"one":"alpha, beta "*6,"two":"unrelated context","three":"more words","four":"other phrases"}
        report=tr.evaluate(b)
        self.assertEqual(report["gold"],6)
        self.assertEqual(report["correct"],0)
        self.assertEqual(report["recall"],0.0)
        self.assertEqual(report["f1"],0.0)
        self.assertIsNone(report["precision"])

    def test_manifest_digest_rights_and_duplicate(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td); p=root/"manifest.json"
            source=root/"book.txt"; source.write_text("alpha, beta",encoding="utf-8")
            entry={"source_group":"book-01","text":"book.txt","sha256":hashlib.sha256(source.read_bytes()).hexdigest(),"private_text_asr":True}
            data={"schema_version":1,"kind":"private-punctuation-books","books":[entry]}
            def write():p.write_text(json.dumps(data),encoding="utf-8")
            write();self.assertEqual(tr.load_books(p),{"book-01":"alpha, beta"})
            entry["private_text_asr"]=False;write()
            with self.assertRaises(ValueError):tr.load_books(p)
            entry["private_text_asr"]=True;entry["text"]="../book.txt";write()
            with self.assertRaises(ValueError):tr.load_books(p)
            entry["text"]="book.txt";data["books"].append(dict(entry,source_group="book-02"));write()
            with self.assertRaises(ValueError):tr.load_books(p)
            data["books"].pop();source.write_text("changed",encoding="utf-8");write()
            with self.assertRaises(ValueError):tr.load_books(p)

    def test_cli_private_output_no_overwrite(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td); p=root/"manifest.json"; src=root/"src.txt"; raw=root/"literal.txt"; result=root/"candidate.json"
            src.write_text("one, two three",encoding="utf-8"); raw.write_text("one two",encoding="utf-8")
            entry={"source_group":"book-01","text":"src.txt","sha256":hashlib.sha256(src.read_bytes()).hexdigest(),"private_text_asr":True}
            p.write_text(json.dumps({"schema_version":1,"kind":"private-punctuation-books","books":[entry]}),encoding="utf-8")
            argv=["suggest","--books",str(p),"--input",str(raw),"--out",str(result)]
            self.assertEqual(tr.main(argv),0)
            saved=result.read_bytes();self.assertEqual(json.loads(saved)["candidate"],"one two")
            self.assertEqual(tr.main(argv),2)
            self.assertEqual(result.read_bytes(),saved)


if __name__=="__main__":unittest.main()
