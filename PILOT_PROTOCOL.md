# Proposed fresh paired-listening pilot

**Not an executed study.** The suggested counts below are design targets, not evidence that recordings, permission, speakers, or ratings have been collected. The demo's test-tone fixtures must not be used as Chechen speech data.

## Goal

Test whether the tool makes a real pronunciation comparison reproducible and usable without private infrastructure, then estimate the effect of one specific TTS change. Do not test ASR transcription accuracy and TTS pronunciation with the same verdict.

### A. Select 28 fresh paired items

Use 14 target families, two natural sentence contexts per family. Have a native language reviewer confirm the intended text, sense and complete highlighted span before rendering. Keep related/duplicate utterances in the same source or sentence family.

| Planned stratum | Target families | Items |
| --- | ---: | ---: |
| Vowel duration, prominence, or stress in context | 4 | 8 |
| Consonant articulation, clusters, or endings | 4 | 8 |
| Comma/phrase-boundary behavior (only if the highlighted word is affected) | 3 | 6 |
| Ordinary, previously reliable pronunciation controls | 3 | 6 |
| Total | 14 | 28 |

These are categories for selecting examples, not claims about which Chechen spellings or variants are correct. New contexts may include previously studied words; mark these separately from genuinely new words. For context contrast, choose two contexts with the same target spelling and specified intended sense, or explicitly document distinct intended senses if that is the variable. Use one stable, exact target span per item in both renders.

Make development items separately. Do not reuse the archived sentences or recordings as new independent heldout evidence. If the results of these 28 items influence the candidate, treat them as development data thereafter; freeze a different test set before another quality claim.

## Produce paired WAVs

1. Obtain the necessary permissions first. Text and audio must be original or permitted for this local use. Separate permission to listen/evaluate, publish text/audio/ratings, train a model, and publish derived weights. Do not assume one implies the others.
2. Freeze A as the baseline and B as one specified candidate. Record model revisions/checksums, input strings, normalization, seed, preprocessing, audio sample rate, gains, and any timing manipulation privately. Use identical input text and all matched settings except the variable being tested. If the candidate manipulates multiple features, limit the claim to that combined candidate.
3. Prepare the TSV/importer or manifest described in [README.md](README.md). Offsets select codepoints in the original stored string; do not alter the display text to imitate pronunciation. Confirm file hashes, full playback, and target spans. Use a fresh private journal. Keep the A/B mapping and results concealed from listeners until their review is complete.
4. Ask at least three independent native listeners if available (not three browsers belonging to the same person). Separate profiles/devices and pseudonyms are sufficient for local review. Do not use the output score to teach them how to rate. Blind model names; random presentation reduces expectation bias, but voice differences and earlier familiarity may still reveal the condition.
5. For each clip: mark the **highlighted word in that exact context** correct, incorrect or skip. A skip is inability to judge, not an incorrect word. Other errors and optional reason tags can be noted separately; only the selected target is scored. Establish allowed pronunciation/dialect variation before evaluation. Do not equate non-targeted accent differences with errors. If the task involves sentence-level prosody, naturalness or actual pause quality, ask separate questions rather than attributing them to the target label.

### B. Report without inventing evidence

For complete paired decisions let CC = both correct, II = both incorrect, I = A incorrect and B correct, R = A correct and B incorrect, and N = CC + II + I + R. Report:

- paired A accuracy = (CC + R) / N
- paired B accuracy = (CC + I) / N
- net change = (I - R) / N
- raw counts of CC, II, I, R, per-side skips, incomplete and missing items, and listener disagreements.

Skip pairs are excluded from the paired denominator. Keep raw marginal per-side counts separate. A report of 28 items times three listeners is at most 84 decisions, **not 84 independently sampled utterances**. Report each listener and item-level agreement; predefine any consensus rule and leave ties/disputes unresolved rather than declaring them correct. Summaries by target, context and dialect scope are descriptive follow-up leads, not automatic correction rules.

For a subsequent larger quality benchmark, choose sample size from the pilot's discordance and uncertainty (an initial target of 80–150 distinct pairs is reasonable, not a proven sufficiency threshold). Freeze an independent heldout split by source/text family before tuning, keep reliable controls, and report clustered uncertainty by sentence/source family. Select candidates on development material and do not repeatedly optimize against the locked benchmark.

## Independent product-use check

Ask a developer outside the original project to use their own rights-cleared audio, prepare a small matched set, run the app locally, and reproduce the report. Record concrete feedback and a reproducible issue or result. No collaborators are claimed until they actually participate.

Compare the tool against their ordinary manual A/B process (for example audio players and a spreadsheet), using matched but nonrepeated subsets and counterbalanced task order. Measure preparation and aggregation time separately from listening time, missing/duplicate/misaligned labels, and agreement of report counts with a hand tally. Do not assume fewer listens or improved pronunciation simply from using the tool. A usability benefit and a better model are two different findings.

## Minimal private dataset card (blank template)

Keep consent evidence and contact details private, separate from the dataset. The card is illustrative; none of these placeholders is an authorized dataset, independent pilot, or approved recording.

| Field | Fill before evaluation |
| --- | --- |
| Study ID/version and purpose | |
| Dataset author and review date (pseudonymous where appropriate) | |
| Baseline/candidate model & revision/checksum | |
| Exactly one intended changed factor; other settings held fixed | |
| Model/code license boundaries | |
| Source and text provenance, permissions evidence references (per source) | |
| Allowed use scopes: local evaluation, text/audio/labels publication, training, derived models (separately) | |
| Known speaker/session or recording source groups, duplicates and split groups | |
| Language/variant scope; optional voluntarily provided dialect notes | |
| Frozen development/pilot/heldout IDs, salted hashes or checksums where useful privately | |
| Target-selection policy, text verification and offset method | |
| Per-item source group, item ID, text/audio hashes, duration, target span, normalization, render settings | |
| Listener count and independence; anonymized reviewer ID mapping kept private | |
| Review rubric, skipped/unreadable definition, disagreement handling | |
| Paired counts, candidate effects and limitations (blank until real reviews) | |
| Data retention, removal/consent process and public-release review | |

No historical raw materials, source identifiers, file paths, personal data or license-restricted model artifacts should be copied into an open repository. Publish only separately cleared artifacts and permitted aggregate findings.
