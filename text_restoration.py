"""Conservative local text-only punctuation suggestions; never a transcript or grammar correction."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import sys

# Lexical tokens are kept byte-for-byte; never alter case, words or spaces.
WORD = re.compile(r"\w+(?:[-‐‑'’]\w+)*", re.UNICODE)
MARKS = frozenset({",", ".", "!", "?", ":", ";", "...", "…"})
GROUP = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,62}\Z")
MAX_BYTES = 16 * 1024 * 1024
ROOT = Path(__file__).resolve().parent


def _read(path: Path) -> bytes:
    if not path.is_file() or path.stat().st_size > MAX_BYTES:
        raise ValueError("Missing or oversized local input.")
    return path.read_bytes()


def _safe_doc(base: Path, name: str) -> Path:
    if not isinstance(name, str) or "\\" in name or ":" in name:
        raise ValueError("Book text must use a relative portable path.")
    p = PurePosixPath(name)
    if p.is_absolute() or not p.parts or ".." in p.parts:
        raise ValueError("Book text must remain inside the manifest folder.")
    target = (base / p).resolve()
    if not target.is_relative_to(base.resolve()):
        raise ValueError("Book text escapes the manifest folder.")
    return target


def load_books(manifest: Path) -> dict[str, str]:
    """Explicit private authorization attestation + exact source files; nothing persisted."""
    doc = json.loads(_read(manifest).decode("utf-8-sig"))
    if not isinstance(doc, dict) or doc.get("schema_version") != 1 or doc.get("kind") != "private-punctuation-books" or not isinstance(doc.get("books"), list):
        raise ValueError("Expected private-punctuation-books schema v1.")
    books, seen = {}, set()
    for row in doc["books"]:
        if not isinstance(row, dict) or row.get("private_text_asr") is not True:
            raise ValueError("Every book requires explicit private text-ASR authorization.")
        group = row.get("source_group")
        if not isinstance(group, str) or not GROUP.fullmatch(group) or group in books:
            raise ValueError("Use one unique opaque source_group per whole book.")
        raw = _read(_safe_doc(manifest.parent, row.get("text")))
        digest = hashlib.sha256(raw).hexdigest()
        if digest != row.get("sha256") or digest in seen:
            raise ValueError("Text digest mismatch or duplicate source text.")
        text = raw.decode("utf-8-sig")
        if not WORD.search(text):
            raise ValueError("Book has no lexical tokens.")
        books[group] = text
        seen.add(digest)
    if not books:
        raise ValueError("No authorized whole books.")
    return books


def _word(s: str) -> bool:
    return any(c.isalpha() for c in s) and all(c.isalpha() or c in "-‐‑'’" for c in s)


def _bounds(text: str):
    """Yield only internal boundaries. Quotes, dashes, numbers, unusual punctuation are excluded."""
    matches = list(WORD.finditer(text))
    for i, (left, right) in enumerate(zip(matches, matches[1:])):
        if not _word(left.group()) or not _word(right.group()):
            continue
        gap = text[left.end():right.start()]
        mark = gap.strip()
        if not gap or (mark and mark not in MARKS):
            continue
        # A punctuation mark without surrounding space is more likely part of an
        # abbreviation, URL, decimal, or non-sentence tokenization. Abstain.
        if mark and not any(c.isspace() for c in gap):
            continue
        # Adjacent structural symbols also make text/URL/quote boundaries ambiguous.
        # Allow usual punctuation at the preceding/following edge of neighbour words.
        pre = text[left.start()-1:left.start()] if left.start() else ""
        post = text[right.end():right.end()+1]
        if pre and not (pre.isspace() or pre in ",.!?:;…"):
            continue
        if post and not (post.isspace() or post in ",.!?:;…"):
            continue
        left_context = tuple(x.group().casefold() for x in matches[max(0, i-1):i+1])
        right_context = tuple(x.group().casefold() for x in matches[i+1:i+3])
        # Prefer specific paired context, back off to two adjacent words only.
        keys = (left_context + ("<B>",) + right_context,
                (left.group().casefold(), "<B>", right.group().casefold()))
        yield left.end(), gap, mark, tuple(dict.fromkeys(keys))


class Baseline:
    """Ephemeral counts; no persistent model or training text export."""
    def __init__(self, min_examples: int = 3, min_sources: int = 2, min_confidence: float = .85):
        if type(min_examples) is not int or min_examples < 1 or type(min_sources) is not int or min_sources < 1 or not 0.5 < min_confidence <= 1:
            raise ValueError("Invalid cautious thresholds.")
        self.min_examples = min_examples
        self.min_sources = min_sources
        self.min_confidence = min_confidence
        self.counts = defaultdict(Counter)
        self.support = defaultdict(lambda: defaultdict(set))

    def fit(self, books: dict[str, str]):
        self.counts.clear()
        self.support.clear()
        for group, text in books.items():
            for _, _, mark, keys in _bounds(text):
                for key in keys:
                    self.counts[key][mark] += 1
                    self.support[key][mark].add(group)
        return self

    def decide(self, keys):
        for rank, key in enumerate(keys):
            counts = self.counts.get(key)
            if not counts:
                continue
            total = sum(counts.values())
            mark, n = counts.most_common(1)[0]
            sources = len(self.support[key][mark])
            if n < self.min_examples or sources < self.min_sources or n / total < self.min_confidence:
                continue
            # A confident absence is evidence, not a reason to use a weaker rule.
            return mark, {"examples": n, "observations": total, "source_count": sources,
                          "confidence": round(n/total, 6), "context_level": rank}
        return "", None

    def suggest(self, text: str) -> dict:
        additions = []
        for pos, gap, mark, keys in _bounds(text):
            if mark or not gap.isspace():
                continue
            guess, evidence = self.decide(keys)
            if guess and evidence is not None:
                additions.append({"offset": pos, "insert": guess, "evidence": evidence})
        candidate = text
        for edit in reversed(additions):
            pos = edit["offset"]
            candidate = candidate[:pos] + edit["insert"] + candidate[pos:]
        if WORD.findall(candidate) != WORD.findall(text):
            raise RuntimeError("Lexical preservation assertion failed.")
        return {"schema_version": 1, "kind": "unverified-punctuation-candidate", "original": text,
                "candidate": candidate, "edits": additions, "needs_human_review": True,
                "lexical_changes": 0, "case_changes": 0,
                "note": "Text-only punctuation candidate, not an acoustic transcript or verified spelling/grammar."}


def _scores(truth: Counter, proposed: Counter, right: Counter, boundaries: int):
    def ratio(a, b): return a/b if b else None
    def one(gold, pred, tp):
        precision, recall = ratio(tp, pred), ratio(tp, gold)
        return {"gold": gold, "predicted": pred, "correct": tp, "false_insertions_or_wrong_mark": pred-tp,
                "missed_or_wrong_mark": gold-tp, "precision":precision, "recall":recall,"f1":ratio(2*tp, pred+gold)}
    return {"eligible_boundaries": boundaries, **one(sum(truth.values()),sum(proposed.values()),sum(right.values())),
            "per_mark": {m:one(truth[m],proposed[m],right[m]) for m in sorted(MARKS)}}


def evaluate(books: dict[str,str], **thresholds) -> dict:
    """Leave one whole source out; evaluate marks on *oracle lexical text*, not ASR speech."""
    if len(books) < 3:
        raise ValueError("At least 3 independently grouped whole books required for holdout.")
    totals = [Counter() for _ in range(3)]
    boundaries = 0
    folds = []
    for heldout, test in books.items():
        others = {g:t for g,t in books.items() if g != heldout}
        model = Baseline(**thresholds).fit(others)
        gold,pred,correct = Counter(),Counter(),Counter()
        n=0
        for _, _, mark, keys in _bounds(test):
            guess,_ = model.decide(keys)
            n += 1
            if mark: gold[mark]+=1
            if guess: pred[guess]+=1
            if mark and mark==guess: correct[mark]+=1
        for agg,local in zip(totals,(gold,pred,correct)): agg.update(local)
        boundaries+=n
        # No source paths/identifiers, words or learned n-grams in report.
        folds.append({"training_books":len(others),"heldout_books":1, **_scores(gold,pred,correct,n)})
    return {"schema_version":1,"kind":"punctuation-whole-book-holdout","books":len(books),
            "evaluation":"Oracle word boundaries; already-correct lexical text. Speech WER, capitalization, full punctuation, grammar and spelling not evaluated.",
            "baseline_no_insertions":{"predicted":0,"correct":0,"recall":0.0 if sum(totals[0].values()) else None},
            "thresholds":dict(min_examples=thresholds.get("min_examples",3),min_sources=thresholds.get("min_sources",2),min_confidence=thresholds.get("min_confidence",.85)),
            **_scores(*totals,boundaries), "folds":folds}


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest="action",required=True)
    for name in ("evaluate","suggest"):
        sp=sub.add_parser(name); sp.add_argument("--books",required=True,type=Path)
        if name=="suggest":
            sp.add_argument("--input",required=True,type=Path)
            sp.add_argument("--out",required=True,type=Path)
    args=p.parse_args(argv)
    try:
        books=load_books(args.books)
        if args.action=="evaluate":
            print(json.dumps(evaluate(books),ensure_ascii=False,indent=2)); return 0
        out=args.out.resolve()
        if out.is_relative_to(ROOT) or out.suffix.lower()!=".json":
            raise ValueError("Write a new private JSON outside the application repository.")
        text=_read(args.input).decode("utf-8-sig")
        report=Baseline().fit(books).suggest(text)
        with out.open("x",encoding="utf-8",newline="\n") as f:
            json.dump(report,f,ensure_ascii=False,indent=2);f.write("\n")
        print("Private unverified candidate created; original words unchanged. Review required.")
        return 0
    except (OSError,ValueError,TypeError,KeyError,UnicodeError,RuntimeError) as e:
        print(f"Text restoration refused: {type(e).__name__}. Check local paths, digests and schema.",file=sys.stderr)
        return 2


if __name__=="__main__":
    raise SystemExit(main())
