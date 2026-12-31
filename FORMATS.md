# Local interchange formats

These are schema version 1 formats used by the 0.2 candidate. The HTTP API is local, experimental, and not a public network API. Adapters should target the file interfaces first.

## Study manifest

See the [example and import instructions](README.md#2-compare-your-own-speech). The required fields are `schema_version` (1) and `items`; each item carries a unique nonblank printable `id` (1–120 Unicode code points), `text` (1–16,000 code points), zero-based inclusive `target_start` and exclusive `target_end`, `audio_a`, and `audio_b`. Use the exact input text and ensure the span does not split combining marks. PCM WAVs must be nonempty and complete, with portable relative paths inside the manifest folder. Up to 10,000 items; manifest maximum 8 MiB; each WAV maximum 128 MiB.

In the TSV importer, portable filename stems are limited to ASCII letters, digits, underscore and hyphen, begin alphanumerically, and cannot use reserved Windows names or case duplicates. The output directory must be new and outside the source repository. Use prior permission to process and compare the underlying recording/text.

Model identities are the study operator's private A/B assignments. The interface hides that mapping until an unblinded report/export. Maintain an independent study record of model revisions and synthesis settings. Changed audio/text/offsets/order require a new study journal. Do not change files while the server is using them.

## Private rating journal and canonical raw export

The local journal is append-only UTF-8 JSON Lines. Its canonical verdict keys are `a` and `b`, each `correct`, `incorrect` or `skip`. Rows identify the `study` digest, the reviewer pseudonym, and the item `id`. The server records time, presentation mapping and sequential revisions; context note and per-take notes can be present. The browser raw export contains the latest canonical rows for that reviewer, without the left/right mapping. It may still reveal private notes; do not treat it as an anonymous public file.

The server journal has a local advisory lock. Stop the server before backups, restore or other journal management. Do not use the curator importer to update a server journal. Compatible version 0.1 rows lacking revisions are read without a destructive history rewrite. Legacy unbound rows can only be separately analyzed as unverified. A reviewer pseudonym is not authenticated identity or proof of a unique speaker.

## Review report

The local JSON report contains:

- `coverage`: manifest items, rated/unrated items, reviewer identifiers, latest rows, superseded rows, complete pairs and skip-only items.
- `overall.models`: independent A/B correctness, incorrect and skip totals and denominators.
- `overall.paired`: evaluable same-pair sample, improvements, regressions, both-correct, both-incorrect and excluded skips; matched rates and net delta.
- `by_target`, `by_item`, `reviewer_disagreement`, `span_warnings`, `review_queue`: descriptive context/error/disagreement findings and proposed follow-up items, not an automatic correction rule or significance test.
- `dataset_binding`: whether the active study digest is verified. Reports on unbound data are explicitly unverified.

An unknown fraction when there are no qualifying decisions is null. A net delta on the same decided pairs is (improvements minus regressions) divided by those pairs. Raw reports can expose text cues and IDs; keep reports private. These are engineering and descriptive human-review metrics, not scientific proof of independence or model quality.

## Voluntary contribution package

The separately downloaded JSON package has precisely these top-level keys:

| Field | Meaning |
| --- | --- |
| `schema_version` | 1 |
| `kind` | `chechen-speech-check-contribution` |
| `study` | Exact study SHA-256 digest |
| `contributor` | Study-scoped pseudonymous key; not an authenticated or unique natural person |
| `consent` | Object with version 1, `private_analysis: true`, and explicit boolean `public_aggregates` permission |
| `items` | Explicitly selected eligible objects containing only study-scoped `item_key` (SHA-256 of the item ID scoped to this study), `a` and `b`; both verdicts must be binary, not skipped |

No sentence, audio, raw reviewer ID, notes, or original review time are in the package. A digest and hashed item key can still be linked to the study; predictable item IDs may be guessed, so hashing is not guaranteed anonymization. Raw manifest IDs are not included. Downloading is local, not submission or upload. Do not infer publication or training consent from the package.

The curator imports voluntary packages into a **separate private journal** against the exact locally held authorized manifest and WAV content. Import validates the package and study; repeated unchanged contributor/item rows are idempotent and conflicting judgments/consent are rejected rather than overwritten. Curator rows preserve the consent, source and local-import timestamp provenance. The existing analyzer can compute private statistics on the curator journal. There is no automatic public-safe aggregation or publication pipeline in this release. Future public aggregate use requires a distinct consent and disclosure-risk review; raw ratings are not authorized for publication.


## Optional pronunciation candidate diagnostic

`pronunciation.py` accepts `--text` or `--text-file` (UTF-8), optional `--target-start` / `--target-end`, optional local `--rules` JSON and `--plan-commas`. It outputs JSON with the original text unchanged, normalization candidates/warnings, exact contextual rule candidates and proposed punctuation boundary checks. A local rule file is schema version 1 with a `rules` array; each rule has a unique ID, target, left/right adjacent context, replacement, status and provenance. Status candidate, approved or owner_reviewed may propose variants; reference_only and rejected do not. At least one exact adjacent context is required and conflicting replacements are reported, not automatically selected. No candidate is an acoustic finding or an authorized linguistic correction. Use matched audio evaluation before adopting anything.

## Optional transcript review adapter

This separate local adapter accepts precomputed ASR hypotheses and preserves the three different layers: recognizer output, explicit human decision, and separate future dataset admission. It performs no inference. Keep inputs and outputs outside the application repository.

Source manifest: UTF-8 JSON with `schema_version: 1`, `kind: asr-transcript-suggestions` and `items`. Each item has exactly the fields `id`, `audio` (relative PCM WAV path), `source_group` (pseudonymous identifier), `start_ms`, `end_ms` (source-relative bounds for a pre-segmented clip of 0.25–30 seconds), `domain` (conversation, book, unknown), `preferred_model` (a supplied model or null), `suggestions` (1–16 distinct-model objects), and `rights`. A suggestion has `model`, `revision`, `text`, and `confidence` (finite 0–1 or null, not a calibrated guarantee). The rights object requires separate boolean keys `private_review`, `training_use`, `redistribute_audio`, and `publish_derived_model`. Only true private-review permission admits a clip to this local task; the code cannot independently confirm a rights declaration.

For illustration only, a fabricated input item for a 500 ms synthetic fixture (not a real speech benchmark):

```json
{
  "schema_version": 1,
  "kind": "asr-transcript-suggestions",
  "items": [{
    "id": "sample-01",
    "audio": "clip.wav",
    "source_group": "source-a",
    "start_ms": 1500,
    "end_ms": 2000,
    "domain": "conversation",
    "preferred_model": null,
    "suggestions": [
      {"model": "model-a", "revision": "r1", "text": "first suggestion", "confidence": null},
      {"model": "model-b", "revision": "r2", "text": "second suggestion", "confidence": null}
    ],
    "rights": {"private_review": true, "training_use": false, "redistribute_audio": false, "publish_derived_model": false}
  }]
}
```

The `prepare` output is a study-bound `asr-transcript-review` manifest containing validated, hashed WAVs; it must be placed beside the source manifest so relative audio paths remain valid. The offline `web/asr_review.html` form locally checks selected audio files against the review's WAV hashes and produces compatible answers JSON; progress is held in the open page until the user saves it. It makes no upload. Alternatively, the `template` output has kind `asr-transcript-answers`, a study ID, reviewer pseudonym and answers with exactly `id`, `status`, `selected_model`, `human_text`. Initially all are pending with null selected model and text. A confirmed answer requires exact equality with the selected recognizer suggestion; corrected permits an explicit human transcription, with optional model provenance. Pending, skip, unclear and disfluent must have null selected model and text; they are never training examples. For these statuses the ingest output omits pending and retains the other explicit non-transcript decisions.

`ingest` validates the unchanged study and human answers and writes a new private JSONL record set, retaining model revision, source group, audio hash, rights declarations and `training_eligible: false`. Every output must be a new file, not overwrite a prior form or dataset. No API upload, automatic acceptance, automatic speech-model update, or public-data export.
