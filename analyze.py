"""Generate a descriptive A/B quality report from Chechen Speech Check ratings.

No audio recognition, networking, third-party packages, or automatic approvals.
A is the baseline; B is the candidate. A reviewer rates the highlighted span.
"""
from __future__ import annotations

import argparse
from collections import defaultdict
import json
import os
from pathlib import Path
import tempfile
import unicodedata
from validation import MAX_ITEMS, MAX_MANIFEST, validate_id, validate_span


LABELS = ("correct", "incorrect", "skip")
AXES = ("previous_word", "following_word", "punctuation_before", "punctuation_after")


def _object(pairs):
    out = {}
    for key, value in pairs:
        if key in out:
            raise ValueError(f"duplicate JSON key {key!r}")
        out[key] = value
    return out


def _invalid_constant(value):
    raise ValueError(f"{value} is not valid JSON")


def _load_json(raw, location):
    try:
        return json.loads(raw, object_pairs_hook=_object, parse_constant=_invalid_constant)
    except (ValueError, RecursionError) as error:
        raise ValueError(f"{location}: {error}") from None


def _string(row, key, location):
    value = row.get(key)
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{location}: {key} must be a non-empty string")
    return value


def _key(word):
    # Keep letters, accents and palochka distinctions; no phonetic guesses.
    return unicodedata.normalize("NFC", word.casefold())


def _wordchar(c):
    return unicodedata.category(c)[0] in "LMN"


def _neighbor(piece, before):
    # Inspect the nearest Unicode-letter/mark/number run. Punctuation next to
    # a boundary is kept separately; whitespace is not itself a punctuation bin.
    chars = reversed(piece) if before else iter(piece)
    between, token = [], []
    for c in chars:
        if _wordchar(c):
            token.append(c)
        elif token:
            break
        elif unicodedata.category(c).startswith("P"):
            between.append(c)
    if before:
        token.reverse()
        between.reverse()
    return _key("".join(token)), "".join(between)


def _span_issue(text, start, end):
    """Conservative Unicode boundary checks, not a linguistic tokenizer."""
    target = text[start:end]
    if unicodedata.category(target[0]).startswith("M"):
        return "Target starts with a combining mark."
    if end < len(text) and unicodedata.category(text[end]).startswith("M"):
        return "Target ends before a combining mark."
    if (start > 0 and _wordchar(text[start - 1]) and _wordchar(text[start])) or (
            end < len(text) and _wordchar(text[end - 1]) and _wordchar(text[end])):
        return "Target cuts through a visible letter/mark/number run."
    if not _wordchar(target[0]) or not _wordchar(target[-1]):
        return "Target begins or ends outside a visible word; verify the selected span."
    return None


def load_manifest(path, snapshot=None):
    data = _load_json(Path(path).read_text(encoding="utf-8-sig") if snapshot is None else snapshot.decode("utf-8-sig"), "manifest")
    if not isinstance(data, dict) or type(data.get("schema_version")) is not int or data["schema_version"] != 1:
        raise ValueError("manifest: expected schema_version 1")
    if not isinstance(data.get("items"), list) or not 1 <= len(data["items"]) <= MAX_ITEMS:
        raise ValueError(f"manifest: items must contain 1..{MAX_ITEMS} entries")
    return _catalog(data["items"])


def _catalog(rows, require_audio_paths=True):
    items = {}
    for index, row in enumerate(rows):
        loc = f"manifest.items[{index}]"
        if not isinstance(row, dict):
            raise ValueError(f"{loc}: expected an object")
        try:
            item_id = validate_id(row.get("id"))
        except ValueError as error:
            raise ValueError(f"{loc}: {error}") from None
        text = _string(row, "text", loc)
        if require_audio_paths:
            _string(row, "audio_a", loc)
            _string(row, "audio_b", loc)
        start, end = row.get("target_start"), row.get("target_end")
        try:
            # Legacy reports retain an explicit warning; new bound studies
            # are validated again by the server's stricter digest routine.
            validate_span(text, start, end, allow_split_combining=True)
        except ValueError as error:
            raise ValueError(f"{loc}: invalid Unicode code-point offsets/span: {error}") from None
        target = text[start:end]
        if item_id in items:
            raise ValueError(f"{loc}: duplicate id {item_id!r}")
        prev, pre = _neighbor(text[:start], before=True)
        nxt, post = _neighbor(text[end:], before=False)
        # Do not silently use the first word of the next sentence as a
        # lexical neighbor. A period in an abbreviation is conservatively
        # treated as a boundary too; this is a heuristic.
        if any(c in pre for c in ".?!…"):
            prev = ""
        if any(c in post for c in ".?!…"):
            nxt = ""
        warning = _span_issue(text, start, end)
        items[item_id] = dict(target=target, key=_key(target), previous_word=prev,
                              following_word=nxt, punctuation_before=pre, punctuation_after=post,
                              span_warning=warning)
    return items


def _parse_rows(rows, items):
    """Retain the latest appended revision of each (reviewer, item)."""
    latest, count = {}, 0
    fingerprints = set()
    for loc, row in rows:
        if not isinstance(row, dict):
            raise ValueError(f"{loc}: expected an object")
        reviewer = _string(row, "reviewer", loc)
        item = _string(row, "id", loc)
        if item not in items:
            raise ValueError(f"{loc}: unknown item {item!r}")
        _string(row, "timestamp", loc)
        study = row.get("study")
        if "study" in row and (not isinstance(study, str) or len(study) != 64
                               or any(c not in "0123456789abcdefABCDEF" for c in study)):
            raise ValueError(f"{loc}: study must be a SHA-256 hex fingerprint")
        fingerprints.add(study.lower() if study is not None else None)
        if len(fingerprints) > 1:
            raise ValueError(f"{loc}: mixed study fingerprints; compare one study at a time")
        for side in ("a", "b"):
            if row.get(side) not in LABELS:
                raise ValueError(f"{loc}: {side} must be correct, incorrect or skip")
        latest[reviewer, item] = row["a"], row["b"]
        count += 1
    return latest, count, next(iter(fingerprints), None)


def load_ratings(path, items):
    with Path(path).open(encoding="utf-8-sig") as file:
        return _parse_rows(((f"ratings line {n}", _load_json(line, f"ratings line {n}"))
                            for n, line in enumerate(file, 1) if line.strip()), items)


def _summary(rows):
    models = {k: dict.fromkeys(LABELS, 0) for k in ("a", "b")}
    pairs = dict(evaluable=0, b_improved=0, b_regressed=0, both_correct=0,
                 both_incorrect=0, excluded_with_skip=0,
                 a_only_skip=0, b_only_skip=0, both_skip=0)
    n = 0
    for _, _, a, b in rows:
        n += 1
        models["a"][a] += 1
        models["b"][b] += 1
        if "skip" in (a, b):
            pairs["excluded_with_skip"] += 1
            if a == b:
                pairs["both_skip"] += 1
            else:
                pairs["a_only_skip" if a == "skip" else "b_only_skip"] += 1
            continue
        pairs["evaluable"] += 1
        outcome = ("both_" + a) if a == b else ("b_improved" if b == "correct" else "b_regressed")
        pairs[outcome] += 1
    for model in models.values():
        den = model["correct"] + model["incorrect"]
        model.update(evaluable=den, correct_fraction=(model["correct"] / den if den else None),
                     skip_fraction=model["skip"] / n if n else None)
    den = pairs["evaluable"]
    a_correct = pairs["both_correct"] + pairs["b_regressed"]
    b_correct = pairs["both_correct"] + pairs["b_improved"]
    discordant = pairs["b_improved"] + pairs["b_regressed"]
    pairs.update(a_correct=a_correct, b_correct=b_correct,
                 a_correct_fraction=a_correct / den if den else None,
                 b_correct_fraction=b_correct / den if den else None,
                 net_delta=(b_correct - a_correct) / den if den else None,
                 discordant=discordant,
                 discordant_fraction=discordant / den if den else None)
    return dict(reviewed_pairs_including_skips=n, models=models, paired=pairs)


def _contexts(rows, items):
    """Descriptive counts by visible cues, with same-rater contrasts only."""
    result = {}
    rows = [row for row in rows if not items[row[1]]["span_warning"]]
    for axis in AXES:
        groups, evidence = defaultdict(list), defaultdict(lambda: {"correct": {}, "incorrect": {}})
        for row in rows:
            reviewer, item_id, a, b = row
            value = items[item_id][axis]
            groups[value].append(row)
            for side, label in (("a", a), ("b", b)):
                if label != "skip":
                    evidence[reviewer, side][label].setdefault(value, item_id)
        # One reproducible example per side. Different cue values imply
        # different items. Cross-rater-only verdict changes cannot count.
        signals = {s: {"comparison_eligible_reviewers": 0, "reviewers_with_contrast": 0,
                       "example": None} for s in ("a", "b")}
        for (_, side), labels in sorted(evidence.items()):
            yes, no = labels["correct"], labels["incorrect"]
            if len(yes.keys() | no.keys()) < 2:
                continue
            signals[side]["comparison_eligible_reviewers"] += 1
            if not yes or not no:
                continue
            # Find a pair of different contexts in O(number of cue values).
            y, n = min(yes), min(no)
            if y == n:
                if len(no) > 1:
                    n = min(k for k in no if k != y)
                elif len(yes) > 1:
                    y = min(k for k in yes if k != n)
                else:
                    continue
            signals[side]["reviewers_with_contrast"] += 1
            if signals[side]["example"] is None:
                signals[side]["example"] = {"correct_item": yes[y], "correct_cue": y,
                                            "incorrect_item": no[n], "incorrect_cue": n}
        result[axis] = {"bins": [{"cue": value, "distinct_items": len({r[1] for r in group}),
                                  **_summary(group)} for value, group in sorted(groups.items())],
                        "same_reviewer_contrast": signals}
    return result


def _item_disagreement(rows):
    out = {}
    for side, index in (("a", 2), ("b", 3)):
        verdicts = [row[index] for row in rows if row[index] != "skip"]
        out[side] = {"evaluable_reviewers": len(verdicts),
                     "disputed": len(verdicts) >= 2 and len(set(verdicts)) > 1}
    return out


def _review_queue(targets, ids_by_target, item_reports):
    """Prioritize observations for human follow-up, never synthesize corrections."""
    queue = []
    for target in targets:
        key = target["target_key"]
        ids = ids_by_target[key]
        item_rows = [item_reports[i] for i in ids]
        a_errors = sum(row["models"]["a"]["incorrect"] for row in item_rows)
        b_errors = sum(row["models"]["b"]["incorrect"] for row in item_rows)
        regressed = sum(row["paired"]["b_regressed"] for row in item_rows)
        improved = sum(row["paired"]["b_improved"] for row in item_rows)
        disputes = sum(any(d["disputed"] for d in row["reviewer_disagreement"].values())
                       for row in item_rows)
        valid_contrasts = sum(any(s["reviewers_with_contrast"] for s in axis["same_reviewer_contrast"].values())
                              for axis in target["context"].values())
        incomplete = sum(row["paired"]["evaluable"] == 0 for row in item_rows)
        partial = sum(bool(row["span_warning"]) for row in item_rows)
        error_items_b = sum(row["models"]["b"]["incorrect"] > 0 for row in item_rows)
        if not (a_errors or b_errors or disputes or incomplete or partial):
            continue
        reasons = []
        if regressed:
            reasons.append(f"{regressed} observed paired regression(s)")
        if b_errors:
            reasons.append(f"{b_errors} B error rating(s) on {error_items_b} item(s)")
        if disputes:
            reasons.append(f"{disputes} disputed item(s)")
        if valid_contrasts:
            reasons.append(f"same-reviewer contrast on {valid_contrasts} context axis/axes")
        if incomplete:
            reasons.append(f"{incomplete} item(s) without a complete binary pair")
        if partial:
            reasons.append(f"{partial} span warning(s); verify selection first")
        if improved and not b_errors:
            reasons.append(f"{improved} observed improvement(s); verify on new contexts")
        if a_errors and not improved and not b_errors:
            reasons.append(f"{a_errors} A error rating(s); incomplete comparison")
        # Show most useful items first, then stable ID.
        def priority(row):
            return (-row["paired"]["b_regressed"], -row["models"]["b"]["incorrect"],
                    -int(any(d["disputed"] for d in row["reviewer_disagreement"].values())),
                    -int(row["paired"]["evaluable"] == 0), -row["models"]["a"]["incorrect"], row["id"])
        entry = {"target_key": key, "reason": "; ".join(reasons) + ". Human follow-up only; no correction inferred.",
                 "item_ids": [row["id"] for row in sorted(item_rows, key=priority)],
                 "observed_errors_a": a_errors, "observed_errors_b": b_errors,
                 "distinct_items": len(ids), "reviewed_pairs": target["reviewed_pairs_including_skips"],
                 "contexts_with_observed_contrast": valid_contrasts,
                 "paired_regressions": regressed, "paired_improvements": improved,
                 "distinct_error_items_b": error_items_b, "disputed_items": disputes,
                 "incomplete_items": incomplete, "span_warning_items": partial}
        queue.append(entry)
    return sorted(queue, key=lambda x: (-x["paired_regressions"], -x["distinct_error_items_b"],
                                        -x["disputed_items"], -x["contexts_with_observed_contrast"],
                                        -x["incomplete_items"], -x["observed_errors_a"], x["target_key"]))


def build_report(items, latest, raw_count, study=None, binding_verified=False, known_reviewer_count=None):
    rows = [(reviewer, item, a, b) for (reviewer, item), (a, b) in sorted(latest.items())]
    by_item, by_target = defaultdict(list), defaultdict(list)
    for row in rows:
        by_item[row[1]].append(row)
        by_target[items[row[1]]["key"]].append(row)
    target_ids = defaultdict(list)
    for item_id, item in items.items():
        target_ids[item["key"]].append(item_id)

    item_reports = {}
    for item_id, item in sorted(items.items()):
        group = by_item.get(item_id, ())
        item_reports[item_id] = {"id": item_id, "target": item["target"],
                                 "span_warning": item["span_warning"],
                                 **_summary(group), "reviewer_disagreement": _item_disagreement(group)}
    disagreement = {}
    for side in ("a", "b"):
        eligible = [r for r in item_reports.values() if
                    r["reviewer_disagreement"][side]["evaluable_reviewers"] >= 2]
        disputed = [r["id"] for r in eligible if r["reviewer_disagreement"][side]["disputed"]]
        disagreement[side] = {"items_with_multiple_evaluable_reviewers": len(eligible),
                              "disputed_item_count": len(disputed), "disputed_item_ids": disputed}

    targets = []
    for target, ids in sorted(target_ids.items()):
        group = by_target[target]
        valid_ids = {item_id for item_id in ids if not items[item_id]["span_warning"]}
        targets.append({"target_key": target, "manifest_items": len(ids),
                        "rated_items": len({r[1] for r in group}), **_summary(group),
                        "context_eligible_items": len(valid_ids),
                        "context_excluded_items": len(ids) - len(valid_ids),
                        "context_excluded_reviewed_pairs": sum(r[1] not in valid_ids for r in group),
                        "context": _contexts(group, items)})
    records_reviewers = len({r[0] for r in rows})
    reviewer_count = records_reviewers if known_reviewer_count is None else max(records_reviewers, known_reviewer_count)
    any_binary = sum(row["models"]["a"]["evaluable"] + row["models"]["b"]["evaluable"] > 0
                     for row in item_reports.values())
    complete = sum(row["paired"]["evaluable"] > 0 for row in item_reports.values())
    span_warning_ids = [r["id"] for r in item_reports.values() if r["span_warning"]]
    return {
        "schema_version": 1,
        "study_fingerprint_reported_by_ratings": study,
        "dataset_binding": {"status": "verified" if binding_verified else "unverified",
                            "reason": ("Study digest recomputed or validated by the active server and agrees with ratings." if binding_verified else "No verified study fingerprint; IDs alone do not authenticate the study.")},
        "interpretation": {
            "unit": "One highlighted span, per reviewer identifier and item; not sentence accuracy or a verified unique person.",
            "versions": "A = baseline; B = candidate. Ratings here are unblinded. Keep this local report private by default; target words, neighboring cues and IDs can be sensitive.",
            "study": "Bound ratings are checked against the shared server digest (ordered item IDs, text, span offsets and WAV content). Legacy rows with no digest are unverified, never mixed with bound rows. This detects a study mismatch, not malicious tampering of the ratings log.",
            "aggregation": "Latest appended row wins, irrespective of timestamp. Each reviewer/item pair has equal weight; repeated ratings across reviewers or related sentences are not necessarily independent.",
            "missing": "Skip and unrated are not errors. Paired comparison excludes any pair containing skip. Empty denominators give null fractions. Individual A/B rates use their own denominators and cannot establish comparative change with unequal skips; use paired rates and net_delta.",
            "coverage": "Recorded identifiers are not necessarily unique people. Potential review slots are manifest items multiplied by known reviewer IDs; assignment/completion intent may differ. Items with only skips are recorded but not evaluated.",
            "context": "Observed associations only, not causal rules or automatic corrections. A contrast requires differing verdicts by the same reviewer on the same target/model across different cue values. Cues can co-vary; sparse data are not an estimate of generalization.",
            "cues": "Word bins use nearest NFC/case-folded Unicode letter, mark or number run; punctuation bins use adjacent intervening punctuation. Sentence-terminal punctuation suppresses cross-boundary lexical neighbors; empty cue = no visible word or punctuation for that axis. Suspicious partial spans are included in descriptive ratings but excluded from context analysis.",
            "queue": "Human follow-up priority only. Repeated errors, regressions, disagreements, partial spans and missing complete pairs identify useful next checks; no corrected pronunciation is inferred or applied.",
        },
        "coverage": {"manifest_items": len(items), "rated_items": len(by_item),
                     "unrated_items": len(items) - len(by_item),
                     "reviewers": reviewer_count, "reviewer_ids_with_records": records_reviewers,
                     "rows_read": raw_count, "latest_reviewer_item_rows": len(rows),
                     "superseded_rows": raw_count - len(rows),
                     "items_with_any_binary_rating": any_binary, "items_with_complete_pair": complete,
                     "items_with_only_skips": len(by_item) - any_binary,
                     "potential_review_slots": reviewer_count * len(items),
                     "potential_not_recorded_slots": reviewer_count * len(items) - len(rows),
                     "context_span_warning_items": len(span_warning_ids)},
        "span_warnings": [{"id": i, "warning": item_reports[i]["span_warning"]} for i in span_warning_ids],
        "overall": _summary(rows),
        "reviewer_disagreement": disagreement,
        "by_target": targets,
        "by_item": list(item_reports.values()),
        "review_queue": _review_queue(targets, target_ids, item_reports),
        "contribution_eligible_item_ids": [i for i, row in item_reports.items()
                                           if row["paired"]["evaluable"] > 0],
    }


def build_review_report(study_items, canonical_rows, study_digest):
    """Analyze the active validated study for the caller's single reviewer."""
    if not isinstance(study_digest, str) or not len(study_digest) == 64 or any(
            c not in "0123456789abcdef" for c in study_digest):
        raise ValueError("Invalid active study fingerprint")
    items = _catalog(study_items.values(), require_audio_paths=False)
    latest, count, study = _parse_rows(((f"review record {n}", row) for n, row in enumerate(canonical_rows, 1)), items)
    if count and study != study_digest:
        raise ValueError("Review records do not match the active study")
    if len({reviewer for reviewer, _ in latest}) > 1:
        raise ValueError("Local report requires exactly one reviewer scope")
    # The backend validates Study at startup and keeps its media immutable.
    # An empty journal still belongs to this explicitly selected active study.
    return build_report(items, latest, count, study_digest, binding_verified=True, known_reviewer_count=1)


def analyze_study(dataset, ratings):
    # The server's fingerprint defines the study, so the analytics cannot
    # produce a verified comparison for different sentences under reused IDs.
    if Path(dataset).stat().st_size > MAX_MANIFEST:
        raise ValueError("manifest exceeds the supported size")
    snapshot = Path(dataset).read_bytes()
    items = load_manifest(dataset, snapshot)
    latest, count, study = load_ratings(ratings, items)
    if study is not None:
        from server import compute_study_digest
        actual = compute_study_digest(dataset)
        if Path(dataset).read_bytes() != snapshot:
            raise ValueError("manifest changed during report generation; rerun with a stable study")
        if study != actual:
            raise ValueError("study fingerprint mismatch: manifest items or WAV content differ from the rated study")
    return build_report(items, latest, count, study, binding_verified=study is not None)


def _write_report(path, data, inputs):
    p = Path(path)
    if p.suffix.lower() != ".json":
        raise ValueError("--out must be a .json report path")
    if p.resolve() in {Path(i).resolve() for i in inputs} or any(
        p.exists() and p.samefile(i) for i in inputs
    ):
        raise ValueError("--out must not overwrite an input file")
    tmp = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", newline="\n",
                                         dir=p.parent, prefix=".speech-check-", delete=False) as f:
            tmp = Path(f.name)
            f.write(data)
        os.replace(tmp, p)
    finally:
        if tmp is not None:
            tmp.unlink(missing_ok=True)


def main(argv=None):
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--dataset", required=True, help="Local UTF-8 manifest JSON")
    cli.add_argument("--ratings", required=True, help="Canonical UTF-8 JSONL review log/export")
    cli.add_argument("--out", help="Write UTF-8 .json report instead of stdout")
    args = cli.parse_args(argv)
    try:
        report = analyze_study(args.dataset, args.ratings)
        if args.out:
            _write_report(args.out, json.dumps(report, ensure_ascii=False, indent=2) + "\n",
                          (args.dataset, args.ratings))
        else:
            # Escaped Unicode is valid JSON and works with older Windows consoles.
            print(json.dumps(report, ensure_ascii=True, indent=2))
    except (OSError, ValueError, UnicodeError, RuntimeError) as error:
        cli.exit(2, f"speech-check: {error}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
