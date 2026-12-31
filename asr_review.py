"""Prepare and ingest local human transcription review from precomputed ASR.

This is separate from target-word A/B ratings. It does not run ASR, send data,
or treat a recognizer's suggestion as a human transcription or training target.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path
import unicodedata
import wave

from server import portable_file
from validation import MAX_ITEMS, MAX_MANIFEST, MAX_TEXT, validate_id, validate_pcm_file


SOURCE_KIND = "asr-transcript-suggestions"
REVIEW_KIND = "asr-transcript-review"
ANSWERS_KIND = "asr-transcript-answers"
ITEM_FIELDS = {"id", "audio", "source_group", "start_ms", "end_ms", "domain",
               "preferred_model", "suggestions", "rights"}
SUGGESTION_FIELDS = {"model", "revision", "text", "confidence"}
RIGHTS_FIELDS = {"private_review", "training_use", "redistribute_audio", "publish_derived_model"}
ANSWER_FIELDS = {"id", "status", "selected_model", "human_text"}
NON_TRANSCRIPT = ("pending", "skip", "unclear", "disfluent")


def _exact(value, fields, label):
    if not isinstance(value, dict) or set(value) != fields:
        raise ValueError(f"{label}: expected exactly {', '.join(sorted(fields))}")
    return value


def _pairs(xs):
    out = {}
    for key, value in xs:
        if key in out:
            raise ValueError("Duplicate JSON key")
        out[key] = value
    return out


def _bad_constant(value):
    raise ValueError("Invalid JSON numeric constant")


def _read(path):
    with Path(path).open("rb") as f:
        raw = f.read(MAX_MANIFEST + 1)
    if len(raw) > MAX_MANIFEST:
        raise ValueError("Input manifest exceeds size limit")
    try:
        return json.loads(raw.decode("utf-8-sig"), object_pairs_hook=_pairs, parse_constant=_bad_constant)
    except (ValueError, RecursionError, UnicodeError) as error:
        raise ValueError(f"Invalid manifest JSON: {error}") from None


def _root(data, kind, extra=()):
    _exact(data, {"kind", "schema_version", "items", *extra}, "manifest")
    if data["kind"] != kind or type(data["schema_version"]) is not int or data["schema_version"] != 1:
        raise ValueError("Unexpected manifest kind or schema")
    if not isinstance(data["items"], list) or not 1 <= len(data["items"]) <= MAX_ITEMS:
        raise ValueError(f"Manifest must contain 1..{MAX_ITEMS} items")


def _text(value, label, blank=False):
    if not isinstance(value, str) or len(value) > MAX_TEXT or (not blank and not value.strip()):
        raise ValueError(f"{label}: invalid transcript")
    try:
        value.encode("utf-8")
    except UnicodeError:
        raise ValueError(f"{label}: invalid Unicode") from None
    if any(unicodedata.category(c) in ("Cc", "Cs") and c not in "\n\t\r" for c in value):
        raise ValueError(f"{label}: invalid control character")
    return value


def _rights(value):
    _exact(value, RIGHTS_FIELDS, "rights")
    if any(type(value[k]) is not bool for k in RIGHTS_FIELDS) or value["private_review"] is not True:
        raise ValueError("Explicit permission for private review plus separate boolean rights declarations required")
    # These are user declarations, not proof.
    return dict(value)


def _audio_info(root, name):
    path = portable_file(root, name, {".wav"})
    before = path.stat()
    digest = hashlib.sha256()
    with path.open("rb") as f:
        validate_pcm_file(f)
        with wave.open(f, "rb") as wav:
            seconds = wav.getnframes() / wav.getframerate()
        f.seek(0)
        for block in iter(lambda: f.read(128 * 1024), b""):
            digest.update(block)
    after = path.stat()
    if (before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns):
        raise ValueError("WAV changed during verification")
    return digest.hexdigest(), seconds


def _prepare_items(rows, root):
    known = set()
    audio_cache = {}
    result = []
    for row in rows:
        _exact(row, ITEM_FIELDS, "item")
        uid = validate_id(row["id"])
        if uid in known:
            raise ValueError("Duplicate transcript item ID")
        known.add(uid)
        source = validate_id(row["source_group"])
        start, end = row["start_ms"], row["end_ms"]
        if type(start) is not int or type(end) is not int or not 0 <= start < end or not 250 <= end-start <= 30000:
            raise ValueError("Use source-relative millisecond offsets for a 0.25–30 second presegmented clip")
        if row["domain"] not in ("conversation", "book", "unknown"):
            raise ValueError("Invalid speech domain")
        name = row["audio"]
        if not isinstance(name, str):
            raise ValueError("Expected relative WAV path")
        if name not in audio_cache:
            audio_cache[name] = _audio_info(root, name)
        sha, seconds = audio_cache[name]
        if abs(seconds * 1000 - (end - start)) > 100:
            raise ValueError("WAV duration differs from the declared segment by more than 100 ms")
        permissions = _rights(row["rights"])
        variants = row["suggestions"]
        if not isinstance(variants, list) or not 1 <= len(variants) <= 16:
            raise ValueError("Supply 1..16 precomputed ASR suggestions for the same clip")
        suggestions, models = [], set()
        for v in variants:
            _exact(v, SUGGESTION_FIELDS, "suggestion")
            model, revision = validate_id(v["model"]), validate_id(v["revision"])
            if model in models:
                raise ValueError("Duplicate model ID for the same clip")
            models.add(model)
            transcript = _text(v["text"], "ASR suggestion", blank=True)
            confidence = v["confidence"]
            if confidence is not None and (type(confidence) not in (int, float) or
                    not 0 <= confidence <= 1 or not math.isfinite(confidence)):
                raise ValueError("Confidence must be a finite number in 0..1 or null")
            suggestions.append({"model": model, "revision": revision, "text": transcript, "confidence": confidence})
        preferred = row["preferred_model"]
        if preferred is not None and (not isinstance(preferred, str) or preferred not in models):
            raise ValueError("Preferred model must be supplied as an actual suggestion or null")
        result.append({"id": uid, "audio": name, "audio_sha256": sha,
                       "source_group": source, "start_ms": start, "end_ms": end,
                       "domain": row["domain"], "preferred_model": preferred,
                       "suggestions": suggestions, "rights": permissions})
    return result


def _fingerprint(items):
    return hashlib.sha256(json.dumps(items, ensure_ascii=False, sort_keys=True,
                                     separators=(",", ":"), allow_nan=False).encode("utf-8")).hexdigest()


def prepare(source):
    source = Path(source).resolve(strict=True)
    data = _read(source)
    _root(data, SOURCE_KIND)
    items = _prepare_items(data["items"], source.parent)
    return {"schema_version": 1, "kind": REVIEW_KIND, "study": _fingerprint(items), "items": items}


def load_review(review):
    review = Path(review).resolve(strict=True)
    data = _read(review)
    _root(data, REVIEW_KIND, ("study",))
    raw = []
    for row in data["items"]:
        _exact(row, ITEM_FIELDS | {"audio_sha256"}, "review item")
        raw.append({k: row[k] for k in ITEM_FIELDS})
    checked = _prepare_items(raw, review.parent)
    if checked != data["items"] or _fingerprint(checked) != data["study"]:
        raise ValueError("Transcript review manifest or WAV no longer matches the original study")
    return data


def answer_template(review, reviewer):
    study = load_review(review)
    reviewer = validate_id(reviewer)
    return {"schema_version": 1, "kind": ANSWERS_KIND, "study": study["study"], "reviewer": reviewer,
            "items": [{"id": row["id"], "status": "pending", "selected_model": None,
                       "human_text": None} for row in study["items"]]}


def ingest(review, answers):
    study = load_review(review)
    data = _read(answers)
    _root(data, ANSWERS_KIND, ("study", "reviewer"))
    if data["study"] != study["study"]:
        raise ValueError("Human answers refer to a different transcript study")
    reviewer = validate_id(data["reviewer"])
    by_id = {row["id"]: row for row in study["items"]}
    seen = set()
    output = []
    for answer in data["items"]:
        _exact(answer, ANSWER_FIELDS, "answer")
        uid = validate_id(answer["id"])
        if uid not in by_id or uid in seen:
            raise ValueError("Unknown or duplicate transcript item")
        seen.add(uid)
        row = by_id[uid]
        models = {v["model"]: v for v in row["suggestions"]}
        selected = answer["selected_model"]
        if selected is not None and (not isinstance(selected, str) or selected not in models):
            raise ValueError("Selected ASR model was not supplied for this item")
        status, human = answer["status"], answer["human_text"]
        if status in NON_TRANSCRIPT:
            if selected is not None or human is not None:
                raise ValueError("Pending/skip/unclear/disfluent must not become transcript examples")
            if status == "pending":
                continue
        elif status in ("confirmed", "corrected"):
            human = _text(human, "human transcript")
            if status == "confirmed" and (selected is None or human != models[selected]["text"]):
                raise ValueError("Confirmed text must explicitly equal the selected suggestion; use corrected if edited")
            # corrected may be written from scratch without selected model
        else:
            raise ValueError("Unknown human review status")
        output.append({"kind": "human-transcript-review", "study": study["study"], "id": uid,
                       "reviewer": reviewer, "status": status, "human_text": human,
                       "selected_model": selected,
                       "selected_revision": models[selected]["revision"] if selected is not None else None,
                       "source_group": row["source_group"], "start_ms": row["start_ms"], "end_ms": row["end_ms"],
                       "domain": row["domain"], "audio_sha256": row["audio_sha256"],
                       "rights_declared": dict(row["rights"]), "training_eligible": False})
    return output


def _write_new(path, data, jsonl=False):
    path = Path(path)
    if path.suffix.lower() != (".jsonl" if jsonl else ".json"):
        raise ValueError("Output must have the expected JSON or JSONL extension")
    raw = ("".join(json.dumps(row, ensure_ascii=False, separators=(",", ":"), allow_nan=False)+"\n" for row in data)
           if jsonl else json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False)+"\n")
    if len(raw.encode("utf-8")) > MAX_MANIFEST and not jsonl:
        raise ValueError("Prepared manifest exceeds size limit; use a smaller batch")
    # No replacement of any existing output; preserve earlier work.
    with path.open("x", encoding="utf-8", newline="\n") as f:
        f.write(raw)


def main(argv=None):
    cli = argparse.ArgumentParser(description=__doc__)
    sub = cli.add_subparsers(dest="command", required=True)
    prep = sub.add_parser("prepare", help="Validate precomputed suggestions and local segmented WAVs")
    prep.add_argument("--dataset", required=True)
    prep.add_argument("--out", required=True)
    template = sub.add_parser("template", help="Create an editable local human-answer template (all pending)")
    template.add_argument("--review", required=True)
    template.add_argument("--reviewer", required=True)
    template.add_argument("--out", required=True)
    imp = sub.add_parser("ingest", help="Validate explicit human decisions and create a private transcript journal")
    imp.add_argument("--review", required=True)
    imp.add_argument("--answers", required=True)
    imp.add_argument("--out", required=True)
    args = cli.parse_args(argv)
    try:
        if args.command == "prepare":
            if Path(args.dataset).resolve().parent != Path(args.out).resolve().parent:
                raise ValueError("Review manifest must be saved beside the source manifest so relative WAV paths stay valid")
            data = prepare(args.dataset)
            _write_new(args.out, data)
            count = len(data["items"])
        elif args.command == "template":
            data = answer_template(args.review, args.reviewer)
            _write_new(args.out, data)
            count = len(data["items"])
        else:
            data = ingest(args.review, args.answers)
            _write_new(args.out, data, jsonl=True)
            count = len(data)
        print(json.dumps({"command": args.command, "items": count,
                          "scope": "Private review only; never automatic training or publication."}))
    except (OSError, ValueError, UnicodeError, RuntimeError) as error:
        cli.exit(2, f"speech-check ASR review: {error}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
