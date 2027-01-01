# Research status: evaluation, recognition, and synthesis

This is a research status note for the independent listening-check tool, not a model release. Only the approved pilot aggregate counts are public; other historical research details and all recordings, text, logs and model artifacts remain private.

## Three different tasks

1. **Speech recognition (ASR):** recover what was spoken and locate a word in audio. ASR accuracy is a text metric. A matching transcription cannot prove that the vowel, stress, consonant, or phrase boundary sounded right.
2. **Speech synthesis (TTS):** generate speech that a listener judges correct and natural. Changes to input normalization, context selection, duration prediction, and acoustic generation must be tested separately. The original deployed synthesis checkpoint has not been replaced by the private research candidates.
3. **Voice conversion (timbre):** change how a voice sounds while trying to preserve its articulation. Neither a convincing new timbre nor an approved edited line proves a newly trained Chechen language model.

## What was actually measured

- The earlier internal review supplied 547 binary target-in-context judgments across 65 written word forms, from one reviewer. It was single-recording review, not a paired model benchmark and not a corpus of verified native text/audio training targets.
- A later local matched listening diagnostic reviewed eight pairs of the same text and target. One version synthesized the text continuously; the other synthesized clauses separately and inserted a fixed pause. The listener rated 5/8 targets correct in the continuous version and 1/8 in the split version: one improvement, five regressions, two pairs both wrong. This is a result on familiar private material from one listener, not an independent test of general Chechen speech. The change confounded synthesis context with added silence; it does not show that pauses themselves are harmful.
- Historical recognition-only experiments improved some written forms and book-text matching, but a book-oriented configuration performed worse on short conversational material. The recordings were previously inspected, the printed text can differ from spoken wording, and repeated source material is not an independent evaluation set. No independent conversational WER or universal pronunciation accuracy is established.
- The private research also included **actual optimization of duration-predictor parameters** while leaving acoustic modules frozen. Some candidates passed technical timing and protected-replay gates; others were rejected. A very small timing-metric improvement on a repeatedly used diagnostic set is not evidence that speech sounds better. A timing candidate can only become a pronunciation improvement after independent native listening on new phrases. No general acoustic fine-tuning, new production model, or publishable trained checkpoint is claimed.

## Next controlled experiments

Keep the original ASR, TTS, text rules, audio, and rollback paths intact. Reuse earlier labels only within their verified scope, especially the exact target occurrence and context. Use the context reports to propose small corrections and identify conflicting or uncertain cases; do not turn a single success or an ASR match into an unconditional rule. Never silently change writing to accommodate TTS.

- **Recognition:** collect permission-checked, fully transcribed, audio-verified conversational clips from new source groups. Freeze the reference policy and split before tuning; compare stock and existing decoding/postprocessing alternatives on the same clips. Report substitutions, deletions, insertions and CER/WER with denominators. For incomplete feedback measure only the annotated span.
- **Synthesis input/context:** compare the same text, intended target sense, model revision, gain, and seed. First isolate text normalization; then isolate a particular timing or phrasing adjustment. If more than one factor is changed, do not claim a causal explanation.
- **Duration research:** inspect previous non-production candidates before any new run. Compare stock and a single candidate on fresh, fixed, permission-checked sentences, not repeatedly on the old tuning set. Verify frozen-parameter integrity; conduct blind human listening of both the highlighted target and whole-utterance naturalness where relevant.
- **Acoustic TTS research:** requires a separate set of clean, accurately transcribed, aligned, rights-cleared natural speech from a consistent speaker (or an explicitly designed multi-speaker training scheme). Existing correct/incorrect labels guide selection and evaluation; they are not target audio. Gaining permission for local pronunciation research is not permission to publish recordings or derived models.

The standalone tool accepts ordinary local paired WAVs and works without model dependencies. Model research and licensing are separate; see [LICENSE_MODELS.md](LICENSE_MODELS.md). Before making a general quality or community-adoption claim, complete a new independent pilot using the [pilot protocol](PILOT_PROTOCOL.md).


## Controlled bilingual workflow check (not a pronunciation benchmark)

The project owner reviewed six prepared Russian/English A/B pairs. All 12 individual judgments matched their intended labels (12/12). This controlled check verifies the review workflow; it does not demonstrate native pronunciation quality, model improvement, training, or independent adoption. Only the aggregate is reported; no recordings, underlying text, individual judgments or identifiers are included.
