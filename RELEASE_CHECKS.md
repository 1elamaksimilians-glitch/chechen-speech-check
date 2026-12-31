# v0.2.1-alpha bugfix candidate gates

Local release preparation and results. Public repository publication, hosted matrix results, and independent external adoption are separate claims. The earlier public alpha is preserved; the new bugfix must be verified separately.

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
- The v0.2.1-alpha candidate changes only bounded overload rejection and its regression checks, keeping the worker limit, valid 503 requirement and recovery test. The next hosted run remains pending.

## Local v0.2.1-alpha bugfix verification

- The developer tested the full standard-library suite on local Windows/Python 3.13: 74/74 passed. The current targeted saturation regression passed 20 repeated runs. This does not substitute for the hosted Windows and Ubuntu matrix.
- Independent Windows/Python 3.13 clean-copy validation of all 50 allowlisted files: 74/74 tests passed in 4.689 s; 20/20 repeated strict overload tests passed in 12.119 s. These repeat runs overlap with the suite and developer checks, not additional unique test cases.
- Independent synthetic integration confirmed all six WAV responses, a well-formed rating POST rejected with 503/Retry-After/no-store/close under saturation without changing its journal, normal recovery, save/report/export, consent-based package and idempotent import. CLI/UI version and both JavaScript syntax checks passed.
- Exactly seven files changed; the other 43 match v0.2.0-alpha byte-for-byte, including six synthetic WAVs. Allowlist and common private-path/credential scan, Markdown links and diff check passed. The original tag remained unchanged. This is a bounded local release inspection, not proof of hosted CI success or penetration-test coverage.

No production deployment, external adoption, model training or verified improvement in general pronunciation is claimed.

## P0 — before making source public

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

- [ ] New patch GitHub Actions matrix passes on Windows and Ubuntu/Python 3.10 and 3.13. No private study data in CI. A workflow file is not proof of a hosted run.
- [ ] Tag the exact tested patch and make a separate prerelease with concise notes, known limitations and immutable source checksums where applicable; keep v0.2.0-alpha unchanged.
- [ ] Use a clean, independent download/clone and follow README, not a developer's existing working copy.
- [ ] Invite actual independent feedback with the user's approval. Track issues and reproducible use, not stars as a success metric.
- [ ] Plan new consent-tracked native-speaker evaluations, independent holdout, separate model and dataset license audit, and concrete integration tests.

GitHub resources: [community profile](https://docs.github.com/en/communities/setting-up-your-project-for-healthy-contributions/about-community-profiles-for-public-repositories), [releases](https://docs.github.com/en/repositories/releasing-projects-on-github/about-releases), [commit email](https://docs.github.com/en/account-and-profile/how-tos/email-preferences/setting-your-commit-email-address), [security features](https://docs.github.com/en/code-security/getting-started/github-security-features).

## P2 — subsequent research and maintenance

- [ ] Independent listeners evaluate newly selected text groups on identical conditions, with explicit skips, disagreements and actual denominators.
- [ ] Verify any adapter on the upstream project's version with a permitted test dataset; report regressions instead of optimizing on the held-out set.
- [ ] Follow up on genuine bug reports and release tested changes. Keep autonomous model training and public-data workflows separate and opt-in.
