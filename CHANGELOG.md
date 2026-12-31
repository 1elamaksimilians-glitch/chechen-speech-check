# Changelog

Dates and version numbers refer to the software, not a released speech model.

## v0.2.0-alpha — local prerelease candidate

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
