"""PRIVATE curation queue for full native-reviewed ASR transcripts.

Not training, rights verification, a training manifest, or permission to
publish recordings/weights. No A/B word labels accepted. No data are sent.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from datetime import datetime
import hashlib
import json
from pathlib import Path
import unicodedata

import asr_review as asr
from validation import MAX_ITEMS, validate_id

RIGHTS_KIND = "training-curation-rights"
SPLIT_KIND = "training-curation-split"
REPORT_KIND = "private-training-curation-queue"
MAX_JOURNAL = 64 * 1024 * 1024
MAX_JOURNALS = 16
ROW_FIELDS = {"kind", "study", "id", "reviewer", "status", "human_text",
              "selected_model", "selected_revision", "source_group", "start_ms",
              "end_ms", "domain", "audio_sha256", "rights_declared", "training_eligible"}
RIGHTS_FIELDS = {"id", "audio_sha256", "source_group", "start_ms", "end_ms",
                 "operator", "checked_at", "evidence_ref", "source_rights_verified",
                 "speaker_consent_verified", "asr_training_permitted",
                 "tts_voice_training_permitted", "speaker_group", "withdrawn",
                 "source_kind", "source_pair_ref", "ebook_audiobook_match_attested"}
RIGHTS_FLAGS = ("source_rights_verified", "speaker_consent_verified", "asr_training_permitted",
                "tts_voice_training_permitted", "withdrawn", "ebook_audiobook_match_attested")
SOURCE_KINDS = ("ebook_audiobook", "other_audio", "video_reference", "unknown")
SPLITS = ("candidate_pool", "development", "holdout", "excluded")


def _exact(value, fields, label):
    if not isinstance(value, dict) or set(value) != fields:
        raise ValueError(f"{label}: unexpected or missing fields")
    return value


def _hex(value):
    if not isinstance(value, str) or len(value) != 64 or any(c not in "0123456789abcdef" for c in value):
        raise ValueError("Invalid lowercase SHA256")
    return value


def _bound_metadata(row, item, fields=("audio_sha256", "source_group", "start_ms", "end_ms")):
    if type(row.get("start_ms")) is not int or type(row.get("end_ms")) is not int:
        raise ValueError("Source offsets must be integers")
    for field in fields:
        if row.get(field) != item[field]:
            raise ValueError("Record metadata does not match the exact review manifest")


def _study_root(data, kind, study, extra_fields):
    _exact(data, {"kind", "schema_version", "study", *extra_fields}, kind)
    if data["kind"] != kind or type(data["schema_version"]) is not int or data["schema_version"] != 1:
        raise ValueError("Unexpected curation schema")
    if _hex(data["study"]) != study:
        raise ValueError("Curation metadata belongs to another review study")


def load_rights(path, study, items):
    data = asr._read(path)
    _study_root(data, RIGHTS_KIND, study, ("items",))
    if not isinstance(data["items"], list) or len(data["items"]) > MAX_ITEMS:
        raise ValueError("Invalid rights record count")
    result = {}
    for rec in data["items"]:
        _exact(rec, RIGHTS_FIELDS, "rights record")
        uid = validate_id(rec["id"])
        if uid not in items or uid in result:
            raise ValueError("Unknown or duplicate rights item")
        _bound_metadata(rec, items[uid])
        _hex(rec["audio_sha256"])
        if any(type(rec[flag]) is not bool for flag in RIGHTS_FLAGS):
            raise ValueError("Rights attestations must be explicit Booleans")
        validate_id(rec["operator"])
        # Opaque local reference to evidence, not the underlying legal document.
        validate_id(rec["evidence_ref"])
        try:
            checked = datetime.fromisoformat(rec["checked_at"])
        except (ValueError, TypeError):
            raise ValueError("Invalid rights-check timestamp") from None
        if checked.tzinfo is None or checked.utcoffset() is None:
            raise ValueError("Rights-check timestamp must include timezone")
        if rec["speaker_group"] is not None:
            validate_id(rec["speaker_group"])
        if rec["source_kind"] not in SOURCE_KINDS:
            raise ValueError("Invalid source kind")
        if rec["source_pair_ref"] is not None:
            validate_id(rec["source_pair_ref"])
        if rec["ebook_audiobook_match_attested"] and (
                rec["source_kind"] != "ebook_audiobook" or rec["source_pair_ref"] is None):
            raise ValueError("Matched ebook/audiobook attestation needs a pair reference")
        result[uid] = rec
    return result


def _unique(values, validator, cap=MAX_ITEMS):
    if not isinstance(values, list) or len(values) > cap:
        raise ValueError("Invalid protected set")
    result = [validator(v) for v in values]
    if len(set(result)) != len(result):
        raise ValueError("Duplicate protected-set identifier")
    return set(result)


def load_split(path, study):
    data = asr._read(path)
    _study_root(data, SPLIT_KIND, study, ("groups", "protected_source_groups", "protected_audio_sha256"))
    groups = data["groups"]
    if not isinstance(groups, list) or len(groups) > MAX_ITEMS:
        raise ValueError("Invalid source-group split")
    mapping = {}
    for rec in groups:
        _exact(rec, {"source_group", "split"}, "split entry")
        group = validate_id(rec["source_group"])
        if group in mapping or rec["split"] not in SPLITS:
            raise ValueError("Duplicate group or invalid split")
        mapping[group] = rec["split"]
    protected_groups = _unique(data["protected_source_groups"], validate_id)
    protected_hashes = _unique(data["protected_audio_sha256"], _hex)
    protected_groups.update(g for g, label in mapping.items() if label in ("development", "holdout", "excluded"))
    holdout_defined = (any(label == "holdout" for label in mapping.values())
                       or bool(data["protected_source_groups"]) or bool(protected_hashes))
    return mapping, protected_groups, protected_hashes, holdout_defined


def validate_transcript(row, study, items):
    _exact(row, ROW_FIELDS, "ingested transcript row")
    if row["kind"] != "human-transcript-review" or row["study"] != study or row["training_eligible"] is not False:
        raise ValueError("Expected unapproved human transcript ingest bound to this review")
    uid = validate_id(row["id"])
    reviewer = validate_id(row["reviewer"])
    if uid not in items:
        raise ValueError("Unknown transcript item")
    item = items[uid]
    _bound_metadata(row, item, ("audio_sha256", "source_group", "start_ms", "end_ms", "domain"))
    if asr._rights(row["rights_declared"]) != item["rights"]:
        raise ValueError("Ingested rights differ from exact review declaration")
    models = {v["model"]: v for v in item["suggestions"]}
    selected = row["selected_model"]
    if selected is not None and (not isinstance(selected, str) or selected not in models):
        raise ValueError("Selected ASR model absent from exact review")
    expected_revision = models[selected]["revision"] if selected is not None else None
    if row["selected_revision"] != expected_revision:
        raise ValueError("Selected ASR revision differs from exact review")
    status = row["status"]
    if status in ("skip", "unclear", "disfluent"):
        if row["human_text"] is not None or selected is not None or row["selected_revision"] is not None:
            raise ValueError("Nontranscript row may not become transcript data")
    elif status in ("confirmed", "corrected"):
        human = asr._text(row["human_text"], "human transcript")
        if status == "confirmed" and (selected is None or human != models[selected]["text"]):
            raise ValueError("Confirmed transcript differs from selected suggestion")
    else:
        # Pending rows are not emitted by actual asr_review.ingest.
        raise ValueError("Expected complete or explicit nontranscript ingest status")
    return uid, reviewer


def _json_line(line):
    try:
        return json.loads(line.decode("utf-8-sig"), object_pairs_hook=asr._pairs,
                          parse_constant=asr._bad_constant)
    except (ValueError, UnicodeError, RecursionError):
        raise ValueError("Invalid transcript journal JSON") from None


def load_transcripts(paths, study, items):
    if not 1 <= len(paths) <= MAX_JOURNALS:
        raise ValueError("Provide 1..16 ingested JSONL snapshots")
    votes = defaultdict(dict)
    conflicts = set()
    seen_rows = duplicate_rows = 0
    size_remaining = MAX_JOURNAL
    for path in paths:
        path = Path(path)
        # Each input is a private snapshot, not an actively appended browser journal.
        with path.open("rb") as f:
            raw = f.read(size_remaining + 1)
        size_remaining -= len(raw)
        if size_remaining < 0:
            raise ValueError("Combined private transcript journals exceed size limit")
        for line in raw.splitlines():
            if not line.strip():
                continue
            row = _json_line(line)
            uid, reviewer = validate_transcript(row, study, items)
            seen_rows += 1
            prev = votes[uid].get(reviewer)
            if prev is None:
                votes[uid][reviewer] = row
            elif prev == row:
                duplicate_rows += 1
            else:
                # Full ingest rows have no revision/time ordering: never guess
                # which conflicting human response was the latest.
                conflicts.add(uid)
    return votes, conflicts, seen_rows, duplicate_rows


def collisions(items, group_mapping, protected_groups, protected_hashes):
    """Conservative exact-duplicate and source-interval overlap quarantine."""
    by_hash = defaultdict(list)
    by_group = defaultdict(list)
    blocked_hashes = set(protected_hashes)
    issues = defaultdict(set)
    for uid, item in items.items():
        by_hash[item["audio_sha256"]].append(uid)
        by_group[item["source_group"]].append((item["start_ms"], item["end_ms"], uid))
        if (item["source_group"] in protected_groups or
                group_mapping.get(item["source_group"]) != "candidate_pool"):
            blocked_hashes.add(item["audio_sha256"])
    for sha, ids in by_hash.items():
        if len(ids) > 1:
            for uid in ids:
                issues[uid].add("duplicate_audio_requires_manual_dedup")
        if sha in blocked_hashes:
            for uid in ids:
                issues[uid].add("protected_or_non_candidate_audio_hash")
    for group, segments in by_group.items():
        furthest_end, furthest_uid = -1, None
        for start, end, uid in sorted(segments):
            if start < furthest_end:
                issues[uid].add("overlapping_source_segment")
                issues[furthest_uid].add("overlapping_source_segment")
            if end > furthest_end:
                furthest_end, furthest_uid = end, uid
    return issues


def _normalized_text(text):
    # Unicode canonical equivalence only: don't fix writing/punctuation,
    # trim utterances, autocorrect Chechen, or merge phonetic variants.
    return unicodedata.normalize("NFC", text)


def build_queue(review, journals, rights, split, purpose, *, book_only=False):
    if purpose not in ("asr", "tts") or type(book_only) is not bool:
        raise ValueError("Choose ASR or TTS curation separately")
    exact = asr.load_review(review)
    study = exact["study"]
    items = {r["id"]: r for r in exact["items"]}
    permissions = load_rights(rights, study, items)
    group_mapping, protected_groups, protected_hashes, holdout_defined = load_split(split, study)
    votes, conflicts, input_rows, duplicate_rows = load_transcripts(journals, study, items)
    collision_issues = collisions(items, group_mapping, protected_groups, protected_hashes)
    # A matched work may contain multiple separately named chapter/source groups.
    # Exclude an entire attested book pair if any represented group is protected.
    pair_blocked = {att["source_pair_ref"] for uid, att in permissions.items()
                    if att["source_pair_ref"] is not None and
                    (items[uid]["source_group"] in protected_groups or
                     group_mapping.get(items[uid]["source_group"]) != "candidate_pool" or
                     items[uid]["audio_sha256"] in protected_hashes)}
    queue = []
    statuses, reasons, speaker_counts = Counter(), Counter(), Counter()
    candidate_ms = candidate_count = 0
    for uid, item in sorted(items.items()):
        group = item["source_group"]
        declared_split = group_mapping.get(group)
        att = permissions.get(uid)
        row_votes = list(votes.get(uid, {}).values())
        full = [v for v in row_votes if v["status"] in ("confirmed", "corrected")]
        text_values = {_normalized_text(v["human_text"]) for v in full}
        reject = set(collision_issues.get(uid, ()))
        if not holdout_defined:
            reject.add("no_explicit_protected_holdout_policy")
        if declared_split != "candidate_pool" or group in protected_groups:
            reject.add("source_group_not_in_candidate_pool")
        if not item["rights"]["training_use"]:
            reject.add("review_declared_no_training_use")
        if att is None:
            reject.add("no_operator_rights_record")
        else:
            if att["source_pair_ref"] in pair_blocked:
                reject.add("matched_book_pair_has_protected_group")
            if att["withdrawn"]:
                reject.add("consent_withdrawn")
            if not att["source_rights_verified"] or not att["speaker_consent_verified"]:
                reject.add("source_rights_or_speaker_consent_not_attested")
            if purpose == "asr" and not att["asr_training_permitted"]:
                reject.add("asr_training_not_attested")
            if purpose == "tts" and (not att["tts_voice_training_permitted"] or not att["speaker_group"]):
                reject.add("tts_voice_training_permission_or_speaker_group_missing")
        if book_only and (item["domain"] != "book" or att is None or
                          att["source_kind"] != "ebook_audiobook" or
                          att["ebook_audiobook_match_attested"] is not True or
                          att["source_pair_ref"] is None):
            reject.add("book_only_requires_attested_matching_ebook_audiobook")
        if uid in conflicts:
            reject.add("conflicting_rows_same_reviewer")
        if len(text_values) > 1:
            reject.add("reviewer_transcript_disagreement")
        if any(v["status"] in ("skip", "unclear", "disfluent") for v in row_votes):
            reject.add("nontranscript_skip_unclear_or_disfluent")
        if len(full) < 2:
            reject.add("needs_two_distinct_reviewer_ids_with_full_text")
        # Advisory candidate only. IDs do not authenticate truly independent
        # native speakers, and rights declarations are not legal verification.
        eligible = not reject and len(text_values) == 1
        status = "candidate_for_manual_admission" if eligible else "not_candidate"
        if eligible:
            candidate_count += 1
            candidate_ms += item["end_ms"] - item["start_ms"]
            if purpose == "tts":
                speaker_counts[att["speaker_group"]] += 1
        statuses[status] += 1
        reasons.update(reject)
        queue.append({
            "id": uid,
            "source_group": group,
            "start_ms": item["start_ms"], "end_ms": item["end_ms"],
            "audio_sha256": item["audio_sha256"],
            # Raw text stays in the original human journal. Hash is private.
            "agreed_transcript_nfc_sha256": (hashlib.sha256(next(iter(text_values)).encode("utf-8")).hexdigest()
                                             if len(text_values) == 1 else None),
            "split": declared_split,
            "domain": item["domain"],
            "source_kind": att["source_kind"] if att else None,
            "full_transcript_reviewer_id_count": len(full),
            "reviewer_id_count": len(row_votes),
            "status": status, "reason_codes": sorted(reject),
            "candidate_for_manual_admission": eligible,
            "training_eligible": False,
        })
    return {
        "schema_version": 1, "kind": REPORT_KIND,
        "study": study, "purpose": purpose, "private": True,
        "book_only": book_only,
        "coverage": {"manifest_items": len(items), "transcript_input_rows": input_rows,
                     "exact_duplicate_rows_ignored": duplicate_rows,
                     "items_with_any_human_response": len(votes),
                     "operator_rights_records": len(permissions)},
        "summary": {"status_counts": dict(sorted(statuses.items())),
                    "reason_counts_overlapping": dict(sorted(reasons.items())),
                    "candidate_items_requiring_manual_admission": candidate_count,
                    "candidate_duration_ms_not_training_data": candidate_ms,
                    "candidate_tts_speaker_group_counts_private": dict(sorted(speaker_counts.items())),
                    "protected_holdout_policy_defined": holdout_defined,
                    "admitted_training_items": 0},
        "training_eligible": False, "training_started": False, "model_weights_changed": False,
        "raw_transcripts_copied": False, "raw_audio_copied": False,
        "gate": [
            "Review original rights evidence and verify explicit current permissions outside this tool; the flags are operator attestations, not legal verification.",
            "Confirm both reviewer IDs represent separate qualified independent native reviews, listen to complete clip and adjudicate differences; recheck source recording and aligned text.",
            "Book matching does not imply the printed wording was actually spoken. Transcribe the heard utterance exactly, not the printed book.",
            "Verify group, whole book/work, and audio/source split against all other data and old model experiments. Freeze a genuinely independent holdout before tuning; this policy's existence is not proof of independence.",
            "For TTS, separately verify voice-training consent, consistent speaker identity, recording quality, pronunciation, alignment and sufficient coverage. For ASR, verify complete natural audio/transcript pairs and domain coverage.",
            "Obtain explicit manual admission in a separate process. Nothing here authorizes model training, public model release, audio redistribution, or use after withdrawal.",
        ],
        "queue": queue,
    }


def main(argv=None):
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--review", required=True, help="Exact private ASR review manifest with WAVs")
    cli.add_argument("--transcripts", required=True, action="append", help="Private asr_review ingest JSONL; repeat for distinct reviews")
    cli.add_argument("--rights", required=True, help="Separate operator-attested rights per clip/hash")
    cli.add_argument("--split", required=True, help="Frozen source-group policy with protected groups/hashes")
    cli.add_argument("--purpose", choices=("asr", "tts"), required=True)
    cli.add_argument("--book-only", action="store_true", help="Require attested matching ebook+audiobook sources, never videos")
    cli.add_argument("--out", required=True, help="Create NEW PRIVATE .json advisory queue")
    args = cli.parse_args(argv)
    try:
        value = build_queue(args.review, args.transcripts, args.rights, args.split, args.purpose, book_only=args.book_only)
        # No overwrite; output contains sensitive IDs/hashes, not raw speech.
        asr._write_new(args.out, value)
        print(json.dumps({"study": value["study"], "purpose": value["purpose"],
                          "book_only": value["book_only"],
                          "candidate_items_requiring_manual_admission":
                              value["summary"]["candidate_items_requiring_manual_admission"],
                          "admitted_training_items": 0, "private": True}))
    except (OSError, ValueError, UnicodeError, RuntimeError) as err:
        # Keep transcript text/identifiers out of error streams.
        cli.exit(2, f"Training curation rejected input ({type(err).__name__}); check the exact local study, rights, split, and ingest schemas.\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

