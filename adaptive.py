#!/usr/bin/env python3
"""Prioritize exact-context speech candidates for further HUMAN review.

Consume already-authorized latest-vote evidence. Nothing is trained, promoted,
published or applied to a TTS pipeline. A reviewer ID is not a verified person.
Reports & preview choices are PRIVATE owner-side, not visible to blind raters.
"""
from __future__ import annotations

import argparse
from collections import defaultdict
import hashlib
import json
from pathlib import Path
import re
import sys

from validation import validate_id, validate_span


LABELS = ("correct", "incorrect", "skip")
HASH = re.compile(r"[0-9a-f]{64}\Z")
MAX_ROWS = 200000
MAX_LINE = 128 * 1024
MAX_JOURNAL = 128 * 1024 * 1024
RANK_ORDER = {
    "candidate_to_retest": 0,
    "quarantine_disagreement": 1,
    "pending_evidence": 2,
    "no_observed_gain": 3,
    "regression_evidence": 4,
}


class FeedbackError(ValueError):
    """Invalid or inconsistent evidence. Fail closed."""


def _fingerprint(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, separators=(",", ":"),
                                     allow_nan=False).encode("utf-8")).hexdigest()


def _hash(value, label):
    if not isinstance(value, str) or not HASH.fullmatch(value):
        raise FeedbackError(f"{label} must be a lowercase SHA-256 digest")
    return value


def _item_map(items):
    result = {}
    if isinstance(items, dict):
        items = items["items"] if "items" in items and isinstance(items.get("items"), list) else items.values()
    for item in items:
        if not isinstance(item, dict):
            raise FeedbackError("Expected a manifest item")
        uid = validate_id(item.get("id"))
        if uid in result:
            raise FeedbackError("Duplicate item ID")
        text = item.get("text")
        start, end = validate_span(text, item.get("target_start"), item.get("target_end"))
        result[uid] = (text, start, end)
    if not 1 <= len(result) <= 10000:
        raise FeedbackError("Expected 1..10000 manifest items")
    return result


def _consent(row):
    """This validates a declaration, not identity, rights, or actual consent.

    An operator's authorized local rating journal has no collector source.
    A curator's automatic opt-in export must carry its specific declaration.
    Old snapshots cannot reflect later revocations; regenerate them upstream.
    """
    source = row.get("source")
    if source == "automatic_opt_in_feedback":
        if not row.get("reviewer", "").startswith("feedback-"):
            raise FeedbackError("Collector reviewer must use its study-scoped pseudonym namespace")
        c = row.get("consent")
        if (not isinstance(c, dict) or set(c) != {"version", "private_analysis", "public_aggregates"} or
                type(c.get("version")) is not int or c["version"] != 1 or
                c.get("private_analysis") is not True or type(c.get("public_aggregates")) is not bool):
            raise FeedbackError("Contributor evidence lacks explicit private-analysis opt-in")
        validate_id(row.get("event_id"))
        return ("collector", c["public_aggregates"])
    if source is not None or "consent" in row or row.get("reviewer", "").startswith("feedback-"):
        raise FeedbackError("Unknown or undeclared contributor evidence")
    return ("local", False)


def latest_votes(items, votes, study):
    """Select highest positive revision per (reviewer,item), regardless of ordering.

    Identical retries are not counted again; conflicting reuse of the same
    revision or event ID is rejected, not resolved in favor of a party.
    """
    _hash(study, "study")
    latest = {}
    seen_revisions = {}
    seen_events = {}
    counts = dict(rows_read=0, repeated_rows=0, lower_or_superseded_revisions=0,
                  latest_rows=0, latest_collector_rows=0, latest_local_rows=0)
    for row in votes:
        counts["rows_read"] += 1
        if counts["rows_read"] > MAX_ROWS:
            raise FeedbackError("Too many rating rows; export a bounded study")
        if not isinstance(row, dict) or row.get("study") != study:
            raise FeedbackError("Rating study does not match the selected manifest")
        reviewer, uid = validate_id(row.get("reviewer")), validate_id(row.get("id"))
        if uid not in items:
            raise FeedbackError("Rating refers to an unknown item")
        rev = row.get("revision")
        if type(rev) is not int or rev < 1:
            raise FeedbackError("A positive revision is required; export current canonical ratings")
        a, b = row.get("a"), row.get("b")
        if a not in LABELS or b not in LABELS:
            raise FeedbackError("Each side must use correct, incorrect or skip")
        if not isinstance(row.get("timestamp"), str) or not row["timestamp"].strip():
            raise FeedbackError("Ratings require a recorded timestamp")
        origin, public_scope = _consent(row)
        key = reviewer, uid
        signature = (a, b, origin, public_scope)
        rkey = key, rev
        event_id = row.get("event_id")
        if event_id is not None:
            event_id = validate_id(event_id)
            event_signature = (reviewer, uid, rev, signature)
            if event_id in seen_events and seen_events[event_id] != event_signature:
                raise FeedbackError("Conflicting reuse of a feedback event ID")
            seen_events[event_id] = event_signature
        if rkey in seen_revisions:
            if seen_revisions[rkey] != signature:
                raise FeedbackError("Conflicting reuse of a rating revision; preserve source evidence and inspect")
            counts["repeated_rows"] += 1
            continue
        seen_revisions[rkey] = signature
        if key in latest:
            counts["lower_or_superseded_revisions"] += 1
            if rev < latest[key]["revision"]:
                continue
        # No notes, contact information, events, or timestamps in the result.
        latest[key] = dict(revision=rev, a=a, b=b, source=origin)
    counts["latest_rows"] = len(latest)
    counts["latest_collector_rows"] = sum(x["source"] == "collector" for x in latest.values())
    counts["latest_local_rows"] = counts["latest_rows"] - counts["latest_collector_rows"]
    return latest, counts


def _identities(items, audio_hashes):
    """Group only exact text/span WITH identical baseline and candidate bytes.

    If an integration lacks measured WAV hashes, isolate its rows. Never
    infer equivalent recordings from same spelling, filenames, or word type.
    """
    if audio_hashes is not None and (not isinstance(audio_hashes, dict) or set(audio_hashes) != set(items)):
        raise FeedbackError("Provide both A/B WAV digests for every item, or omit all")
    groups = defaultdict(lambda: defaultdict(list))
    for uid, (text, start, end) in items.items():
        if audio_hashes is None:
            base, candidate = "unbound-baseline:" + uid, "unbound-candidate:" + uid
        else:
            hashes = audio_hashes[uid]
            if not isinstance(hashes, dict) or set(hashes) != {"a", "b"}:
                raise FeedbackError("Expected per-item {'a': hash, 'b': hash} digests")
            base, candidate = (_hash(hashes[x], "WAV identity") for x in ("a", "b"))
        context_key = _fingerprint([text, start, end, base])
        candidate_key = _fingerprint([context_key, candidate])
        groups[context_key][candidate_key].append(uid)
    return groups


def _one_candidate(ids, latest_by_item, observed_reviewers, identity_supplied, identical_audio):
    observations = defaultdict(set)
    for uid in ids:
        for reviewer, row in latest_by_item.get(uid, ()):
            observations[reviewer].add((row["a"], row["b"]))
    # Multiple item IDs with byte-identical A and B are repetitions, not new
    # reviewers. If a reader contradicts themself, quarantine that record.
    conflict_count = sum(len(v) != 1 for v in observations.values())
    valid = [next(iter(v)) for v in observations.values() if len(v) == 1]
    count = dict(complete_pairs=0, b_improved=0, b_regressed=0, both_correct=0,
                 both_incorrect=0, excluded_with_skip=0, conflicting_repeated_context_reviewers=conflict_count,
                 reviewed_distinct_ids=len(observations),
                 missing_among_observed_reviewers=observed_reviewers - len(observations))
    side = {"a": dict.fromkeys(LABELS, 0), "b": dict.fromkeys(LABELS, 0)}
    for a, b in valid:
        side["a"][a] += 1
        side["b"][b] += 1
        if "skip" in (a, b):
            count["excluded_with_skip"] += 1
            continue
        count["complete_pairs"] += 1
        bucket = ("both_" + a) if a == b else ("b_improved" if b == "correct" else "b_regressed")
        count[bucket] += 1
    n, wins, regress = count["complete_pairs"], count["b_improved"], count["b_regressed"]
    paired_a_correct = count["both_correct"] + regress
    paired_b_correct = count["both_correct"] + wins
    side_disagreement = {s: bool(d["correct"] and d["incorrect"]) for s, d in side.items()}
    conflicting_direction = bool(wins and regress)
    # Conflicting outcomes, repeated-anchor disagreement, or inconsistent labels
    # on identical A/B recordings cannot select a candidate. Additional voices
    # or aliases do not by themselves prove independent native speakers.
    quarantine = (conflict_count > 0 or conflicting_direction or any(side_disagreement.values())
                  or identical_audio and any(a != b and "skip" not in (a, b) for a, b in valid))
    if quarantine:
        status = "quarantine_disagreement"
    elif not n:
        status = "pending_evidence"
    elif wins:
        status = "candidate_to_retest"
    elif regress:
        status = "regression_evidence"
    else:
        status = "no_observed_gain"
    # Do NOT infer production approval from reviewer counts or agreement. Even
    # "candidate_to_retest" means one may consider another controlled listen.
    if not identity_supplied or quarantine or not n:
        preview = "abstain"
    elif identical_audio:
        preview = "abstain_identical_audio"
    elif wins and not regress:
        preview = "experimental_candidate_retest"
    elif paired_a_correct and not wins:
        preview = "experimental_baseline_retest"
    else:
        preview = "abstain_no_observed_correct_target"
    return dict(
        item_ids=ids,
        evidence=count,
        marginal_side_counts=side,
        paired_correct={"a": paired_a_correct, "b": paired_b_correct},
        net_change_on_complete_pairs=(wins - regress) / n if n else None,
        disagreement={"directions_oppose": conflicting_direction, "side_verdicts": side_disagreement,
                      "identical_audio": identical_audio},
        status=status,
        preview_policy=preview,
        verified_correction=False,
        approval_status="unverified",
    )


def build_priority_report(items, votes, study, audio_hashes=None):
    """Pure report for a PRIVATE owner. Recompute on any new authorized event.

    items: manifest items (list, mapping, or whole manifest).
    votes: iterable of canonical, study-bound rating rows, local or curator
      opt-in exports. A newer revision replaces an older row.
    audio_hashes: optional uid -> {'a': digest, 'b': digest}. The local CLI
      obtains these by validating the actual WAVs and study. When unavailable,
      each item remains isolated and an audio preview abstains.
    """
    im = _item_map(items)
    latest, journal_counts = latest_votes(im, votes, study)
    groups = _identities(im, audio_hashes)
    by_item = defaultdict(list)
    for (reviewer, uid), row in latest.items():
        by_item[uid].append((reviewer, row))
    observed_reviewers = len({reviewer for reviewer, _ in latest})
    contexts = []
    for context_key, variants in groups.items():
        candidates = []
        for candidate_key, ids in variants.items():
            same = (audio_hashes is not None and audio_hashes[ids[0]]["a"] == audio_hashes[ids[0]]["b"])
            summary = _one_candidate(ids, by_item, observed_reviewers, audio_hashes is not None, same)
            summary["candidate_key"] = candidate_key
            candidates.append(summary)
        # Ordered suggestions for further listening, not production variants.
        # A low-N unanimous result is not a confidence score.
        candidates.sort(key=lambda c: (RANK_ORDER[c["status"]],
                                       -(c["net_change_on_complete_pairs"] or 0),
                                       -c["evidence"]["complete_pairs"], c["item_ids"][0]))
        for index, c in enumerate(candidates, 1):
            c["rank_for_retest"] = index
        contexts.append(dict(context_key=context_key, target_start=im[candidates[0]["item_ids"][0]][1],
                             target_end=im[candidates[0]["item_ids"][0]][2], candidates=candidates))
    return dict(
        schema_version=1,
        kind="private-exploratory-priority",
        study=study,
        identity_grouping=("provided_exact_wav_digests" if audio_hashes is not None else "isolated_item_without_wav_identity"),
        journal=journal_counts,
        reviewer_ids_observed=observed_reviewers,
        contexts=contexts,
        gate={
            "automatic_promotion": False,
            "approval_status": "unverified",
            "production_rules_written": False,
            "weights_trained": False,
            "recommended_future_requirements_not_validated_thresholds": [
                "Independent human evidence: confirm consent, native-language competence and distinct people separately from pseudonymous IDs; seek at least three concordant independent reviewers as a proposed minimum, not a proven sufficiency threshold.",
                "No unresolved disagreement, suspicious duplicate evidence or protected-control regression; evaluate whole speech quality as appropriate.",
                "Freeze new text/source-group held-out material before tuning, with predeclared acceptance criteria and an independent comparison.",
                "Audit the base model and data rights, then explicit operator approval of a versioned candidate with rollback. This tool cannot perform that promotion.",
            ],
            "note": "Even many unanimous reviewer IDs, repeated ratings or malicious/collusive aliases can never make a correction approved through this report."
        },
        interpretation={
            "unit": "Complete paired binary decision for one reviewer ID and exact text, target span, baseline WAV and candidate WAV. No combination across different context or baseline audio.",
            "scope": "Private retest priority only. A study-scoped reviewer ID does not authenticate a person, linguistic expertise, listening, independence or truthful feedback. None is automatic approval.",
            "revision": "Highest positive revision per reviewer/item. Identical retries ignored; conflicting same revision/event ID refused. Repeated byte-identical context/candidate judgments from same ID deduplicated and disagreement quarantined.",
            "skips": "Skip and missing never become incorrect. Net change uses only complete pairs. Missing counts only observed IDs, not all invited people.",
            "promotion": "One consistent complete pair may suggest an experimental re-listen; no score or sample count constitutes a scientific or production quality gate.",
            "consent": "Collector rows require explicit private-analysis opt-in. The curator excludes revoked contributors upstream; regenerate exports after withdrawal, old snapshots cannot be recalled. Do not publish this private report.",
            "timing": "Recompute after a saved authorized event by calling this report with a fresh snapshot; no model, background service, transmission or auto-application is part of this function.",
        },
    )


def _read_vote_rows(path, allow_missing=False):
    """Read one stable private snapshot, rejecting a concurrent partial append."""
    path = Path(path)
    if allow_missing and not path.exists():
        return []
    before = path.stat()
    if not path.is_file() or before.st_size > MAX_JOURNAL:
        raise FeedbackError("Expected a local ratings snapshot at most 128 MiB")
    from server import parse_json
    rows = []
    total = 0
    with path.open("rb") as f:
        while True:
            line = f.readline(MAX_LINE + 1)
            if not line:
                break
            total += len(line)
            if len(line) > MAX_LINE or total > MAX_JOURNAL:
                raise FeedbackError("Rating journal is too large")
            if line.strip():
                rows.append(parse_json(line.decode("utf-8")))
                if len(rows) > MAX_ROWS:
                    raise FeedbackError("Too many rating rows")
        after = path.stat()
    before_key = (before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns)
    after_key = (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns)
    if total != before.st_size or before_key != after_key:
        raise FeedbackError("Ratings snapshot changed while reading; retry")
    return rows


def local_report(dataset, ratings, allow_missing=False):
    """Verify local manifest/PCM with the same digest as the rating server."""
    from server import _load_dataset
    manifest, items, study, fingerprints = _load_dataset(dataset)
    hashes = {uid: {s: fingerprints[item["audio_" + s]][1] for s in ("a", "b")}
              for uid, item in items.items()}
    rows = _read_vote_rows(ratings, allow_missing)
    report = build_priority_report(items, rows, study, hashes)
    report["dataset_binding"] = "verified_local_manifest_and_pcm"
    return report, items, fingerprints


def select_preview(dataset, ratings, uid, experimental=False, allow_missing=False):
    """Return a path for one EXACT item only after the owner asks for a re-listen.

    No player is launched, no alternate item/context substituted, and the
    selected WAV must still match its original bytes. Abstention is normal.
    """
    if experimental is not True:
        raise FeedbackError("Preview requires explicit --experimental; it is not an approved correction")
    report, items, fingerprints = local_report(dataset, ratings, allow_missing)
    if uid not in items:
        raise FeedbackError("Unknown exact item ID; no approximate or same-word lookup")
    match = next(c for g in report["contexts"] for c in g["candidates"] if uid in c["item_ids"])
    result = dict(kind="private-experimental-preview", study=report["study"], item_id=uid,
                  status=match["preview_policy"], paired_evidence=match["evidence"],
                  disagreement=match["disagreement"], side=None, wav_path=None,
                  approval_status="unverified", verified_correction=False, automatic_playback=False,
                  note="Only a local exact-item re-listen suggestion; do not treat as a pronunciation rule or apply to future text. Keep blind evaluations separate.")
    policy = match["preview_policy"]
    if policy in ("experimental_candidate_retest", "experimental_baseline_retest"):
        side = "b" if policy == "experimental_candidate_retest" else "a"
        file = items[uid]["audio_" + side]
        from server import hash_wave
        hash_wave(file, expected=fingerprints[file])
        result.update(side=side, wav_path=str(file))
    return result


def main(argv=None):
    cli = argparse.ArgumentParser(description=__doc__)
    sub = cli.add_subparsers(dest="command", required=True)
    for cmd in ("report", "select-preview"):
        parser = sub.add_parser(cmd)
        parser.add_argument("--dataset", required=True, help="Local manifest.json")
        parser.add_argument("--ratings", required=True, help="Private current rating JSONL/export")
        parser.add_argument("--allow-missing", action="store_true", help="Treat a not-yet-created journal as no evidence")
        if cmd == "select-preview":
            parser.add_argument("--item", required=True, help="Exact existing item ID")
            parser.add_argument("--experimental", action="store_true", help="Explicitly request an unverified local re-listen path")
    args = cli.parse_args(argv)
    try:
        if args.command == "report":
            value, _, _ = local_report(args.dataset, args.ratings, args.allow_missing)
        else:
            value = select_preview(args.dataset, args.ratings, args.item, args.experimental, args.allow_missing)
        print(json.dumps(value, ensure_ascii=True, indent=2))
    except (OSError, ValueError, UnicodeError, RuntimeError) as err:
        cli.exit(2, f"speech-check priority: {err}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
