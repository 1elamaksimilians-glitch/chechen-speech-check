# v0.2.0-alpha release candidate gates

Local release preparation and results. Hosted CI, public repository security configuration and independent external adoption remain separate pending checks.

## What was established in the previous local candidate

- 26 standard-library tests passed locally on Windows/Python 3.13 for v0.1.0.
- Real Chrome smoke checks covered playback, exact Unicode spans, EN/RU controls, saving, export and rejection of stale-session or modified-WAV submissions.
- Six synthetic test tones were distributed locally with the demo, not speech benchmarks.
- A separate internal trial of eight familiar matched speech pairs was rated by one native listener. A was correct 5/8 times and B 1/8 times; 1 improvement, 5 regressions, 0 both-correct, 2 both-wrong. This is negative evidence for B on that small familiar set, not a representative accuracy estimate. No independent adoption is confirmed; private raw ratings and speech are not included.

## Engineering QA for the local 0.2 candidate

- Fresh Windows/Python 3.13 clean-copy test suite, using the exact 50 allowlisted files: **73/73 automated tests passed**. An independent additional audit passed 22/22 failure/privacy integration checks. These are separate checks with some overlapping coverage; do not sum test runs as a count of unique tests.
- End-to-end synthetic A/B integration: WAV responses, two ratings and skip handling, stale revision refusal, canonical raw export, study-bound report, minimal hashed contribution, duplicate-import idempotence and verified curator report.
- Separate local ASR workflow: prepare and bind WAV, blank answer template, explicit confirmation/correction/non-transcript decisions, ingest with provenance and no training-eligible records. Real isolated Chrome tested the offline file-based form, SHA mismatch rejection, chosen hypothesis editing, explicit decisions, save/resume and ingestion. The browser CRLF edge was corrected and exact original suggestion confirmation checked. No HTTP(S) requests occurred in that offline form test.
- Real Chrome verification of the A/B interface covered playback-start controls, optional shortcuts, exact target-span highlighting, per-side notes, save/reload, conflict rejection, report and explicit contribution preview/consent.
- CLI syntax/help, text-only diagnostic, JavaScript syntax for both interfaces, deterministic six-WAV regeneration, Markdown internal links, and GitHub workflow/issue YAML structure checked. Demo text is independently fabricated dummy material, not Chechen pronunciation evidence.
- Public-file scan: exact explicit allowlist, synthetic WAVs only, no match for common private credential/token/machine-path patterns or known private identifiers. This is a bounded release inspection, not a penetration test or a guarantee against all leaks.

No claim of a hosted CI result, production deployment, external adoption, model training, or verified improvement in general pronunciation follows.

## P0 — before making source public

- [ ] Verify actual GitHub repository name and visibility after creation. Intended public Git identity confirmed by the maintainer; use the approved GitHub noreply address locally. Do not expose a private email.
- [x] Maintainer approved MIT for original code and publication of anonymized aggregate historical pilot counts (547 binary decisions/65 words and the eight-pair A/B result). No private recordings, underlying text, raw ratings, identifiers, personal data or model weights are authorized for public release. Other data or additional findings require scope review.
- [x] Compare exact local release file list and content against the allowlist, inspect the six generated binary fixtures, scan common credential/private-path patterns and review source. Verify the archive and exact staged/committed bytes before pushing; repeat if content changes.
- [x] Run tests in a fresh copy consisting only of the proposed release files. Record platform, interpreter, test count, actual results and failures.
- [x] Verify the documented demo workflow from a clean directory: synthetic PCM playback responses, save/reopen, raw local export, imported contribution and verified report. Browser and automated checks covered stale revision/audio handling, malformed input, skips and consent boundaries. Playback activity is not a human listening or linguistic finding.
- [x] Confirm core workflow needs no cloud account/API/model, uses loopback only, and the separate browser ASR form completed with no HTTP(S) network requests. Do not expose the server publicly.
- [x] Check the release instructions against the actual CLI, format contracts and interface tests.
- [x] No hidden benchmark, unsupported training result, external partnership, or claimed public adoption. Publish only the approved anonymized historical aggregate counts and stated limitations.
- [ ] Configure private vulnerability reporting and secret scanning/push protection as available on the intended free public repo, without enabling paid services. Document what was actually configured.

## P1 — public alpha release and first weeks

- [ ] Public GitHub Actions matrix passes on Windows and Ubuntu/Python 3.10+ and 3.13. No private study data in CI. A workflow file is not proof of a hosted run.
- [ ] Tag the exact tested source and make a prerelease with concise notes, known limitations and immutable artifact checksums if distributing extra assets.
- [ ] Use a clean, independent download/clone and follow README, not a developer's existing working copy.
- [ ] Invite actual independent feedback with the user's approval. Track issues and reproducible use, not stars as a success metric.
- [ ] Plan new consent-tracked native-speaker evaluations, independent holdout, separate model and dataset license audit, and concrete integration tests.

GitHub resources: [community profile](https://docs.github.com/en/communities/setting-up-your-project-for-healthy-contributions/about-community-profiles-for-public-repositories), [releases](https://docs.github.com/en/repositories/releasing-projects-on-github/about-releases), [commit email](https://docs.github.com/en/account-and-profile/how-tos/email-preferences/setting-your-commit-email-address), [security features](https://docs.github.com/en/code-security/getting-started/github-security-features).

## P2 — subsequent research and maintenance

- [ ] Independent listeners evaluate newly selected text groups on identical conditions, with explicit skips, disagreements and actual denominators.
- [ ] Verify any adapter on the upstream project's version with a permitted test dataset; report regressions instead of optimizing on the held-out set.
- [ ] Follow up on genuine bug reports and release tested changes. Keep autonomous model training and public-data workflows separate and opt-in.
