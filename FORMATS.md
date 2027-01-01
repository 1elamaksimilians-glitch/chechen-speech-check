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

## Optional automatic feedback transport (v0.2.4-alpha local prototype)

This schema version 1 is separate from the v0.2 manual contribution package, private reviewer journal, and offline ASR transcript adapter. It only operates if the sender is explicitly configured for the local collector and the participant consents to future saved feedback. The HTTP transport is a loopback-only bearer-authenticated POST to `/v1/events`, not a public network API. See [feedback flow, privacy and synthetic quickstart](FEEDBACK.md). The collector config is private and stores a local manifest path, exact study digest and per-study generated secret; it is not an interchange file to publish. Do not share the sender outbox DB or collector DB.

A rating event contains exactly these keys:

| Field | Meaning |
| --- | --- |
| `schema_version`, `kind` | 1, `rating` |
| `study`, `contributor`, `item_key` | Exact study digest and study-scoped pseudonymous contributor/item keys, each 64 lowercase hex characters; no raw manifest ID or raw client key |
| `revision` | Positive integer for the saved item decision (at most 2³¹-1) |
| `a`, `b` | Canonical independently assessed take verdicts, each `correct`, `incorrect` or `skip`. Both values must be present; uncommitted partial drafts do not become events. |
| `consent` | Object with version 1, `private_analysis: true`, and explicit boolean `public_aggregates` permission. |
| `event_id` | 64 lowercase hex content-addressed SHA-256 identifier computed according to the implementation's canonical event serialization, excluding event_id itself; this is deduplication, not cryptographic proof of a real person's identity. |

The strict schema contains no text, audio, free notes, source filenames or raw reviewer identifiers. An accepted newer revision supersedes the earlier item decision; duplicate events are idempotent; stale or conflicting revisions and conflicting consent are rejected. Sender consent is scoped to the study, configured recipient and participant; a separately enabled scope produces a new contributor pseudonym. Pseudonym counts cannot establish distinct people. The local queue state adjacent to the rating journal and the config remain private and are not wire artifacts. A skip stays a skip; paired quality comparisons exclude any pair with a skipped side. The collector records its own receipt time, not the original time of the listener's judgment.

A separate explicit removal event has `schema_version: 1`, `kind: revoke`, `study`, `contributor`, `event_id`, and `consent` version 1 with both booleans false. It contains no item verdicts. The collector removes active ratings and prior rating-event hashes for that contributor and keeps a revoked-key tombstone; a delayed rating cannot reactivate it. Stop locally first, then request removal explicitly and wait for accepted or duplicate acknowledgement. Prior exports, backups or copies cannot be recalled automatically.

The private collector export maps hashed items back to exact local manifest IDs and retains revision, source, consent and receipt provenance for local analysis. `--aggregate-permission-only` only filters raw rows by separate permission; it is not an anonymized report and is not public-safe by itself. A current private report reads the latest accepted active feedback directly from the collector DB. `adaptive.py report` also recomputes from an explicit local journal/snapshot; results are descriptive experimental rankings for exact matched items, not universal pronunciation rules. Only explicit `select-preview --experimental` can select an existing local WAV candidate, and it abstains for insufficient or conflicting evidence. Neither report nor preview modifies model weights.

## Private training curation queue

`training_candidates.py` is a private, offline **advisory curation** gate for fully reviewed ASR transcript outputs; it rejects word-level A/B ratings as training inputs. It does not open a voice model, train, copy speech or transcripts into its report, or make rights claims on behalf of an operator.

Inputs are the exact ASR review manifest and matching WAVs, two or more private human-transcript journals, a distinct operator-attested rights manifest and a frozen source-group split policy. Use `--purpose asr` or `--purpose tts`; `--book-only` adds a strict matching ebook/audiobook source requirement if applicable. Two distinct agreeing full-transcript reviewer identifiers are required for an advisory candidate, but identifiers do not establish truly independent people or native competence.

Rights root: UTF-8 JSON with `schema_version: 1`, `kind: training-curation-rights`, `study`, and `items`. For each item use exactly:

- `id`, `audio_sha256`, `source_group`, `start_ms`, `end_ms`: match the review manifest.
- `operator`, `checked_at` (timezone-aware ISO 8601), `evidence_ref`: private responsible-operator/evidence references, not published proof.
- Explicit Booleans `source_rights_verified`, `speaker_consent_verified`, `asr_training_permitted`, `tts_voice_training_permitted`, `withdrawn`, and `ebook_audiobook_match_attested`. A program checks those declarations, not the underlying legal/ethical evidence.
- `speaker_group`, `source_pair_ref` (nullable private references), `source_kind` (ebook_audiobook, other_audio, video_reference, or unknown).

Split root: `schema_version: 1`, `kind: training-curation-split`, `study`, `groups` with `source_group` and `split` (candidate_pool, development, holdout, excluded), `protected_source_groups`, and `protected_audio_sha256`. A protected/development/holdout source cannot enter the advisory candidate pool; the tool checks for leakage within the supplied metadata. In book-only mode a represented ebook/audiobook pair with a protected source group must itself be excluded; a video reference is not eligible. The actual matched audio and transcript still require human verification.

Output: a new private JSON queue, kind `private-training-curation-queue`, with candidate-for-manual-admission flags, exclusion reasons and aggregate summary. All entries remain `training_eligible: false`, `admitted_training_items: 0`, `training_started: false`, `model_weights_changed: false`. Use the queue only for a separate, explicitly authorized review of candidate suitability. Do not send it to the feedback collector, publish private IDs or treat this tool as an automatic dataset builder. Separate speaker permissions and source evidence, independent native review and real held-out quality checks are preconditions for any later training.

## Private book punctuation baseline

This optional text-only baseline accepts a private JSON manifest with rights-cleared whole texts. Each `source_group` is a distinct, opaque whole-book grouping chosen before evaluation. No real book files are shipped. Example schema with a placeholder digest (replace it with the actual SHA-256 of your authorized UTF-8 text):

```json
{
  "schema_version": 1,
  "kind": "private-punctuation-books",
  "books": [
    {
      "source_group": "book-01",
      "text": "book-01.txt",
      "sha256": "<64 lowercase hexadecimal characters>",
      "private_text_asr": true
    }
  ]
}
```

The example shows one entry; evaluation requires at least three independently grouped whole books. Each text is a local relative path (no path escapes), maximum 16 MiB, strictly UTF-8. Duplicate texts are refused. `private_text_asr: true` is an explicit declaration for this private purpose, not proof of rights or permission to train/release. Default candidate gate: minimum three examples, two distinct source groups, score 0.85. Evaluation leaves one whole group out at a time and reports aggregate mark precision/recall/F1, with no source identifiers or learned contexts in the report. It assumes correct word boundaries, not speech-recognition quality. Keep results private until authorized.

`suggest` reads a separate private transcript file and writes to a new private JSON outside the application source. The output retains original text, proposed candidate, exact insertion offsets, evidence, and a required human review flag. It never replaces words or case, deletes existing punctuation, guesses final punctuation, or persists learned contexts/model weights. A candidate may have zero insertions; no quality improvement follows. Review against the underlying audio. Do not publish the books, raw transcript, or learned evidence.

## Developer-only paired import and optional receipts

The [paired-manifest bridge](PAIRED_MANIFEST_BRIDGE.md) accepts exact fields: UTF-8 JSONL objects or CSV rows **id,text,audio_path** per engine. A separate TSV/CSV/JSONL target file has **id,target_start,target_end**: zero-based Unicode codepoints, end exclusive. Every ID/text matches literally across both manifests; no fuzzy matching or Unicode normalization. Input paths are ordinary relative local PCM WAVs under each declared source root. The standard resulting study manifest and audio retain existing schema 1. Its private **bridge_receipt.json** carries exact ID/target, file/text/PCM hash and provenance bindings and must remain local. The default CLI status is ASCII aggregate-only; explicit private details include output path/bindings.

The optional **private-tester-receipt** JSON schema 1 uses only software version/OS family, tester-selected evidence classification, optional tester-reported elapsed seconds (null if absent), coverage and matched aggregate counts. No raw identifiers, audio, text, notes, paths, source/study hashes or exact timestamps; small aggregates can still disclose information. Explicit local creation consent is not publication permission.

[Regression gate policy/provenance](REGRESSION_GATE.md) are exact private schema 1 documents, frozen before review. Expected assignment is one adjudicator and exact item set; canonical sealed JSONL is one current row per assigned ID (unbound/duplicates/raw blind mapping refused). Both binary takes determine G/R/CC/II and paired coverage; skip/missing excluded. Protected controls require baseline-correct binary evidence and exactly zero regressions. Gate exit status 0 pass, 1 regression/quality fail, 2 invalid/binding/I/O, 3 insufficient. Optional aggregate output contains only status/reason codes, counts and denominator/threshold facts: no raw ID/text/audio/note/path or model/study hash. No output is a model-wide quality or authorization certificate.
