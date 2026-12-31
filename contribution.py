"""Voluntary, local contribution packaging and curator import.

This module never transmits data. A package is not authentication, evidence of
unique participants, consent to voice training, or consent to publish raw rows.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
from pathlib import Path
import tempfile

from validation import MAX_ITEMS, MAX_MANIFEST, validate_id


KIND = "chechen-speech-check-contribution"
SOURCE = "voluntary_contribution"
BINARY = ("correct", "incorrect")
LABELS = (*BINARY, "skip")
MAX_PACKAGE = 8 * 1024 * 1024
MAX_JOURNAL = 64 * 1024 * 1024
PACKAGE_FIELDS = {"schema_version", "kind", "study", "contributor", "consent", "items"}
ITEM_FIELDS = {"item_key", "a", "b"}
JOURNAL_ITEM_FIELDS = {"id", "a", "b"}
CONSENT_FIELDS = {"version", "private_analysis", "public_aggregates"}
ROW_FIELDS = {"reviewer", "id", "a", "b", "timestamp", "study", "source",
              "timestamp_origin", "consent"}


def _exact(value, fields, name):
    if not isinstance(value, dict) or set(value) != fields:
        raise ValueError(f"{name}: expected exactly {', '.join(sorted(fields))}")
    return value


def _hex(value, n, name):
    if not isinstance(value, str) or len(value) != n or any(c not in "0123456789abcdef" for c in value):
        raise ValueError(f"{name}: expected {n} lowercase hexadecimal characters")
    return value


def _consent(value):
    _exact(value, CONSENT_FIELDS, "consent")
    if type(value["version"]) is not int or value["version"] != 1:
        raise ValueError("Unsupported consent version")
    if value["private_analysis"] is not True:
        raise ValueError("Explicit consent to private analysis is required")
    if type(value["public_aggregates"]) is not bool:
        raise ValueError("Public aggregate permission must be separately indicated as true or false")
    return {"version": 1, "private_analysis": True, "public_aggregates": value["public_aggregates"]}


def _id_list(ids):
    if not isinstance(ids, list) or not 1 <= len(ids) <= MAX_ITEMS:
        raise ValueError(f"Select 1..{MAX_ITEMS} reviewed item IDs")
    result = [validate_id(value) for value in ids]
    if len(set(result)) != len(result):
        raise ValueError("Duplicate selected item ID")
    return result


def item_key(study_digest, uid):
    """Hide the raw local identifier; not a promise of anonymity."""
    digest = _hex(study_digest, 64, "study")
    uid = validate_id(uid)
    return hashlib.sha256(b"csc-item-v1\0" + bytes.fromhex(digest) + uid.encode("utf-8")).hexdigest()


def build_package(study_digest, selected_ids, canonical_rows, contributor_key, consent):
    """Build a deliberate download from one reviewer's existing complete pairs.

    contributor_key is a high-entropy 16-byte client key encoded as lowercase
    hex, stored by the client per study. The contribution contains only its
    study-scoped hash, never the browser reviewer ID or the client key itself.
    """
    digest = _hex(study_digest, 64, "study")
    selected = set(_id_list(selected_ids))
    key = _hex(contributor_key, 32, "contributor_key")
    permission = _consent(consent)
    reviewers = set()
    rows = {}
    seen = set()
    for rec in canonical_rows:
        if not isinstance(rec, dict) or rec.get("study") != digest:
            raise ValueError("A review record does not match the selected study")
        reviewer = rec.get("reviewer")
        if not isinstance(reviewer, str) or not reviewer.strip():
            raise ValueError("Invalid reviewer scope")
        reviewers.add(reviewer)
        uid = validate_id(rec.get("id"))
        if uid in seen:
            raise ValueError("Review records are not a unique latest view")
        seen.add(uid)
        for side in ("a", "b"):
            if rec.get(side) not in LABELS:
                raise ValueError("Invalid canonical review label")
        if uid in selected:
            if rec["a"] not in BINARY or rec["b"] not in BINARY:
                raise ValueError("Selected items must have both binary ratings; skips cannot be contributed")
            # Deliberate allowlist: do not copy any source field wholesale.
            rows[uid] = {"item_key": item_key(digest, uid), "a": rec["a"], "b": rec["b"]}
    if len(reviewers) != 1:
        raise ValueError("Contribution requires one reviewer scope")
    if set(rows) != selected:
        raise ValueError("Selected items must already have saved complete binary ratings")
    pseudonym = hashlib.sha256(b"csc-contribution-v1\0" + bytes.fromhex(digest) + bytes.fromhex(key)).hexdigest()
    return {"schema_version": 1, "kind": KIND, "study": digest, "contributor": pseudonym,
            "consent": permission, "items": sorted(rows.values(), key=lambda row: row["item_key"])}


def _object(pairs):
    out = {}
    for key, value in pairs:
        if key in out:
            raise ValueError("Duplicate JSON key")
        out[key] = value
    return out


def _invalid_constant(value):
    raise ValueError("Invalid JSON numeric constant")


def _json(raw):
    try:
        return json.loads(raw, object_pairs_hook=_object, parse_constant=_invalid_constant)
    except (ValueError, RecursionError, UnicodeError) as error:
        raise ValueError(f"Invalid JSON: {error}") from None


def _binary_item(row, valid_ids):
    _exact(row, JOURNAL_ITEM_FIELDS, "item")
    uid = validate_id(row["id"])
    if uid not in valid_ids:
        raise ValueError("Contribution contains an unknown study item")
    if row["a"] not in BINARY or row["b"] not in BINARY:
        raise ValueError("Contribution labels must be binary, not skipped")
    return uid, row["a"], row["b"]


def validate_package(package, study_digest, valid_ids):
    """Validate an explicit schema allowlist and bind package to one study."""
    _exact(package, PACKAGE_FIELDS, "package")
    if type(package["schema_version"]) is not int or package["schema_version"] != 1 or package["kind"] != KIND:
        raise ValueError("Unsupported contribution package schema")
    digest = _hex(package["study"], 64, "study")
    if digest != study_digest:
        raise ValueError("Contribution study fingerprint does not match the supplied study")
    contributor = _hex(package["contributor"], 64, "contributor")
    permission = _consent(package["consent"])
    items = package["items"]
    if not isinstance(items, list) or not 1 <= len(items) <= MAX_ITEMS:
        raise ValueError("Invalid contribution item count")
    lookup = {item_key(study_digest, uid): uid for uid in valid_ids}
    if len(lookup) != len(valid_ids):
        raise ValueError("Study item-key collision; use distinct study IDs")
    result = {}
    for row in items:
        _exact(row, ITEM_FIELDS, "item")
        key = _hex(row["item_key"], 64, "item_key")
        if key not in lookup:
            raise ValueError("Contribution contains an unknown study item key")
        uid = lookup[key]
        a, b = row["a"], row["b"]
        if a not in BINARY or b not in BINARY:
            raise ValueError("Contribution labels must be binary, not skipped")
        if uid in result:
            raise ValueError("Duplicate item within contribution")
        result[uid] = (a, b)
    return contributor, permission, result


def _read_limited(path, limit):
    p = Path(path)
    if not p.is_file():
        raise ValueError("Input must be a regular file")
    with p.open("rb") as f:
        raw = f.read(limit + 1)
    if len(raw) > limit:
        raise ValueError("Input exceeds the supported size")
    return raw


def _existing_rows(path, study, valid_ids):
    if not path.exists():
        return {}, None
    if not path.is_file() or path.is_symlink():
        raise ValueError("Curator output must be a separate regular file")
    raw = _read_limited(path, MAX_JOURNAL)
    if not raw.strip():
        raise ValueError("Existing empty file is not a curator journal; choose a fresh output filename")
    existing = {}
    for n, line in enumerate(raw.decode("utf-8-sig").splitlines(), 1):
        try:
            row = _exact(_json(line), ROW_FIELDS, "curator row")
            if row["source"] != SOURCE or row["timestamp_origin"] != "local_import":
                raise ValueError("This is not a curator journal")
            if row["study"] != study:
                raise ValueError("Existing curator journal belongs to another study")
            reviewer = row["reviewer"]
            if not isinstance(reviewer, str) or not reviewer.startswith("contribution-"):
                raise ValueError("Invalid contributor ID")
            _hex(reviewer[len("contribution-"):], 64, "contributor")
            uid, _, _ = _binary_item({k: row[k] for k in JOURNAL_ITEM_FIELDS}, valid_ids)
            _consent(row["consent"])
            timestamp = row["timestamp"]
            if not isinstance(timestamp, str) or not timestamp.strip():
                raise ValueError("Missing import timestamp")
            try:
                stamp = dt.datetime.fromisoformat(timestamp)
            except ValueError:
                raise ValueError("Invalid import timestamp") from None
            if stamp.tzinfo is None:
                raise ValueError("Import timestamp must include time zone")
            key = reviewer, uid
            if key in existing:
                raise ValueError("Duplicate existing curator item")
            existing[key] = row
        except (ValueError, TypeError) as error:
            raise ValueError(f"Existing output is not a valid curator journal (line {n}): {error}") from None
    return existing, raw


def _encoded(rows):
    return "".join(json.dumps(row, ensure_ascii=False, allow_nan=False, separators=(",", ":")) + "\n"
                   for row in rows).encode("utf-8")


def _atomic_write(path, data, original):
    if path.exists():
        if original is None or path.is_symlink() or _read_limited(path, MAX_JOURNAL) != original:
            raise ValueError("Curator output changed while importing; retry in one process")
    elif original is not None:
        raise ValueError("Curator output changed while importing; retry in one process")
    if len(data) > MAX_JOURNAL:
        raise ValueError("Combined curator journal exceeds the size limit")
    tmp = None
    try:
        with tempfile.NamedTemporaryFile(mode="wb", dir=path.parent, prefix=".csc-import-", delete=False) as f:
            tmp = Path(f.name)
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
    finally:
        if tmp is not None:
            tmp.unlink(missing_ok=True)


def import_packages(dataset, package_paths, out):
    """Validate and merge explicitly supplied packages into a private journal.

    Exact duplicate contributor/item rows are idempotent. Conflicting labels or
    permission changes fail closed. Never import into a live server journal.
    One import lock per output avoids competing curator writers.
    """
    from analyze import load_manifest
    from server import compute_study_digest

    package_paths = [Path(p) for p in package_paths]
    if not package_paths:
        raise ValueError("Supply at least one contribution package")
    output = Path(out)
    if output.suffix.lower() != ".jsonl":
        raise ValueError("Curator output must end in .jsonl")
    if not output.parent.is_dir():
        raise ValueError("Curator output directory must already exist")
    if output.is_symlink():
        raise ValueError("Output must not be a symlink")
    inputs = [Path(dataset), *package_paths]
    if output.resolve() in {p.resolve() for p in inputs} or any(output.exists() and output.samefile(p)
                                                              for p in inputs):
        raise ValueError("Curator output must not overwrite an input file")
    # Bind against the same snapshot used to obtain IDs.
    snapshot = _read_limited(dataset, MAX_MANIFEST)
    items = load_manifest(dataset, snapshot)
    study = compute_study_digest(dataset)
    if _read_limited(dataset, MAX_MANIFEST) != snapshot:
        raise ValueError("Study manifest changed during verification")
    valid_ids = set(items)
    # Validate packages before opening any output. Their contents remain local.
    accepted = []
    for path in package_paths:
        package = _json(_read_limited(path, MAX_PACKAGE))
        accepted.append(validate_package(package, study, valid_ids))

    lock = output.with_name(output.name + ".curator-lock")
    try:
        fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    except FileExistsError:
        raise ValueError("Curator output is already locked; use one import process at a time") from None
    try:
        os.close(fd)
        existing, raw = _existing_rows(output, study, valid_ids)
        added, duplicates = 0, 0
        stamp = dt.datetime.now(dt.timezone.utc).isoformat()
        for contributor, permission, selected in accepted:
            reviewer = "contribution-" + contributor
            for uid, (a, b) in sorted(selected.items()):
                key = reviewer, uid
                if key in existing:
                    prior = existing[key]
                    if (prior["a"], prior["b"], prior["consent"]) != (a, b, permission):
                        raise ValueError("Conflicting repeated contribution or changed consent; resolve manually before import")
                    duplicates += 1
                    continue
                existing[key] = {"reviewer": reviewer, "id": uid, "a": a, "b": b, "timestamp": stamp,
                                 "study": study, "source": SOURCE, "timestamp_origin": "local_import",
                                 "consent": dict(permission)}
                added += 1
        if added or raw is None:
            data = _encoded(existing.values())
            _atomic_write(output, data, raw)
    finally:
        lock.unlink(missing_ok=True)
    return {"study": study, "packages_read": len(accepted), "imported_pairs": added,
            "duplicate_pairs_ignored": duplicates, "total_pairs": len(existing),
            "output_scope": "Private analytical journal. Not a server journal or permission to train; do not publish raw rows."}


def main(argv=None):
    cli = argparse.ArgumentParser(description=__doc__)
    sub = cli.add_subparsers(dest="command", required=True)
    imp = sub.add_parser("import", help="Locally merge voluntarily supplied contribution packages")
    imp.add_argument("--dataset", required=True, help="Exact local study manifest")
    imp.add_argument("--package", required=True, action="append", help="Contribution JSON file; repeat to merge multiple files")
    imp.add_argument("--out", required=True, help="Separate private curator JSONL journal (never a live ratings log)")
    args = cli.parse_args(argv)
    try:
        result = import_packages(args.dataset, args.package, args.out)
        print(json.dumps(result, indent=2))
    except (ValueError, OSError, UnicodeError, RuntimeError) as error:
        cli.exit(2, f"speech-check contribution: {error}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
