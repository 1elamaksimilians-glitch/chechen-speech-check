import json
from pathlib import Path
import tempfile
import unittest
import boundary_candidates as bc


def item(written, *suggestions, uid="sample-1", group="book-1"):
    return {"id":uid,"source_group":group,"written_text":written,"private_review":True,
            "suggestions":[{"model_id":"toy-asr","revision":str(i+1),"text":s} for i,s in enumerate(suggestions)]}


def discover(*items):
    return bc.discover({"schema_version":1,"kind":"private-boundary-candidate-input","items":list(items)})


class BoundaryCandidatesTest(unittest.TestCase):
    def test_exact_join_and_span(self):
        r=discover(item("Вот Ааа  Ббб там.","вот аааббб там"))
        c=r['candidates'][0]
        self.assertEqual(c['display_text'],"Ааа  Ббб")
        self.assertEqual(c['acoustic_input_candidate'],"АааБбб")
        self.assertEqual(c['written_text'][slice(*c['written_span'])],c['display_text'])
        self.assertEqual(c['kind'],'join')
        self.assertTrue(c['observations'][0]['anchors']['left'])
        self.assertTrue(c['observations'][0]['anchors']['right'])
        self.assertFalse(c['production_approved'])

    def test_exact_split(self):
        c=discover(item("до Аааббб после","до ааа ббб после"))['candidates'][0]
        self.assertEqual(c['acoustic_input_candidate'],"Ааа ббб")
        self.assertEqual(c['kind'],'split')

    def test_boundary_shift(self):
        c=discover(item("до ааб бб после","до аа ббб после"))['candidates'][0]
        self.assertEqual(c['kind'],'boundary_shift')
        self.assertEqual(c['acoustic_input_candidate'],'аа ббб')

    def test_no_fuzzy_letter_edits(self):
        self.assertEqual(discover(item("до ааа ббб после","до ааавбб после"))['candidates'],[])

    def test_no_merging_across_punctuation(self):
        self.assertEqual(discover(item("до ааа, ббб после","до аааббб после"))['candidates'],[])
        self.assertEqual(discover(item("до аааббб после","до ааа, ббб после"))['candidates'],[])

    def test_minimal_changed_span(self):
        r=discover(item("лево ааа ббб право конец","лево аааббб право конец"))
        self.assertEqual(len(r['candidates']),1)
        self.assertEqual(r['candidates'][0]['display_text'],'ааа ббб')

    def test_repeated_compact_ambiguous(self):
        r=discover(item("до ааа ббб после ааа ббб конец","до аааббб после ааа ббб конец"))
        self.assertEqual(r['candidates'],[])
        self.assertGreater(r['summary']['ambiguous_observations'],0)

    def test_unanchored_skip(self):
        r=discover(item("до ааа ббб после","лево аааббб конец"))
        self.assertEqual(r['candidates'],[])
        self.assertGreater(r['summary']['unanchored_observations'],0)

    def test_whole_utterance_exact(self):
        c=discover(item("абба ввгг","аббаввгг"))['candidates'][0]
        self.assertTrue(c['observations'][0]['anchors']['whole_utterance'])
        self.assertEqual(c['display_text'],'абба ввгг')

    def test_mixed_script_and_numbers(self):
        r=discover(item("до aa ббб 123 после","до aaббб123 после"))
        self.assertEqual(r['candidates'],[])

    def test_dedup_versions_and_source_frequency(self):
        a=item("до ааа ббб после","до аааббб после","до аааббб после",uid='a',group='one')
        b=item("ещё ааа ббб конец","ещё аааббб конец",uid='b',group='two')
        r=discover(a,b)
        self.assertEqual(r['summary']['accepted_observations'],3)
        self.assertEqual(r['summary']['unique_item_span_variant'],2)
        self.assertEqual(r['candidates'][0]['exact_variant_item_count'],2)
        self.assertEqual(r['candidates'][0]['exact_variant_source_group_count'],2)
        self.assertEqual(len(r['candidates'][0]['observations']),2)
        self.assertFalse(r['candidates'][0]['production_approved'])

    def test_private_attestation_and_dup_id_required(self):
        a=item('до ааа ббб после','до аааббб после')
        with self.assertRaises(ValueError):discover(a,a)
        a['private_review']=False
        with self.assertRaises(ValueError):discover(a)
        a['private_review']=True;a['suggestions']*=2
        with self.assertRaises(ValueError):discover(a)

    def test_cli_no_overwrite(self):
        with tempfile.TemporaryDirectory() as td:
            src=Path(td)/'in.json';out=Path(td)/'out.json'
            src.write_text(json.dumps({"schema_version":1,"kind":"private-boundary-candidate-input","items":[item("до ааа ббб после","до аааббб после")]}),encoding='utf-8')
            args=['--input',str(src),'--out',str(out)]
            self.assertEqual(bc.main(args),0);saved=out.read_bytes()
            self.assertEqual(bc.main(args),2);self.assertEqual(out.read_bytes(),saved)


if __name__=='__main__':unittest.main()
