# Local paired-model regression gate

A successful analytics report is not a quality pass. This opt-in, deterministic gate reuses Speech Check's existing **study/audio digest, analyzer parser and paired metrics** and adds a frozen assignment and operator-defined release policy. It is not a model trainer, an automatic pronunciation judge, a public CI service, or proof of native pronunciation.

The gate uses the paired-manifest bridge and the exact adjacent core importer, validator, server and analyzer. It requires no additional packages, engine models or external network access.

## Measured mechanical trial (PowerShell)

Run from the extracted source directory. All example WAVs are fabricated non-speech PCM and all labels below fabricated: **never use as language-quality evidence or training data**.

```powershell
$trial = Join-Path $env:TEMP ("csc-gate-" + [guid]::NewGuid().ToString("N"))
python -B make_gate_mechanics_example.py --out $trial --case protected-regression
python -B speech_gate.py --dataset "$trial\study\manifest.json" --ratings "$trial\fabricated-ratings.jsonl" --policy "$trial\gate-policy.json" --provenance "$trial\comparison-provenance.json" --out "$trial\private-gate-result.json" --quiet
$LASTEXITCODE
```

Expected **exit 1 REGRESSION_FAIL**: one fabricated gain balances one fabricated regression, net delta is zero, but the regression affects a protected control and blocks.
Use a *new* trial directory and `--case pass` for exit 0, or `--case all-skip` for exit 3. Do not mix these with a real review. Gate stdout always contains only the status and fixed reason-code names.

## Real local workflow

1. Prepare an immutable paired dataset using the existing importer or the new bridge. Both versions use the exact same **canonical written display** and explicit target span; technical synthesis changes are recorded separately. Keep the actual authorized WAVs and manifest local.
2. Before revealing any ratings, freeze the **expected assignment** (one adjudicated reviewer identifier and exact full item-ID set), the protected baseline-correct controls, explicit policy thresholds and exact pinned comparison provenance.
3. Collect human blind paired assessments within this same exact study. Export the **sealed canonical** JSONL, one final row per assigned item. Missing rows may be valid but insufficient according to policy. For multiple reviewers, adjudicate explicitly before gate entry; do not pool pseudonyms as independent people.
4. Run the gate on explicitly selected, stable local files. A nonzero exit blocks your release script. A zero exit is only a recommendation that this chosen frozen benchmark met its declared policy; the final release remains a separate human decision.

```powershell
python -B speech_gate.py --dataset C:\private\study\manifest.json --ratings C:\private\locked-answers.jsonl --policy C:\private\gate-policy.json --provenance C:\private\comparison-provenance.json --out C:\private\fresh-private-gate-result.json --quiet
if ($LASTEXITCODE -ne 0) { throw "Local paired review gate did not pass; do not release automatically." }
```

### Policy and provenance

The **study fingerprint** is the shared server digest (ordered literal text, IDs, spans and exact WAV contents), **not merely the raw manifest-file SHA-256**. Compute it locally using the unchanged `server.compute_study_digest(dataset)` before review, or cross-check the already-bound canonical export. The gate recomputes it twice and rechecks input snapshots. The policy's `comparison_provenance_sha256` is the SHA-256 of the **exact bytes** of the separate provenance JSON file (including its serialization). Never print those private hash bindings in public logs.

Exact private policy schema (illustrative values; replace placeholder hashes/IDs and choose thresholds **before** review):

```json
{
  "schema_version": 1,
  "kind": "private-speech-regression-policy",
  "expected_study_sha256": "<actual 64 lowercase hex>",
  "comparison_provenance_sha256": "<actual exact provenance-file SHA>",
  "predeclared_policy": true,
  "assignment": {
    "reviewer": "local-adjudicator",
    "item_ids": ["one", "two", "three"],
    "sealed_canonical": true
  },
  "protected_item_ids": ["one"],
  "thresholds": {
    "min_recorded_fraction_bps": 10000,
    "min_evaluable_pairs": 3,
    "min_paired_coverage_bps": 10000,
    "max_any_skip_fraction_bps": 0,
    "max_a_skip_fraction_bps": 0,
    "max_b_skip_fraction_bps": 0,
    "min_paired_net_delta_bps": 0,
    "max_regressed_pairs": 1,
    "max_regressed_fraction_bps": 3334,
    "min_protected_controls": 1,
    "permitted_protected_regressions": 0,
    "protected_must_be_evaluable": true
  }
}
```

All threshold fields shown are explicit and mandatory; optional `min_relative_error_reduction_bps` may be added when relative change is genuinely intended. Integers only. Basis points: 10000 = 100%; thresholds/cross-products are exact integer comparisons, no floating-point boundary decisions. `min_paired_net_delta_bps` and relative threshold allow signed −10000 to 10000. Count thresholds are bounded by assignments, minimum evaluable ≥1. All listed protected controls must have confirmed baseline-correct and binary paired evidence in v1; `protected_must_be_evaluable` must be true. This release-gate profile also requires integer `permitted_protected_regressions: 0`; any nonzero value is invalid. No aggregate gain can override even one confirmed protected regression. Unknown/duplicate fields, missing assignment IDs, impossible thresholds, or wrong study/provenance binding are invalid. An explicit empty protected subset is allowed only with zero minimum/allowance; never present it as protected-control evidence.

Provenance is explicit operator-attestation, not cryptographic proof that a named model generated a WAV, not an external source-rights assessment, and not proof of when the policy was authored. Use the actual model revision/checkpoint label and synthesis configuration/seed-schedule fingerprints, and preserve the original private policy/provenance before review. No post-hoc policy tune to let a failed held-out study pass.

```json
{
  "schema_version": 1,
  "kind": "private-paired-comparison-provenance",
  "study_sha256": "<actual study digest>",
  "evidence_kind": "sealed-human-adjudicated",
  "operator_attestation": true,
  "versions": {
    "a": {
      "role": "baseline",
      "model_revision": "<actual pinned baseline revision>",
      "synthesis_config_sha256": "<64 lowercase hex>",
      "seed_schedule_sha256": "<64 lowercase hex>"
    },
    "b": {
      "role": "candidate",
      "model_revision": "<actual pinned candidate revision>",
      "synthesis_config_sha256": "<64 lowercase hex>",
      "seed_schedule_sha256": "<64 lowercase hex>"
    }
  },
  "intended_change": "Describe the comparison prospectively",
  "source_scope": "Operator-selected authorized local evaluation scope",
  "target_scope": "Only the highlighted spans"
}
```

Optional `heldout_description` is a private operator-described scope, not independence proof. The example generator uses `synthetic-mechanics`, never the human class. The gate cannot determine if labels actually originated from human listeners.

Canonical ratings JSONL rows require exactly reviewer/id/timestamp/study/revision/a/b, with optional note/note_a/note_b. The existing canonical export supplies these. Revision must be a positive integer; a later final revision is allowed. Timestamp has a timezone; labels are `correct`, `incorrect`, `skip`. Do **not** pass an append journal with duplicate reviewer/item entries or raw blind mapping. Duplicate rows, even identical, mixed/wrong/unbound rows and unexpected assignment are invalid. Empty valid study evidence is insufficient, not a pass.

## Decision and privacy

Let K = expected, L = recorded, E = pairs with both binary judgments, S = any recorded skip. Record/paired coverage use L/K and E/K. Any, A, and B skip limits use K, not only observed records; missing is separately accounted. G = A incorrect/B correct, R = A correct/B incorrect, CC = both correct, II = both incorrect. E = G+R+CC+II. The paired net delta is (G−R)/E; if explicitly requested, relative error reduction is (G−R)/(G+II) and undefined if the baseline has no errors. No skip is a pronunciation error; no independent per-model rate is compared with unequal denominators.

- **0 PASS**: every applicable coverage, protected and quality threshold passes.
- **1 REGRESSION_FAIL**: any confirmed protected regression (the required allowance is zero, even if other rows missing), or quality threshold fails when there is adequate evidence.
- **3 INSUFFICIENT**: missing/skip/coverage, no evaluable pairs, unresolved protected control, or undefined required relative baseline denominator. Aggregate quality thresholds remain unevaluated when evidence is insufficient. A hard protected regression still blocks.
- **2 INVALID_INPUT**: malformed/unknown/duplicate/unbound/mismatched input, bad policy/provenance, mutation, I/O or output error. No aggregate success file.

Optional `--out` writes only a **private** versioned aggregate allowlist: status/reasons, scope classification, counts, denominator-aware matched fractions, protected counts and named threshold booleans/null. It emits no target text, IDs, reviewer names, raw notes, paths, audio/model names or study/model/source hashes, and uses a fresh JSON path. Output is staged fully in the same directory and committed via an exclusive local hard link; if that filesystem does not support hard links, omit `--out` for status-only CI or choose an appropriate private local filesystem. Nothing is overwritten; invalid data does not produce a success file. No network, upload, publication permission, remote CI deployment or model change.

Even aggregate counts may identify a small study. Actual user/maintainer speech evidence belongs on their authorized local/private runner with separate rights/consent. Public repository CI should use fabricated mechanics-only fixtures, never private speech, logs, manifests, models, candidate outputs, contribution packages, raw analyzer reports, or secrets. Exit 0 is not a public claim or authorization.

## Regression tests

```powershell
python -B -m unittest -v test_speech_gate.py
```

Tests cover pass, insufficient skip/empty/missing, protected failure despite positive net, independent unprotected threshold failure, wrong binding/edited WAVs, unbound/duplicates/unexpected IDs, impossible policy, exact private aggregate redaction, atomic no-overwrite output, and all four actual CLI exit/status codes. Synthetic tests only.
