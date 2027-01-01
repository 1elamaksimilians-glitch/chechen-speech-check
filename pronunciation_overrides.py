#!/usr/bin/env python3
"""Local, exact-context pronunciation input overrides for experimental previews.

The canonical display text never changes. A different synthesis input is produced
only from an explicitly enabled, human/operator-approved rule for the current
model revision. This module has no networking, model evaluation or training.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re
import sys
import unicodedata

from validation import MAX_TEXT, validate_span


MAX_RULES = 1000
MAX_RULE_FILE = 1024 * 1024
MAX_PHRASE = 512
MAX_CONTEXT = 1024
MAX_MATCHES = 200
ID_PATTERN = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,95}\Z")
SHA256 = re.compile(r"[0-9a-f]{64}\Z")
FILE_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,255}\Z")
STATUSES = frozenset({"candidate", "approved_for_exact_preview", "disabled"})
JOINERS = frozenset({
    "'", "\u2019", "\u02bc", "-", "\u2010", "\u2011",
})
DOMAIN_PATTERN = re.compile(
    r"(?iu)(?:[a-z0-9\u0400-\u052f-]+\.)+[a-z\u0400-\u052f]{2,63}(?=[/?#:]|$)"
)


def _valid_digest(value):
    return isinstance(value, str) and SHA256.fullmatch(value) is not None


def _valid_id(value):
    return isinstance(value, str) and ID_PATTERN.fullmatch(value) is not None


def _text(value, limit, *, nonblank=True):
    return (
        isinstance(value, str) and len(value) <= limit and
        (bool(value.strip()) if nonblank else True) and
        all(unicodedata.category(c)[0] != "C" or c in "\t\r\n" for c in value)
    )


def _wordchar(c):
    return unicodedata.category(c)[0] in "LMN" or c == "|" or unicodedata.category(c) == "Pc"


def _phrase(value):
    """One or more full lexical tokens, with literal spaces/tabs between them.

    No punctuation or leading/trailing whitespace is changed by a rule.
    Internal spaces/tabs can deliberately differ (for example word joining).
    """
    if not _text(value, MAX_PHRASE) or value[0] in " \t" or value[-1] in " \t":
        return False
    if any(unicodedata.category(c)[0] not in "LMN" and c not in " \t" for c in value):
        return False
    words = re.split(r"[ \t]+", value)
    return all(
        word and unicodedata.category(word[0])[0] != "M" and
        any(unicodedata.category(c)[0] == "L" for c in word)
        for word in words
    )


def _cuts_word(text, position):
    """Whether an interior codepoint boundary is within a lexical token."""
    if not 0 < position < len(text):
        return False
    left, right = text[position - 1], text[position]
    if _wordchar(left) and _wordchar(right):
        return True
    # Apostrophes and ordinary hyphens between letters cannot delimit a partial
    # target. Outside a lexical token they may still be punctuation.
    if left in JOINERS and position >= 2 and _wordchar(text[position - 2]) and _wordchar(right):
        return True
    if right in JOINERS and position + 1 < len(text) and _wordchar(left) and _wordchar(text[position + 1]):
        return True
    return False


def _protected_positions(text):
    """Be conservative: never apply an input override inside URL/email/path tokens."""
    positions = set()
    for match in re.finditer(r"\S+", text):
        s = match.group()
        bare = s.strip("()[]{}<>.,;!?\"'\u00ab\u00bb")
        if (
            "://" in s or "@" in s or "\\" in s or "/" in s or
            bare.lower().startswith(("www.", "mailto:", "urn:", "tel:", "data:")) or
            DOMAIN_PATTERN.search(bare)
        ):
            positions.update(range(match.start(), match.end()))
    return positions


def _full_target(text, start, end):
    validate_span(text, start, end)
    if not _phrase(text[start:end]) or _cuts_word(text, start) or _cuts_word(text, end):
        raise ValueError("Target must be one or more complete lexical tokens.")
    protected = _protected_positions(text)
    if any(i in protected for i in range(start, end)):
        raise ValueError("Target must not be part of a URL, email or path-like token.")
    return start, end


def model_revision_digest(model_files):
    """Pin an exact local model/tokenizer file snapshot (not its authenticity).

    Accept the existing adapter snapshot mapping filename -> size/sha256. A
    model revision is meaningful only if the caller actually verified those
    local bytes; a user-supplied digest is not a substitute for that check.
    """
    if not isinstance(model_files, dict) or not 1 <= len(model_files) <= 64:
        raise ValueError("Invalid model file snapshot.")
    for name, info in model_files.items():
        if (not isinstance(name, str) or not FILE_NAME.fullmatch(name) or
                not isinstance(info, dict) or set(info) != {"size", "sha256"} or
                type(info["size"]) is not int or info["size"] < 1 or
                not _valid_digest(info["sha256"])):
            raise ValueError("Invalid model file snapshot entry.")
    payload = json.dumps(model_files, sort_keys=True, separators=(",", ":"), ensure_ascii=True,
                         allow_nan=False).encode("ascii")
    return hashlib.sha256(b"csc-model-revision-v1\0" + payload).hexdigest()


def validate_rules(document):
    """Return a fresh validated document; no statuses are inferred from votes."""
    if (not isinstance(document, dict) or set(document) != {"schema_version", "rules"} or
            type(document["schema_version"]) is not int or document["schema_version"] != 1 or
            not isinstance(document["rules"], list) or len(document["rules"]) > MAX_RULES):
        raise ValueError("Expected schema_version 1 and at most 1000 override rules.")
    seen, clean = set(), []
    for index, row in enumerate(document["rules"], 1):
        try:
            if not isinstance(row, dict) or set(row) != {
                "id", "target", "replacement", "status", "provenance", "scope",
            }:
                raise ValueError("Invalid or unknown override fields.")
            uid = row["id"]
            if not _valid_id(uid) or uid.casefold() in seen:
                raise ValueError("Invalid or duplicate rule ID.")
            target, replacement = row["target"], row["replacement"]
            if not _phrase(target) or not _phrase(replacement) or target == replacement:
                raise ValueError("Target and distinct replacement must be complete lexical phrases.")
            status = row["status"]
            if not isinstance(status, str) or status not in STATUSES:
                raise ValueError("Invalid override status.")
            provenance = row["provenance"]
            if (not isinstance(provenance, dict) or set(provenance) != {"id", "study", "model_revision"} or
                    not _valid_id(provenance["id"]) or not _valid_digest(provenance["study"]) or
                    not _valid_digest(provenance["model_revision"])):
                raise ValueError("Require opaque provenance ID, study digest and model revision digest.")
            scope = row["scope"]
            if not isinstance(scope, dict):
                raise ValueError("Require an explicit literal scope.")
            if set(scope) == {"exact_text", "target_start", "target_end"}:
                exact, lo, hi = scope["exact_text"], scope["target_start"], scope["target_end"]
                if not _text(exact, MAX_TEXT):
                    raise ValueError("Invalid exact scope text.")
                _full_target(exact, lo, hi)
                if exact[lo:hi] != target:
                    raise ValueError("Exact scope offsets must select the literal target.")
                clean_scope = dict(scope)
            elif set(scope) <= {"left_context", "right_context"}:
                left, right = scope.get("left_context", ""), scope.get("right_context", "")
                if (not _text(left, MAX_CONTEXT, nonblank=False) or
                        not _text(right, MAX_CONTEXT, nonblank=False) or
                        not (left.strip() or right.strip())):
                    raise ValueError("At least one exact non-whitespace adjacent context is required.")
                # Context must reach the target without splitting the target token.
                # Punctuation or whitespace may make a genuine boundary.
                joined = left + target + right
                if _cuts_word(joined, len(left)) or _cuts_word(joined, len(left) + len(target)):
                    raise ValueError("Context is not separated from complete target tokens.")
                clean_scope = {"left_context": left, "right_context": right}
            else:
                raise ValueError("Use exact text with offsets, or literal neighboring context.")
            seen.add(uid.casefold())
            clean.append({"id": uid, "target": target, "replacement": replacement,
                          "status": status, "provenance": dict(provenance), "scope": clean_scope})
        except (ValueError, TypeError) as exc:
            raise ValueError(f"Override rule {index}: {exc}") from None
    return {"schema_version": 1, "rules": clean}


def _unique_pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate JSON key in override file.")
        result[key] = value
    return result


def _bad_constant(value):
    raise ValueError("Invalid numeric constant in override JSON.")


def _read_bounded(path, maximum):
    with Path(path).open("rb") as source:
        data = source.read(maximum + 1)
    if len(data) > maximum:
        raise ValueError("Input file exceeds its size limit.")
    return data


def load_rules(path):
    """Read a private UTF-8 JSON rule file with strict shape and size limits."""
    try:
        data = json.loads(_read_bounded(path, MAX_RULE_FILE).decode("utf-8-sig"),
                          object_pairs_hook=_unique_pairs, parse_constant=_bad_constant)
    except (UnicodeError, json.JSONDecodeError, RecursionError):
        raise ValueError("Invalid override JSON.") from None
    return validate_rules(data)


def _matching_spans(text, rule, protected):
    scope, target = rule["scope"], rule["target"]
    if "exact_text" in scope:
        if text == scope["exact_text"]:
            # The exact validated text already passed boundary and protection checks.
            yield scope["target_start"], scope["target_end"]
        return
    left, right = scope["left_context"], scope["right_context"]
    start = 0
    while True:
        lo = text.find(target, start)
        if lo < 0:
            return
        start = lo + 1
        hi = lo + len(target)
        if _cuts_word(text, lo) or _cuts_word(text, hi):
            continue
        if any(i in protected for i in range(lo, hi)):
            continue
        if not (text.endswith(left, 0, lo) and text.startswith(right, hi)):
            continue
        # A partial context token such as 'part ' cannot match the suffix of
        # 'counterpart '. Likewise avoid a truncated right context word.
        if _cuts_word(text, lo - len(left)) or _cuts_word(text, hi + len(right)):
            continue
        yield lo, hi


def apply_overrides(text, document, *, model_revision, enabled=False, rule_ids=None):
    """Return unchanged display text and a separate, exact-preview input.

    Reject any selected approved-rule overlap as one atomic error before
    rendering. If disabled, unmatched, unapproved or wrong model revision,
    synthesis input is exactly the original. No recursive replacement, Unicode
    normalization, case folding, regex rules, or implicit approval.
    """
    if not _text(text, MAX_TEXT):
        raise ValueError("Invalid original display text (1..16000 valid codepoints).")
    if not _valid_digest(model_revision):
        raise ValueError("Require the current model revision digest.")
    if type(enabled) is not bool:
        raise ValueError("Enable must be an explicit Boolean.")
    rules = validate_rules(document)["rules"]
    if rule_ids is not None:
        if (not isinstance(rule_ids, (list, tuple)) or not rule_ids or len(rule_ids) > MAX_RULES or
                any(not _valid_id(i) for i in rule_ids) or len(set(rule_ids)) != len(rule_ids)):
            raise ValueError("Invalid or duplicate selected rule IDs.")
        selected_ids = set(rule_ids)
        if selected_ids - {r["id"] for r in rules}:
            raise ValueError("Unknown selected override rule ID.")
        rules = [r for r in rules if r["id"] in selected_ids]
    eligible = [
        r for r in rules if r["status"] == "approved_for_exact_preview" and
        r["provenance"]["model_revision"] == model_revision
    ]
    intended = []
    if enabled and eligible:
        protected = _protected_positions(text)
        for rule in eligible:
            for lo, hi in _matching_spans(text, rule, protected):
                intended.append((lo, hi, rule))
                if len(intended) > MAX_MATCHES:
                    raise ValueError("Too many exact override matches.")
        intended.sort(key=lambda hit: (hit[0], hit[1], hit[2]["id"]))
        for previous, current in zip(intended, intended[1:]):
            if current[0] < previous[1]:
                raise ValueError("Conflicting or overlapping exact overrides; refuse preview.")
    chunks, applied, cursor, changed = [], [], 0, 0
    for lo, hi, rule in intended:
        unchanged = text[cursor:lo]
        replacement = rule["replacement"]
        chunks.extend((unchanged, replacement))
        new_start = changed + len(unchanged)
        new_end = new_start + len(replacement)
        provenance = rule["provenance"]
        applied.append({
            "rule_id": rule["id"], "provenance_id": provenance["id"],
            "study": provenance["study"], "model_revision": provenance["model_revision"],
            "start": lo, "end": hi, "synthesis_start": new_start, "synthesis_end": new_end,
        })
        changed = new_end
        cursor = hi
    chunks.append(text[cursor:])
    synthesis = "".join(chunks)
    if len(synthesis) > MAX_TEXT:
        raise ValueError("Synthesis input exceeds its size limit.")
    audit = {
        "schema_version": 1,
        "status": "off" if not enabled else "applied" if applied else "no_match",
        "model_revision": model_revision,
        "selected_rule_count": len(rules),
        "eligible_rule_count": len(eligible),
        "display_codepoints": len(text),
        "synthesis_codepoints": len(synthesis),
        "display_text_unchanged": True,
        "applied": [dict(change) for change in applied],
        "scope": "local_exact_preview_only",
        "linguistic_quality_verified": False,
        "model_weights_changed": False,
    }
    return {"display_text": text, "synthesis_text": synthesis, "applied": applied, "audit": audit}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--text")
    source.add_argument("--text-file", help="Private UTF-8 display text")
    parser.add_argument("--rules", required=True, help="Local private override rules JSON")
    parser.add_argument("--model-revision", required=True, help="Verified local model snapshot digest")
    parser.add_argument("--enable-exact-preview", action="store_true")
    parser.add_argument("--rule-id", action="append", help="Limit preview to selected rule(s)")
    parser.add_argument("--audit-only", action="store_true", help="Omit the literal display and synthesis text")
    args = parser.parse_args(argv)
    try:
        text = (args.text if args.text_file is None else
                _read_bounded(args.text_file, MAX_TEXT * 4 + 3).decode("utf-8-sig"))
        result = apply_overrides(text, load_rules(args.rules), model_revision=args.model_revision,
                                 enabled=args.enable_exact_preview, rule_ids=args.rule_id)
        value = result["audit"] if args.audit_only else result
        encoded = json.dumps(value, ensure_ascii=False, indent=2)
        try:
            print(encoded)
        except UnicodeEncodeError:
            print(json.dumps(value, ensure_ascii=True, indent=2))
    except (OSError, ValueError, UnicodeError) as exc:
        # CLI output is local, but still never repeat a supplied rule, path/text
        # or file content in validation errors.
        detail = "Unable to read valid local input files." if isinstance(exc, (OSError, UnicodeError)) else str(exc)
        parser.exit(2, f"speech-check exact preview: {detail}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
