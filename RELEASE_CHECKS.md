# v0.2.4-alpha corrected release candidate: Windows transport regression check

The published v0.2.2-alpha main CI passed, but its separate tag CI showed a Windows/Python 3.13 socket-abort error in the collector HTTP 429 test: [tag CI result](https://github.com/1elamaksimilians-glitch/chechen-speech-check/actions/runs/53212999230). Independent Windows/Python 3.13 repetition of the unpatched test reproduced one matching error in 80 runs; the tag is preserved and this failure is not hidden.

The correction flushes the complete rejection response, half-closes the send direction, and discards at most 16 KiB of unread transport input for at most 0.25 seconds. The collector does not parse or ingest rejected input. The rate limiter and normal event checks remain unchanged. Added split-body, multiple early-status, and withheld-body recovery tests.

Patch verification on the corrected 78-file v0.2.3 source: Windows/Python 3.13.15 and Windows/Python 3.11.9 each passed 160 repeated collector checks and the full 209-test suite. These are engineering checks only, not model improvement. The same exact collector and test patch is included in this v0.2.4 candidate; its integrated archive requires its own test matrix. Hosted checks for the exact new candidate must pass separately before tagging.

The following earlier local verification records describe the pre-fix snapshots; their counts are historical, not the current corrected source or a new hosted test.

# v0.2.4-alpha local release candidate checks

Separate local derivative of the exact 78-file v0.2.3-alpha candidate. The earlier archive and published tags remain unchanged. Protocol/schema versions and review layout are unchanged; three developer tools reuse the adjacent existing importer, server and analyzer. This source does not include speech-model weights or private corpus and does not certify linguistic quality. Prior checks below refer only to their indicated versions.

**Local pre-package clean-copy checks:** the 90-file source passed 277 tests with one explicitly skipped ordinary Windows file-symlink creation test on each of Python 3.13.15 (278 discovered, 19.862 s) and Python 3.11.9 (278 discovered, 26.707 s). Junction and hard-link rejection tests passed. Twenty CLI help checks, exact version label, two JavaScript syntax checks, 121 local Markdown links and the explicit 90-file allowlist passed; all six inherited fabricated WAVs remained byte-identical. The new synthetic suites include strict adjacent-core refusal (including an unrelated PYTHONPATH decoy), CP1251 Unicode-path/error redaction, private receipt checks, 0/1/2/3 local gate exits and hard-zero protected regression policy. The final archive and exact clean-extraction recheck are recorded separately in the checksum manifest. These figures are engineering results, not native listening evidence. No hosted CI or unpublished remote action is claimed.

Hosted CI and publication for each exact release commit are separate from these local engineering checks.

# Historical v0.2.3-alpha local release candidate checks

This is a new separate local release candidate derived from internal v04. Only user-visible version strings and documentation are changed from the tested internal source; protocol and data-schema versions remain unchanged. The version-specific CLI/UI/source package must be reverified below. Historical v03 and v04 engineering evidence describes those prior exact local snapshots, not a new hosted test or public release. The separately prepared v0.2.2-alpha source and earlier v03 archive remain unchanged. No public tags are created or renamed here. No new model quality or public release is established by this checklist.

Interim independent local evidence **before integrated adapter validation**: the exact 78-file candidate passed 200/200 standard-library tests on Windows/Python 3.13.15 in 11.610 s, including 18 new scoped-preview and 13 new boundary-candidate tests. All 16 CLI helps, inherited review-app version, both JavaScript syntax checks, 102 local Markdown links and four YAML files passed. Regenerated six synthetic non-speech WAVs and manifest matched the earlier source; bounded credential/personal-path and explicitly private-phrase scan found no matches. The prior v03 source/archive checksums remain unchanged. The documented override CLI and boundary CLI were independently reproduced with dummy strings: disabled/candidate inputs unchanged, explicit exact scoped output separate, wrong digest/context abstained, overlapping rules refused, audit omitted literal texts, and spacing-only candidate output remained unapproved. No private speech or private experimental rule was used. This is a standalone software check, not actual TTS integration or pronunciation quality evidence.

**Integrated local evidence:** final independent exact 78-file clean-copy suite passed 206/206 automated tests in 12.421 s on Windows/Python 3.13.15. The new adapter and scoped-override suites passed 37 tests together (19 adapter, 18 override); the spacing-candidate suite passed 13. These overlap with the full suite, not additional unique tests. All 16 CLI helps, the new `speak` flags, inherited review build identifier, both JavaScript syntax checks, 104 internal Markdown links and four YAML files passed. Demo WAV/manifest regeneration matched the prior synthetic fixtures. A bounded privacy scan of text and Python string constants found no private example, personal path or credential match; the prior v03 source and ZIP hashes remained unchanged.

Independent synthetic adapter integration checked a valid fabricated local model snapshot and fake engine: both enable flags, relative sibling rule-file path, matching actual digest, separate exact-preview WAV/provenance, unchanged display hash and different synthesis input hash, no literal text in provenance, wrong model digest returning original baseline, and single-flag rejection with no file produced. The first additional smoke deliberately used an invalid fabricated vocabulary and was correctly refused; a valid dummy tokenizer fixture passed. The separate boundary CLI was independently reproduced and rejected overwrite. These are engineering checks only.

Separate actual local MMS CPU mechanical smoke, using an independently fabricated temporary experimental rule, verified strict checkpoint loading, valid PCM preview audio, and unchanged model and rule snapshots. The rule was not installed or treated as a native judgment; temporary output was cleaned. Real pronunciation remains unverified. Any private human trial material or results are outside this source; no new candidate is represented as approved or learned. No source corpus, user recording, weights or private rule is bundled.

- [x] Verify explicit contextual pronunciation engine-input preview against a matched model revision, with canonical text/target display unchanged.
- [x] Verify disabled-by-default behavior, candidate-only preview, exact scope and Unicode code-point offsets, literal adjacent context, conflicts and ambiguity refusal, and provenance binding.
- [x] Verify paired synthesis and human-review evidence remain private, with no silent rule approval, no global misspelling, no automatic production changes or weight updates.
- [x] Verify actual integrated optional MMS CLI preview: both enable flags, actual model fingerprint, original unchanged, separate private audit, no-match baseline, changed-rule and identical-token refusal, canonical sibling paths and no source/model path escapes.
- [x] Keep ASR word-spacing/punctuation hypotheses distinct from TTS frontend overrides and from actual book-only aligned training admission.
- [x] Final exact allowlist/UTF-8/links/secret scan, all clean-copy tests, and actual local synthesis smoke evidence. No real private text, audio, ratings, personal IDs, user-originated experimental rule or unapproved statistics in the source.
- [ ] Future linguistic evidence: separate held-out contexts and additional native review, appropriate permission and explicit approval. Not established by an engineering test or one private trial.

**Version-specific v0.2.3-alpha clean-copy recheck:** 206/206 automated tests passed on Windows/Python 3.13.15 in 12.226 s from exactly 78 allowlisted files. Relative to the tested internal v04 source, 67 files are byte-for-byte identical and only 11 version/documentation paths differ; the server and HTML executable/display changes are the version label alone. The server and launcher CLI both returned 0.2.3-alpha, and a real local no-browser launcher served an HTTP page with the same version label and accepted one dummy synthetic rating without feedback consent or a sidecar. All 16 CLI helps, new local MMS preview flags, both JavaScript syntax checks, 104 internal Markdown links, four YAML files, deterministic WAV/manifest regeneration, strict UTF-8 and bounded private-phrase/credential/identifier scan passed. Prior local v03 and v0.2.2 archives and the internal v04 source remain unchanged. The separate archive manifest records byte-level packaging and clean-extraction verification. No hosted v0.2.3 CI or linguistic outcome is claimed.

- [x] Verify the exact version-specific v0.2.3-alpha local source copy; package verification is recorded separately in the checksum manifest.
- [ ] Separate book-oriented native A/B listening and independent new held-out contexts remain pending; no current research result or approved pronunciation rule is claimed.
- [ ] Obtain explicit publication/privacy authorization and run hosted verification. No public deployment or tag is claimed.

# Historical internal v03 / 0.3.0-alpha local development gates

Local development preparation and historical results. The new 0.3 feedback/learning prototype is separate from the earlier public alpha. Local verification does not itself establish hosted CI or authorize collector hosting, external data transfer, or model training.

## What was established in the previous local candidate

- 26 standard-library tests passed locally on Windows/Python 3.13 for v0.1.0.
- Real Chrome smoke checks covered playback, exact Unicode spans, EN/RU controls, saving, export and rejection of stale-session or modified-WAV submissions.
- Six synthetic test tones were distributed locally with the demo, not speech benchmarks.
- A separate internal trial of eight familiar matched speech pairs was rated by one native listener. A was correct 5/8 times and B 1/8 times; 1 improvement, 5 regressions, 0 both-correct, 2 both-wrong. This is negative evidence for B on that small familiar set, not a representative accuracy estimate. No independent adoption is confirmed; private raw ratings and speech are not included.

## Engineering QA for the local v0.2.0 candidate (historical)

- Fresh Windows/Python 3.13 clean-copy test suite, using the exact 50 allowlisted files: **73/73 automated tests passed**. An independent additional audit passed 22/22 failure/privacy integration checks. These are separate checks with some overlapping coverage; do not sum test runs as a count of unique tests.
- End-to-end synthetic A/B integration: WAV responses, two ratings and skip handling, stale revision refusal, canonical raw export, study-bound report, minimal hashed contribution, duplicate-import idempotence and verified curator report.
- Separate local ASR workflow: prepare and bind WAV, blank answer template, explicit confirmation/correction/non-transcript decisions, ingest with provenance and no training-eligible records. Real isolated Chrome tested the offline file-based form, SHA mismatch rejection, chosen hypothesis editing, explicit decisions, save/resume and ingestion. The browser CRLF edge was corrected and exact original suggestion confirmation checked. No HTTP(S) requests occurred in that offline form test.
- Real Chrome verification of the A/B interface covered playback-start controls, optional shortcuts, exact target-span highlighting, per-side notes, save/reload, conflict rejection, report and explicit contribution preview/consent.
- CLI syntax/help, text-only diagnostic, JavaScript syntax for both interfaces, deterministic six-WAV regeneration, Markdown internal links, and GitHub workflow/issue YAML structure checked. Demo text is independently fabricated dummy material, not Chechen pronunciation evidence.
- Public-file scan: exact explicit allowlist, synthetic WAVs only, no match for common private credential/token/machine-path patterns or known private identifiers. This is a bounded release inspection, not a penetration test or a guarantee against all leaks.

The v0.2.0-alpha source is publicly available as an [experimental prerelease](https://github.com/1elamaksimilians-glitch/chechen-speech-check/releases/tag/v0.2.0-alpha). The original local QA above was real, but did not establish cross-platform hosted CI success or real model improvement.

## First public CI: v0.2.0-alpha

- [Public workflow run](https://github.com/1elamaksimilians-glitch/chechen-speech-check/actions/runs/53054474115) on the original alpha commit: Ubuntu/Python 3.10 and 3.13 passed; Windows/Python 3.10 and 3.13 failed. Both Windows jobs encountered a connection abort during the saturated-worker regression test.
- The observed behavior and acceptance criteria are recorded in [issue #4](https://github.com/1elamaksimilians-glitch/chechen-speech-check/issues/4). This is maintainer-observed CI, not an external-user report or a new linguistic result.
- The v0.2.1-alpha candidate changes only bounded overload rejection and its regression checks, keeping the worker limit, valid 503 requirement and recovery test. The subsequent hosted patch matrices passed; see the linked runs below.

## Local v0.2.1-alpha bugfix verification

- The developer tested the full standard-library suite on local Windows/Python 3.13: 74/74 passed. The current targeted saturation regression passed 20 repeated runs. This does not substitute for the hosted Windows and Ubuntu matrix.
- Independent Windows/Python 3.13 clean-copy validation of all 50 allowlisted files: 74/74 tests passed in 4.689 s; 20/20 repeated strict overload tests passed in 12.119 s. These repeat runs overlap with the suite and developer checks, not additional unique test cases.
- Independent synthetic integration confirmed all six WAV responses, a well-formed rating POST rejected with 503/Retry-After/no-store/close under saturation without changing its journal, normal recovery, save/report/export, consent-based package and idempotent import. CLI/UI version and both JavaScript syntax checks passed.
- Exactly seven files changed; the other 43 match v0.2.0-alpha byte-for-byte, including six synthetic WAVs. Allowlist and common private-path/credential scan, Markdown links and diff check passed. The original tag remained unchanged. This is a bounded local release inspection, not proof of hosted CI success or penetration-test coverage.

The patch was merged after hosted checks passed on [branch push](https://github.com/1elamaksimilians-glitch/chechen-speech-check/actions/runs/53055367016), [pull request](https://github.com/1elamaksimilians-glitch/chechen-speech-check/actions/runs/53055398561) and [main](https://github.com/1elamaksimilians-glitch/chechen-speech-check/actions/runs/53055555023); all four Windows/Ubuntu and Python 3.10/3.13 matrix jobs in each run passed. This does not cover v0.3. No new patch prerelease/tag is claimed here.

No production deployment, external adoption, model training or verified improvement in general pronunciation is claimed.

## Historical internal v03 local candidate verification

The new functionality is verified separately; results from the earlier versions do not prove consent, delivery, collector or ranking behavior.

A pre-final independent suite initially found a Windows SQLite temporary-file cleanup error in the outbox test; the connection cleanup was corrected before the later clean suite. No private study was used.

Pre-final independent synthetic API smoke (during development): default offline save was local even with requested feedback intent and no collector; explicit opt-in with generated private config queued only a future saved pair; loopback receiver accepted it and recomputed a private report without model change. A later skip revision superseded the previous verdict without carrying notes; Stop canceled future sending, explicit removal acknowledgement excluded the participant from the active report, and the old exported snapshot still existed. This is a local synthetic engineering check, not the final UI/test-suite result.

Independent current exact-copy CLI/HTTP validation (71 allowlisted source files, synthetic demo only): after a default local save with no sidecar or collector, the generated local collector config and explicit opt-in allowed a subsequent pair. The collector was deliberately stopped before the save; the local answer still completed. Restart on the same local port and retry delivered exactly one accepted pair. The direct private report showed one active latest pair, no model change or production approval. A skip revision superseded the previous outcome, Stop prevented subsequent sending, and explicit removal acknowledgement excluded the active participant while prior exported snapshots remained. The export did not include the synthetic private note or raw browser reviewer identifier.


**Final independent clean-copy validation:** 169/169 automated tests passed on Windows/Python 3.13.15 in 11.806 s from exactly 73 allowlisted source files. Four YAML documents parsed; 96 relative Markdown links/anchors resolved; all 14 CLI help checks, both app version checks and both browser JavaScript syntax checks passed. Regeneration reproduced the exact bytes of all six synthetic WAVs and the same manifest data. A bounded common credential/personal-path scan and strict UTF-8/control-character check found no matches or unexpected binaries. The exact test snapshot was unchanged throughout. These counts include the module suites; do not sum overlapping checks or claim independence of all tests.

The actual one-command launcher selected a free loopback port, served the demo, and saved a synthetic rating to the expected private study-specific journal in an isolated test home, even when feedback was requested without a configured collector. No feedback sidecar was created. It also ran successfully with an explicit private journal. The Windows launcher and the standard-library quickstart tests were checked; no installation or external access is needed for review.

Separate real-browser synthetic testing covered one-take-at-a-time review and automatic pair save/advance; unfinished same-epoch draft resume, no save/send on first choice, no consent or decline yielding no collector data, opt-in and acknowledged future delivery, temporary delivery failure with uninterrupted local review, retry, stopping, separate explicit removal acknowledgement (including removal error and retry), navigation over a synthetic 1,000-pair study, interrupted save/retry, and revision/old-epoch conflict handling. The browser tests explicitly separate local progress from delivery and withhold A/B direction until the results view is requested. These checks do not establish native linguistic accuracy or verified user independence.

Model-specific evidence: the optional TTS adapter passed 13 dependency-free tests and actual strict local CPU preparation of distinct matched PCM WAVs, plus actual single baseline synthesis. The separate Speak page passed 8 synthetic tests and real browser control/playback checks; an actual local HTTP synthesis returned valid mono 16 kHz PCM16 audio with the unmodified model. No claim is made about pronunciation quality or trained weights. The optional ASR adapter passed 11 tests using synthetic PCM/fake recognizers; no actual ASR inference compatibility is established by those tests. The private training curation queue passed its 10 tests, with zero admitted training items. The book text punctuation baseline passed 11 tests using synthetic fixtures, including whole-source separation, lexical preservation and abstention; no real corpus or measurable language-quality improvement is claimed.

All new verification is local. Hosted verification of a future version-specific release, external usage, public remote feedback deployment, independent native-speaker holdout evaluation, and training a new model remain separate future gates.

- [x] Exact allowlist review: only intended source/docs/tests and original dummy non-speech fixtures. No collector secrets/config, SQLite outbox/journal, true text/audio, model weights, private proof snapshots, private identifiers or generated reports.
- [x] One-command synthetic launch: private default journal, free loopback bind, browser/--no-browser behavior, resume identity guidance, no installation or sharing by default.
- [x] Default local mode: no feedback destination or consent; saved answers still work with no required network or account. Enabling feedback must be explicit, not inferred from a local rating or default setting.
- [x] Consent and scope: display the configured destination and shared fields, no prechecked consent or retroactive backfill, separate optional public-aggregate permission, and a new explicit scope for changes.
- [x] Sender: local save independent of temporary delivery; durable private queue, correct revision mapping, no notes/text/WAV/raw reviewer or item ID in events, token not printed, idempotent retry, restart/reconciliation.
- [x] Collector: loopback-only bind/endpoint/auth, strict event validation, exact study mapping, stale/conflicting events rejected, retries not counted twice, skips separate, no personal identifiers in status output.
- [x] Stopping and withdrawal: immediate local stop, pending cancellation, separate explicit removal request/acknowledgement; active labels excluded by tombstone, delayed retries rejected, already-exported copies not automatically recalled.
- [x] Private ranking: recompute from latest authorized feedback; exact matched study/target/audio identity, conflict and insufficient-evidence abstention, no automatic model approval or update. Explicit preview only when eligible.
- [x] User experience: simple optional onboarding, local saved vs pending/delivered/error statuses, stop/retry/removal controls, local progress without breaking blind A/B prematurely.
- [x] Separate ASR workflow: no automatic transcript delivery or training eligibility; prior behavior remains verified.
- [x] Optional local model adapters: dependency-free validation tests, actual offline TTS CLI and local HTTP Speak smoke evidence, ASR fake-recognizer tests only, clear prerequisites/rights, no bundled weights or automatic downloads/training.
- [x] Clean-copy tests, local browser/CLI synthetic sender-to-collector reproduction, secret/personal-data scan, instructions and actual version check. Document failures and limitations before claiming readiness.
- [ ] Real external pilot only after approved hosting/security, participant terms, withdrawal contact and retention plan; none is currently claimed.
- [x] Text-only book punctuation baseline: separate whole-source evaluation, lexical/case preservation, conservative abstention, no book corpus or claimed speech improvement.
- [x] Private training candidate queue requires explicit full-transcript agreement, purpose-specific rights/consent, and frozen source-group protection (including optional book-only checks); never admits training items. Actual model training remains a separate rights-checked dataset and batch evaluation with locked new test examples; no weights changed by feedback ranking.

## Earlier v0.2.1 patch P0 — before making source public

- [x] Actual public repository and first alpha prerelease verified. Preserve its tag; use the approved public Git identity for the bugfix only.
- [x] Maintainer approved MIT for original code and publication of anonymized aggregate historical pilot counts (547 binary decisions/65 words and the eight-pair A/B result). No private recordings, underlying text, raw ratings, identifiers, personal data or model weights are authorized for public release. Other data or additional findings require scope review.
- [x] For this patch compare the final exact file list and content against the allowlist, inspect the six generated binary fixtures, scan common credential/private-path patterns and review source. Verify the archive and exact staged/committed bytes before pushing; repeat if content changes.
- [x] Run the new patch tests in a fresh copy consisting only of the proposed release files. Record platform, interpreter, test count, actual results and failures.
- [x] Verify the documented workflow for the patch from a clean directory: synthetic PCM playback responses, save/reopen, raw local export, imported contribution and verified report. Browser and automated checks covered stale revision/audio handling, malformed input, skips and consent boundaries. Playback activity is not a human listening or linguistic finding.
- [x] Confirm core workflow needs no cloud account/API/model, uses loopback only, and the separate browser ASR form completed with no HTTP(S) network requests. Do not expose the server publicly.
- [x] Check the patch instructions against the actual CLI, format contracts and interface tests.
- [x] No hidden benchmark, unsupported training result, external partnership, or claimed public adoption. Publish only the approved anonymized historical aggregate counts and stated limitations.
- [ ] Configure private vulnerability reporting and secret scanning/push protection as available on the intended free public repo, without enabling paid services. Document what was actually configured.

## P1 — public alpha release and first weeks

- [x] New patch GitHub Actions matrix passes on Windows and Ubuntu/Python 3.10 and 3.13. No private study data in CI. A workflow file is not proof of a hosted run.
- [ ] Tag the exact tested patch and make a separate prerelease with concise notes, known limitations and immutable source checksums where applicable; keep v0.2.0-alpha unchanged.
- [ ] Use a clean, independent download/clone and follow README, not a developer's existing working copy.
- [ ] Invite actual independent feedback with the user's approval. Track issues and reproducible use, not stars as a success metric.
- [ ] Plan new consent-tracked native-speaker evaluations, independent holdout, separate model and dataset license audit, and concrete integration tests.

GitHub resources: [community profile](https://docs.github.com/en/communities/setting-up-your-project-for-healthy-contributions/about-community-profiles-for-public-repositories), [releases](https://docs.github.com/en/repositories/releasing-projects-on-github/about-releases), [commit email](https://docs.github.com/en/account-and-profile/how-tos/email-preferences/setting-your-commit-email-address), [security features](https://docs.github.com/en/code-security/getting-started/github-security-features).

## P2 — subsequent research and maintenance

- [ ] Independent listeners evaluate newly selected text groups on identical conditions, with explicit skips, disagreements and actual denominators.
- [ ] Verify any adapter on the upstream project's version with a permitted test dataset; report regressions instead of optimizing on the held-out set.
- [ ] Follow up on genuine bug reports and release tested changes. Keep autonomous model training and public-data workflows separate and opt-in.
