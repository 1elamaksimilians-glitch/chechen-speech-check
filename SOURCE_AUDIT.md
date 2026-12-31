# What the private pilot established

This project extracts a listening-review method, not a corpus, a speech model, or a claim that pronunciation has been fixed. The following aggregate counts were checked against the pilot form manifest, its saved response ledger, and its word-indexed evidence file. They describe a private historical pilot, not usage of this public tool.

| Authorized public aggregate | Count |
|---|---:|
| Binary judgments (correct + incorrect) | 547 |
| Distinct target word forms with binary judgments | 65 |

All 547 judgments concern **one particular occurrence in one recording**. They are not 547 A/B pairs, independent speakers, users, full-sentence transcriptions, or training pairs. The pilot did not establish a general error rate for Chechen TTS. Raw pilot records are not included.

## Separate internal matched listening check

A later internal eight-item A/B review with one native listener and familiar contexts produced this paired result:

| Result | Count |
|---|---:|
| A correct / B correct | 5 / 1 (out of 8 each) |
| B improvement / B regression | 1 / 5 |
| Both correct / both wrong | 0 / 2 |

This is a small, genuine human-rated comparison with a negative result for B. It demonstrates why regression checks are valuable, not that the tool improved a model. These cases are familiar, not a representative unseen benchmark. No raw judgments, text, audio, reviewer identity, or consent document from that study is included. This is separate from the earlier 547 binary single-recording judgments. Neither study proves independent adoption or public validation.

## What is worth preserving

- Listen to the full sentence and highlight exactly the target occurrence. Another word may sound wrong without changing the target verdict. A comment about a neighbor belongs to a separate review.
- Keep an explicit skip distinct from both an error and a missing response. Reimporting partial work must not inflate counts. Preserve the context and exact recording/version for each decision.
- For a head-to-head comparison, use the same sentence and target in both recordings, hide model labels, and randomize presentation order (use planned balancing if exact balance is required). Pair only complete, comparable votes. A preference is not a correctness verdict: both versions can be right or both wrong. Historical single-recording judgments must not be retroactively converted into A/B results.
- Investigate context-specific errors; do not promote one successful render to a universal pronunciation rule. Preserve punctuation, neighboring words, word position and, where known, intended meaning. Group related source items together when creating train/test partitions.
- Automatic speech recognition and acoustic alignment can prioritize examples to listen to. An exact transcript match does not establish correct stress, boundary intonation, or pronunciation. Private diagnostic experiments demonstrated that an automated prioritization decision can miss a genuine error. No auto-approval claim follows.

## Small regression checks using new fixtures

1. Place the same written word twice in one new sentence; mark the second occurrence. Only that occurrence should be highlighted and rated.
2. Keep a word constant and change only its local context (neighbor, comma, or final position). A pass on one item must not approve the other.
3. Give matched items the four binary pairs: wrong/right, right/wrong, right/right, wrong/wrong. After unblinding, report one improvement, one regression, and two unchanged. Skipped and unreviewed pairs stay outside that denominator.
4. Replace the audio while keeping sentence text and target fixed. Keep the two versions distinguishable; do not silently reuse the old label for the new sound.
5. For a pronunciation claim, listen on previously unseen source groups with independent native review. Audio playback and a passing unit test are not linguistic validation.

## Public release boundary

Use new rights-cleared examples with documented provenance, or allow the user to supply recordings locally. Do not copy the pilot form, transcripts, comments, recordings, extracts from longer works, voice libraries, identifiers, private machine paths, or model weights into a public release. The old interface is not a clean template: it contains an embedded inventory of examples. Training or sharing a new checkpoint additionally needs rights for the base model and the training material; see the model licensing guidance when available. Do not train on a reviewer's voice without their separate, explicit consent.