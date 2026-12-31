#!/usr/bin/env python3
"""Inspect Chechen input and propose reversible, local text-only experiments.

This is not a phonemizer, pronunciation validator, inference engine or trainer.
It never changes the source text or audio and never invokes a speech model.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import re
import sys
import unicodedata


MAX_TEXT = 16000
MAX_RULES = 1000
MAX_RULE_FILE = 1024 * 1024
PALOCHKA = "\u04cf"
PALOCHKA_CAPITAL = "\u04c0"
LOOKALIKES = frozenset("IiLl|\u0131\u0406\u0456\u0399\u03b9\u04cf\u04c0")
# A Cyrillic token can contain the real lower/upper palochka; other lookalikes
# are deliberately not counted as ordinary Cyrillic letters.
SUSPECTS = LOOKALIKES - {PALOCHKA, PALOCHKA_CAPITAL}
SUGGEST_STATUSES = {"candidate", "approved", "owner_reviewed"}
STATUSES = SUGGEST_STATUSES | {"reference_only", "rejected"}
RULE_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,95}\Z")
BARE_DOMAIN = re.compile(r"(?iu)(?:[a-z0-9\u0400-\u052f-]+\.)+[a-z\u0400-\u052f]{2,63}(?=[/?#:]|$)")


def _letter(c):
    return unicodedata.category(c).startswith("L")


def _ordinary_cyrillic(c):
    return (_letter(c) and c not in LOOKALIKES and
            "CYRILLIC" in unicodedata.name(c, ""))


def _wordchar(c):
    return unicodedata.category(c)[0] in "LMN" or c == "|"


def _words(text):
    start = None
    for index, c in enumerate(text):
        if _wordchar(c):
            if start is None:
                start = index
        elif start is not None:
            yield start, index, text[start:index]
            start = None
    if start is not None:
        yield start, len(text), text[start:]


def _protected_positions(text):
    """Conservative whitespace-chunk protection of URLs, email/path-like text.

    The caller wants contextual Chechen prose suggestions, not changes to
    identifiers. It is preferable to leave a suspicious token alone.
    """
    protected = set()
    for match in re.finditer(r"\S+", text):
        s = match.group()
        bare = s.strip("()[]{}<>.,;!?\"'\u00ab\u00bb")
        if ("://" in s or "@" in s or "\\" in s or "/" in s or
                bare.lower().startswith(("www.", "mailto:", "urn:", "tel:", "data:")) or
                BARE_DOMAIN.search(bare)):
            protected.update(range(match.start(), match.end()))
    return protected


def _warning(kind, start, end, reason):
    return dict(kind=kind, start=start, end=end, explanation=reason)


def _change(kind, start, old, new, reason):
    return dict(kind=kind, start=start, end=start + len(old), original=old,
                replacement=new, explanation=reason)


def _inspect_normalization(text, protected):
    changes, warnings = [], []
    for start, end, word in _words(text):
        has_cyr = any(_ordinary_cyrillic(c) for c in word)
        if any(i in protected for i in range(start, end)):
            if has_cyr and any(c in "1" + PALOCHKA_CAPITAL or c in SUSPECTS for c in word):
                warnings.append(_warning("protected_token", start, end,
                                         "URL/email/path-like token left unchanged."))
            continue

        # A standalone 1 may be a numeral or a notation choice. Never change it.
        if word == "1":
            warnings.append(_warning("ambiguous_digit_one", start, end,
                                     "Standalone 1 may be a number; no substitute proposed."))
            continue
        if not has_cyr:
            continue

        pure = all(_ordinary_cyrillic(c) or c in (PALOCHKA, PALOCHKA_CAPITAL, "1")
                   or unicodedata.category(c).startswith("M") for c in word)
        if not pure:
            if any(_letter(c) and not _ordinary_cyrillic(c)
                   and c not in (PALOCHKA, PALOCHKA_CAPITAL) for c in word) or "|" in word:
                warnings.append(_warning("mixed_script_or_lookalike", start, end,
                                         "Possible Latin/Greek/Cyrillic lookalike; verify manually."))
            if "1" in word or PALOCHKA_CAPITAL in word:
                warnings.append(_warning("ambiguous_palochka", start, end,
                                         "Mixed letters or digits; do not normalize automatically."))
        else:
            for k, c in enumerate(word):
                left = k > 0 and _ordinary_cyrillic(word[k - 1])
                right = k + 1 < len(word) and _ordinary_cyrillic(word[k + 1])
                if c == "1":
                    # One digit, completely internal, bounded by ordinary
                    # Cyrillic letters. "1год", "слово1", "2021..." and
                    # combinations like "а11б" are left for the reviewer.
                    if (word.count("1") == 1 and left and right and
                            any(ch.islower() for ch in word if _ordinary_cyrillic(ch))):
                        changes.append(_change("internal_digit_palochka", start + k, c, PALOCHKA,
                                               "Single internal 1 between Cyrillic letters in an otherwise Cyrillic token."))
                    else:
                        warnings.append(_warning("ambiguous_digit_one", start + k, start + k + 1,
                                                 "Edge, repeated, or all-capitals digit: may be numeral, identifier, or notation; verify manually."))
                elif c == PALOCHKA_CAPITAL:
                    if (left or right) and "1" not in word:
                        changes.append(_change("capital_palochka", start + k, c, PALOCHKA,
                                               "Actual Cyrillic capital palochka next to a Cyrillic letter; lowercase input candidate."))
                    else:
                        warnings.append(_warning("ambiguous_palochka", start + k, start + k + 1,
                                                 "Mixed notation or unclear palochka context; left unchanged."))
        # Do not infer ordinary title case or all capitals to be stress markup.
        if (any(c.islower() for c in word) and
                any(c.isupper() and c != PALOCHKA_CAPITAL for c in word[1:])):
            warnings.append(_warning("possible_internal_capital_markup", start, end,
                                     "Internal capital could be intended markup. Case alone does not reliably control TTS stress."))

    # Each allowed substitution is a codepoint-for-codepoint candidate, not an
    # instruction to overwrite a manuscript or a vocabulary.
    editable = list(text)
    for change in changes:
        editable[change["start"]:change["end"]] = list(change["replacement"])
    return "".join(editable), changes, warnings


def _pairs(xs):
    obj = {}
    for key, value in xs:
        if key in obj:
            raise ValueError(f"duplicate JSON key {key!r}")
        obj[key] = value
    return obj


def load_rules(path):
    path = Path(path)
    if path.stat().st_size > MAX_RULE_FILE:
        raise ValueError("rule file must be at most 1 MiB")
    return validate_rules(json.loads(path.read_text(encoding="utf-8-sig"), object_pairs_hook=_pairs))


def _rule_word(s):
    return (isinstance(s, str) and 1 <= len(s) <= 256 and
            all(_wordchar(c) and c != "|" for c in s) and any(_letter(c) for c in s))


def validate_rules(doc):
    """Validate an explicit list of contextual exact-token candidate rules."""
    if (not isinstance(doc, dict) or set(doc) != {"schema_version", "rules"} or
            type(doc.get("schema_version")) is not int or doc["schema_version"] != 1 or
            not isinstance(doc.get("rules"), list) or len(doc["rules"]) > MAX_RULES):
        raise ValueError("expected schema_version 1 and at most 1000 rules")
    required = {"id", "target", "replacement", "status", "provenance"}
    allowed = required | {"left_context", "right_context"}
    ids, rules = set(), []
    for idx, row in enumerate(doc["rules"], 1):
        try:
            if (not isinstance(row, dict) or not required <= set(row) <= allowed):
                raise ValueError("invalid or unknown rule fields")
            uid = row["id"]
            if not isinstance(uid, str) or not RULE_ID.fullmatch(uid) or uid in ids:
                raise ValueError("invalid or duplicate rule id")
            if not _rule_word(row["target"]) or not _rule_word(row["replacement"]):
                raise ValueError("target and replacement must be nonempty individual word tokens")
            if row["target"] == row["replacement"]:
                raise ValueError("replacement must differ from target")
            left, right = row.get("left_context", ""), row.get("right_context", "")
            if any(not isinstance(s, str) or len(s) > 1024 or
                   any(unicodedata.category(c).startswith("C") and c not in "\t\n\r" for c in s)
                   for s in (left, right)):
                raise ValueError("invalid literal context")
            if not (left.strip() or right.strip()):
                raise ValueError("one exact non-whitespace adjacent context is required")
            status = row["status"]
            if not isinstance(status, str) or status not in STATUSES:
                raise ValueError("invalid status")
            provenance = row["provenance"]
            if not isinstance(provenance, str) or not provenance.strip() or len(provenance) > 1000:
                raise ValueError("a provenance description is required")
            ids.add(uid)
            rules.append({**row, "left_context": left, "right_context": right})
        except ValueError as exc:
            raise ValueError(f"rule {idx}: {exc}") from None
    return rules


def _rule_candidates(text, protected, rules, target_span):
    result = []
    eligible = {}
    for rule in rules:
        if rule["status"] in SUGGEST_STATUSES:
            eligible.setdefault(rule["target"], []).append(rule)
    for start, end, word in _words(text):
        if target_span is not None and (start, end) != target_span:
            continue
        if any(i in protected for i in range(start, end)):
            continue
        matched = []
        for rule in eligible.get(word, ()):
            left, right = rule["left_context"], rule["right_context"]
            if not (text[:start].endswith(left) and text[end:].startswith(right)):
                continue
            # A context such as "word " must not accidentally match the
            # trailing letters of "someword ". The same guard holds to the right.
            outer_left, outer_right = start - len(left), end + len(right)
            if (left and _wordchar(left[0]) and outer_left > 0 and
                    _wordchar(text[outer_left - 1])):
                continue
            if (right and _wordchar(right[-1]) and outer_right < len(text) and
                    _wordchar(text[outer_right])):
                continue
            matched.append(rule)
        if not matched:
            continue
        replacements = {r["replacement"] for r in matched}
        if len(replacements) != 1:
            raise ValueError(f"conflicting contextual replacements at Unicode span [{start}:{end}); refuse to choose")
        replacement = matched[0]["replacement"]
        result.append(dict(
            start=start, end=end, target=word, replacement=replacement,
            supporting_rules=[{k: r[k] for k in ("id", "status", "provenance")} for r in matched],
            candidate_text=text[:start] + replacement + text[end:],
            explanation="Literal token and adjacent context matched. Only this span is replaced in a separate candidate; status is supplied by the rule author, not independently verified."))
        if len(result) > 200:
            raise ValueError("too many rule matches; select one exact target span")
    return result


def _punctuation(text, protected, plan_commas):
    commas = []
    for idx, c in enumerate(text):
        if c != ",":
            continue
        reason = "Candidate phrase boundary. Confirm the intended pause by listening; a raw tokenizer may omit punctuation."
        candidate = True
        if idx in protected or (idx > 0 and idx + 1 < len(text) and
                                text[idx - 1].isdigit() and text[idx + 1].isdigit()):
            reason = "Numeric or protected punctuation; do not treat as a pause marker."
            candidate = False
        elif not text[:idx].strip() or not text[idx + 1:].strip():
            reason = "Edge comma, no two surrounding clauses; not a boundary experiment."
            candidate = False
        commas.append(dict(index=idx, suitable_for_boundary_review=candidate, explanation=reason))
    out = dict(commas=commas, input_punctuation_preserved=True,
               warning="Uppercase stress markup and comma placement do not guarantee an audible change in the raw MMS tokenizer/model. Verify token IDs and paired audio.")
    if plan_commas:
        out["boundary_experiment"] = dict(
            proposed_only=True,
            candidate_comma_indices=[c["index"] for c in commas if c["suitable_for_boundary_review"]],
            baseline="Synthesize continuous unchanged text with the same model, preprocessing, seed and rendering settings.",
            candidate="Later test only insertion of a pause at an independently verified natural audio boundary without resynthesizing clauses.",
            caution="A separate-clause synthesis comparison changes both context and timing. It is a different experiment; this command creates no audio or timing changes.")
    return out


def inspect(text, rules_document=None, target_span=None, plan_commas=False):
    """Return original text, separate reversible candidates, and limitations."""
    if not isinstance(text, str) or not 1 <= len(text) <= MAX_TEXT:
        raise ValueError("text must contain 1..16000 Unicode codepoints")
    if target_span is not None:
        if (not isinstance(target_span, (tuple, list)) or len(target_span) != 2 or
                any(type(x) is not int for x in target_span) or
                not 0 <= target_span[0] < target_span[1] <= len(text) or
                not any((s, e) == tuple(target_span) for s, e, _ in _words(text))):
            raise ValueError("target span must exactly select one complete word token, using Unicode codepoint offsets")
        target_span = tuple(target_span)
    rules = validate_rules(rules_document) if rules_document is not None else []
    protected = _protected_positions(text)
    normalized, changes, warnings = _inspect_normalization(text, protected)
    scoped = _rule_candidates(text, protected, rules, target_span)
    return dict(
        schema_version=1,
        original=text,
        normalization_candidate=normalized,
        normalization_changed=bool(changes),
        normalization_changes=changes,
        warnings=warnings,
        rule_candidates=scoped,
        selected_target_span=list(target_span) if target_span is not None else None,
        punctuation=_punctuation(text, protected, plan_commas),
        limitations=[
            "Text-only suggestions. Nothing is written back, rendered as speech, evaluated or trained.",
            "Only conservative notation candidates and explicitly scoped literal rules are proposed. A candidate, including an approved rule reused in a new utterance, is not proof of correct pronunciation.",
            "Rule variants each modify one span of the original text; they are not combined with notation normalization or other rules."
        ])


def main(argv=None):
    cli = argparse.ArgumentParser(description=__doc__)
    source = cli.add_mutually_exclusive_group(required=True)
    source.add_argument("--text", help="Original Chechen prose (not modified)")
    source.add_argument("--text-file", help="Read original UTF-8 text file")
    cli.add_argument("--rules", help="Optional UTF-8 JSON with scoped candidate rules")
    cli.add_argument("--target-start", type=int, help="Optional Unicode codepoint start of selected token")
    cli.add_argument("--target-end", type=int, help="Optional Unicode codepoint end, exclusive")
    cli.add_argument("--plan-commas", action="store_true", help="Describe a future isolated pause experiment")
    args = cli.parse_args(argv)
    try:
        if (args.target_start is None) != (args.target_end is None):
            raise ValueError("provide both target offsets or neither")
        span = None if args.target_start is None else (args.target_start, args.target_end)
        if args.text_file is not None:
            path = Path(args.text_file)
            if path.stat().st_size > MAX_TEXT * 4 + 3:
                raise ValueError("text file is too large")
            text = path.read_bytes().decode("utf-8-sig")
        else:
            text = args.text
        doc = None
        if args.rules is not None:
            # Convert validated list back to the explicit schema for the
            # programmatic entrypoint; no implicit defaults are persisted.
            doc = dict(schema_version=1, rules=load_rules(args.rules))
        result = inspect(text, doc, span, args.plan_commas)
        encoded = json.dumps(result, ensure_ascii=False, indent=2)
        try:
            print(encoded)
        except UnicodeEncodeError:
            print(json.dumps(result, ensure_ascii=True, indent=2))
    except (OSError, ValueError, UnicodeError) as exc:
        cli.exit(2, f"speech-check pronunciation: {exc}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
