# Changelog

Dates and version numbers refer to the software, not a released speech model.

## Release numbering policy

Public tags preserve the exact software version and source they identify. The original v0.2.0-alpha tag remains immutable. The v0.2.1-alpha Windows fix precedes the v0.2.2-alpha feedback/retest features and the v0.2.3-alpha contextual-input tools; v0.2.4-alpha adds developer workflow tools. Publish versions separately, with exact version labels and hosted tests; do not infer a trained model or public user data from a software tag. Earlier internal archives remain unchanged.

## v0.2.4-alpha - paired import and private developer checks

- Carry forward the v0.2.3-alpha fix for the Windows feedback-collector early-rejection socket race found in the v0.2.2-alpha tag CI: send and flush the complete response, half-close the send side, and discard only bounded pending transport bytes. Rejected requests are not parsed or ingested. Added split-body and withheld-body regression coverage; no model changes.
- Prepare a blinded comparison from two ordinary CSV/JSONL render manifests and exact target offsets using the existing importer. Dry-run creates no output; input integrity, literal Unicode, path/deduplication and fresh-output constraints are explicit.
- Optional local tester receipt contains bounded verification/aggregate counts with explicitly reported timings; no automatic publication consent or raw identifiers.
- Optional local regression gate uses sealed exact assignments, paired analyzer evidence, explicit thresholds and zero protected regressions. Insufficient/missing/skip is distinct from a fail; no model-wide accuracy, human-authenticity or linguistic guarantee.
- CLI diagnostics are redacted; portable adjacent-only core and synthetic mechanics examples; no dependency or model download, no UI redesign, network upload or weight change.

## v0.2.3-alpha - contextual pronunciation and spacing features

- Explicit, model-revision-scoped pronunciation input previews preserve the canonical display text; candidates are disabled by default, context and status must be explicit, overlaps are rejected, and output remains private. No automatic production rule or acoustic model training.
- Optional local MMS-TTS single-WAV exact-preview flags compute the actual model revision, preserve the original display input, require explicit local review scope, check rule/model integrity and refuse no-token-change interventions. Baseline remains the default. No trained weights or public user data.
- Discover private candidate word joins/splits or shifted boundaries from exact spacing discrepancies between written text and existing ASR hypotheses. Rank observations for native review, not auto-correction; preserve letters and original display.
- Preserve the original written/transcript data and distinguish contextual TTS-input hypotheses from ASR transcript correction. The goal is to support real human A/B confirmation and follow-up on independent contexts, never global misspelling or an automatic accuracy claim.

## v0.2.2-alpha - opt-in feedback and retest features

- One-command quickstart with an available loopback port, optional Windows launcher, private default journal and no installation or feedback by default. Simpler native-speaker onboarding: a quick one-take-at-a-time review with three verdict buttons and automatic pair save/advance; advanced review tools remain available. Local review remains the default; optional study-scoped future feedback requires explicit consent, with separate aggregate-publication permission.
- Local sender outbox and loopback collector for minimal hashed/revisioned paired decisions. Local saving is independent of delivery; retry and withdrawal states are distinct. No recording, source text or notes are sent through this path.
- Collector status/private exports and an on-demand latest-feedback candidate ranking and retest workflow; explicit experimental preview of existing local candidates, conflict/insufficient-evidence abstention, no automatic promotion.
- Document the product and learning plan, privacy boundaries, and a synthetic local feedback workflow. Historical pilot numbers remain distinct from independent adoption, language quality or model training.
- Optional offline local MMS-TTS preparation/single baseline, a simple local browser Speak page, and MMS-ASR suggestion adapters for pre-provisioned compatible licensed weights. No model files or dependencies bundled; no automatic weights training or promotion.
- Add optional source-separated book text punctuation suggestions and whole-book holdout evaluation. Words/case and existing punctuation are preserved; no grammar/ASR correction or training claim, and no book corpus is included.
- The separate offline ASR transcription correction form remains private. An optional full-transcript curation queue adds manual rights/consent and split checks for future ASR/TTS research, including a book-only path. It admits no training items and does not change model weights.

This is experimental software, not a hosted service or an improved speech model. The release checklist records actual local verification separately from eventual hosted CI and external use.

## v0.2.1-alpha - Windows overload bugfix

- The [first public CI run](https://github.com/1elamaksimilians-glitch/chechen-speech-check/actions/runs/53054474115) caught a connection-aborted failure on both Windows runners when the server was deliberately saturated; both Ubuntu runners passed. Tracked in [issue #4](https://github.com/1elamaksimilians-glitch/chechen-speech-check/issues/4). Earlier local passes did not establish an all-platform pass.
- Keep the limit of eight normal request workers. Reject excess connections without creating another worker: consume a bounded request prefix, send HTTP 503 with Retry-After, half-close the response direction and briefly, boundedly drain remaining input before closing. A client that disconnects or does not cooperate may still see a closed socket instead of a response. Overload handling does not process a rating or contribution.
- Retain the strict 503 expectation for an ordinary request under saturation, check after an excess client disconnects or stalls, and check worker recovery. Test verified audio spooling separately; the earlier regression is not dropped.
- No changes to the pronunciation/ASR workflow, study or contribution formats, model behavior, licensing or release data boundary.

See [release verification](RELEASE_CHECKS.md) for actual local and hosted evidence. The subsequent hosted patch matrix passed on Windows and Ubuntu, with both tested Python versions; the earlier tag is unchanged. The previous published tag is retained.

## v0.2.0-alpha - [published experimental prerelease](https://github.com/1elamaksimilians-glitch/chechen-speech-check/releases/tag/v0.2.0-alpha)

- Improve the review interface with target search, filters, item navigation, optional keyboard controls, playback-start checks and separate per-take notes. A playback check does not verify human attention.
- Strengthen study and journal integrity: exclusive local lock, stale revision rejection, bounded PCM verification, and compatible non-destructive v0.1 journal reading.
- Add private report and follow-up views, matched denominators, net delta, disagreement/context warnings, and scope-aware review queues. No automatically inferred pronunciation correction.
- Add explicit local contribution preview/download and curator import with consent, study-scoped pseudonyms and hashed item keys. Identical repeats are idempotent and conflicts rejected. Reports remain private; no automatic public aggregate export or training.
- Share validation across local import, server and analysis; provide a text-only candidate diagnostic and optional precomputed-ASR transcript review adapter and offline human correction form without live recognition or training.
- Report the historical single-recording pilot and a separate small negative internal A/B result without claiming general improvement or adoption. Document optional independent model-development research.
- Add community guidance, format contracts, release gates, and CI checks.

See [release verification](RELEASE_CHECKS.md) for what has actually been checked. The project is experimental and not a hosted service.

## 0.1.0 — unpublished internal candidate

- Local blind review of matched WAVs with Unicode target offsets, independently rated takes and optional notes.
- Local JSONL ratings, report generation, strict study binding, and dataset import.
- Synthetic non-speech demo; staged public-release boundary; initial Windows tests and local browser smoke tests.
- No public distribution, real independent adoption, certified pronunciation, or model training.
