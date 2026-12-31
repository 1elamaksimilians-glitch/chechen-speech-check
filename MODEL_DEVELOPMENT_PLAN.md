# Model development plan — independent research track

**2027-01-01. Status:** A plan and a verified tokenizer diagnostic, not a trained v0.2 speech model. Chechen Speech Check evaluates paired audio; it does not yet update model weights. Existing experimental work remains separate. This plan complements [LICENSE_MODELS.md](LICENSE_MODELS.md); it does not change the license or activate any model.

## 1. What we actually know

| Evidence | What it establishes | What it does not establish |
|---|---|---|
| Historical private 547 binary decisions across 65 word forms, one reviewer | Error discovery and a useful target-in-context review workflow | An A/B benchmark, 547 users, training pairs, or generalization to other speakers |
| Eight previously familiar paired contexts, reviewed again internally: continuous baseline A 5/8 correct, clause segmentation plus added fixed-pause candidate B 1/8; 1 improvement, 5 regressions, 2 both incorrect | A small but useful negative timing experiment. Blind review of full context is necessary. | Which change caused a regression: B altered both synthesis segmentation and added silence. Not an independent or untouched test; not proof all pauses are bad. |
| Historical private reference collection | A searchable private reference pool | Gold transcriptions, eligible training recordings, or rights to publish. Automated recognition is not native verification. |
| Historical admission audit: no confirmed full-VITS-eligible voice-training corpus | The rights/data gate currently blocks ordinary full TTS training | A legally cleared voice-training corpus |
| Historical duration-only shadow trial with acoustic parameters frozen on previously examined diagnostic material; small numerical timing change | Actual narrow parameter updates were technically possible; the measured timing change is tiny | Improved sounds, correct stress, speaker independence, statistically reliable improvement, or an untouched test. Native evaluation pending; not production-approved. |

The historical observations are approved aggregate evidence and qualitative research status only, not a released dataset, benchmark or public model. Do not copy clips, transcripts, comments, source IDs, or private paths from those experiments into the project. This v0.2 planning task did not download, train, publish, or activate model weights.

## 2. Which system are we trying to improve?

* **TTS** generates a waveform from written input; the primary target is the Chechen checkpoint [facebook/mms-tts-che](https://huggingface.co/facebook/mms-tts-che). The [model configuration](https://huggingface.co/facebook/mms-tts-che/blob/main/config.json) specifies 16 kHz, single-speaker VITS; the model card gives 36.3M inference parameters. The original [MMS paper](https://arxiv.org/abs/2305.13516) and [VITS paper](https://arxiv.org/abs/2106.06103) describe the speech architecture. Pronunciation, duration, yes/no word correctness, and naturalness should be measured directly.
* **ASR**, including MMS wav2vec2/CTC recognition, transcribes audio. Its WER/CER and alignment can prioritize examples and assess intelligibility, but spelling can be right while vowel length or stress is wrong. ASR training does not improve the TTS weights.
* **Voice conversion** changes properties of an existing voice signal; it is not a pronunciation supervision mechanism. Tools such as [OpenVoice](https://github.com/myshell-ai/OpenVoice) and [Seed-VC](https://github.com/Plachtaa/seed-vc) operate on another axis of the problem. Keep them out of the initial pronunciation experiments. No named character, identifiable third-party voice, or reviewer voice should be cloned or trained on. A future consenting narrator must specifically authorize training/distribution; listening reviewers need not provide voice recordings.

## 3. Verified root cause: information disappears before the model sees the text

Upstream files: [vocabulary](https://huggingface.co/facebook/mms-tts-che/blob/main/vocab.json), [tokenizer configuration](https://huggingface.co/facebook/mms-tts-che/raw/main/tokenizer_config.json), [Transformers implementation](https://github.com/huggingface/transformers/blob/main/src/transformers/models/vits/tokenization_vits.py). The Chechen tokenizer uses ordinary Cyrillic graphemes, normalization, blank insertion, and a 36-entry vocabulary; neither romanization nor phonemization is enabled. A letter, punctuation mark, or combining accent not in the vocabulary may disappear during normalization.

**Locally verified** with the existing tokenizer only, Python 3.11.9, Transformers 4.35.2, model-framework imports disabled, local-files-only and offline. No model weights were loaded.

These are newly chosen generic lexical/notation diagnostic strings, not source sentences or private pilot data.

| Inputs | Observed input-ID relationship |
|---|---|
| кӏант, кӏант / кӏант кӏант | Identical: `[0,34,0,19,0,23,0,29,0,6,0,22,0,34,0,19,0,23,0,29,0,6,0]` |
| кӏант / кӏАнт / кӏа́нт | All identical: `[0,34,0,19,0,23,0,29,0,6,0]` |
| кӏант / кӀант | Both identical: `[0,34,0,19,0,23,0,29,0,6,0]` |
| к1ант / кIант / кІант / к\|ант / кlант | All collapse to кант: `[0,34,0,23,0,29,0,6,0]` |

Public upstream-artifact hashes of the inspected local copies: vocab.json `835930e3df3da86cd3c6242f4e1857c5dd8f8ec52456c6479890b95d7b2ef910`; tokenizer_config.json `65ebcd495ae8a8b04cb84e5d21b7af7e3c72d394be872c31dad487e72aa72b8e`; config.json `e4eb7428ea793b5447f0a43714a89b4831d187f92e414bb1aac4acc369532671`.

This proves specific information loss, not an acoustic result. With identical tokens and all other conditioning held fixed, the bare checkpoint cannot know whether the vanished comma or stress mark was present. A separate application may preprocess punctuation or casing, so inspect its effective input rather than attributing every result to raw MMS. VITS uses stochastic duration and latent sampling, so compare fixed paired seeds and settings; a random change in pronunciation is not evidence that an uppercase letter encodes stress. Do not repurpose blank IDs or add untrained token IDs to a deployed checkpoint.

To reproduce the diagnostic with a previously acquired local tokenizer, in an existing compatible PowerShell Python environment (no installation required for this check):

```powershell
$env:USE_TORCH='0'
$env:USE_TF='0'
$env:USE_FLAX='0'
$env:HF_HUB_OFFLINE='1'
$env:TRANSFORMERS_OFFLINE='1'
$env:HF_HUB_DISABLE_TELEMETRY='1'
```

```python
# Use local VitsTokenizer files. No inference model or training data is needed.
from transformers import VitsTokenizer
from pathlib import Path
import sys
t = VitsTokenizer.from_pretrained(str(Path(sys.argv[1])), local_files_only=True)
ids = lambda s: t(s, add_special_tokens=False)["input_ids"]
assert ids("кӏант, кӏант") == ids("кӏант кӏант")
assert ids("кӏант") == ids("кӏАнт") == ids("кӏа́нт")
assert ids("кӏант") == ids("кӀант")
assert 19 in ids("кӏант")
assert all(ids("к" + mark + "ант") == ids("кант") for mark in ("1","I","І","|","l"))
print("Token collisions verified; no claim about pronunciation.")
```

Save the snippet separately outside production or execute it in memory, providing the path to the existing tokenizer. The assertion expectations are version-specific; if a future version fails, investigate and record that version's actual tokens, not force the old behavior.

## 4. Turn native feedback into corrections without pretending it is direct model training

A yes/no rating says whether one occurrence in a particular **render** sounded right. VITS' normal supervised objective uses aligned written input and actual target speech (acoustic reconstruction, latent alignment/duration and adversarial objectives), not a list of words labeled true or false. A negative judgment does not specify which phone, vowel length, stress or boundary should replace the error. A positive target-word judgment does not certify the entire recording. Pairwise rewards or a learned pronunciation-quality estimator are possible research directions, but are not the standard VITS recipe, and must be separately validated. A small repeated single-reviewer corpus is not enough to justify an automatic reward optimizer.

Build two connected but separate datasets:

**A. Review evidence** (supports prioritization and tests): stable study/recording fingerprints, sentence and exact Unicode target span, original text, model revision, transformation and parameters, random seed, audio hash, anonymized reviewer ID, target-only verdict, optional error category and note. Keep skip/unanswered outside binary errors. Only A-wrong/B-right or A-right/B-wrong can inform relative preference, and only on the same target/context and compatible versions. Keep both-wrong and both-right outcomes and reviewer disagreement. Do not retrospectively convert single-render judgments into paired comparisons.

**B. Gold pronunciation and supervised audio** (supports linguistic correction or training): independently verified orthography, word/sense/phrase context, target variant ID, optional confirmed phoneme sequence, vowel length/stress/phrase-boundary labels, actual natural target utterance with precise transcript and lawful, documented usage scope. Consent for recordings, model training and publication is separate. A person can mark an existing sample correctly without recording their voice. If the correct acoustic variant is unknown, ask for a verified exemplar from a consenting narrator or an independently permission-cleared reference. Keep original text immutable; do not generate text labels that were never checked.

### Stage 1 — normalization and controlled rendering, no new weights

1. Preserve natural punctuation, original orthography, and UI code-point spans. Compute a separate synthesis representation with a reversible mapping to original spans. Normalize visually confusable palochka marks only in genuine Chechen word contexts, not numbers or foreign words, with explicit change logs. Validate all transformations on actual tokenizer IDs, including repeated words, words before commas, and numbers.
2. Keep a contextual pronunciation lexicon with per-word/sense variants and restricted context criteria (preceding/following words, inflection/position, prosodic boundary, reviewer/scope). Record supporting and conflicting evidence; never infer a universal correction from one accepted context. Use the existing human report to prioritize families with errors or disagreements. For sparse data, use transparent exact/context match and abstain rather than train an opaque classifier or auto-approve.
3. For each hypothesis render matched A/B variants using the same model, preprocessing except the variable of interest, seed schedule, speaker and volume. First test whether the actual token IDs differ. An orthographic proxy may change a phoneme/meaning, so only consider it if a native reviewer validates the word and surrounding speech; subtitles retain original orthography. Do not optimize toward an ASR string at the expense of speech.
4. Isolate comma handling. The earlier segmentation-plus-pause trial changed two factors. Proposed dev experiment: A = continuous; B = the same already-rendered waveform with a careful boundary-local pause (no editing within phones); C = independently synthesized natural clauses with no added fixed pause; D = C plus separately controlled pause length. Pair A/B and C/D to measure added silence; compare A/C for segmentation, recording exact boundary behavior. Listen specifically to the word before the comma and surrounding phrase, not just the gap. These are experiments, not automatic fixes. Avoid crude pauses that make the pre-comma contour unnatural.
5. Freeze a candidate rule/version only when new contexts and controls pass independent human review. Keep a fail-safe path to the unmodified model. Use review-tool results to decide the **next** experiment, not silently rewrite text.

### Stage 2 — language-aware representation

The [CheWSData paper](https://www.mdpi.com/2504-2289/10/6/181) reports 15,035 text sentences annotated for frequent contextual homographs. It identifies unmarked vowel length as a source of written ambiguity. This is strong independent motivation for a word-sense disambiguation (WSD) and grapheme-to-phoneme (G2P) front end; it is not a ready-made neural MMS speech dataset. Its text data are offered on author request; publication of the paper does not automatically grant corpus or audio rights.

Use an independent, verified phoneme/variant lexicon and simple context features first. Consider a small WSD classifier only after obtaining enough labeled contexts for each pronunciation, split by text families; same-spelled variants may have different intended sounds. The model input can ultimately carry explicitly trained phoneme symbols, vowel lengths, accents and boundary tags. Such a changed representation requires a compatible tokenizer and learned embeddings/acoustic timing from real pairs; simply setting `phonemize=True` is not a Chechen G2P solution, and passing arbitrary punctuation to current MMS is not conditioning. The [Berkeley Chechen consonant wordlist](https://linguistics.berkeley.edu/~chechen/Ch_words_cons.htm) and [Radboud intonation research](https://cls.ru.nl/staff/ekomen/Intonation/ChechenIntonation_NonFinal4Syl-results.html) are useful linguistic guidance, not blanket permission to download or repackage their materials. Request linguist/native adjudication rather than claiming universal dialect equivalence. Keep word-sense selection and prosody separate so changes can be tested independently.

### Stage 3 — actual supervised training, only after rights-cleared data admission

As of this plan, no full-VITS-eligible voice-training recording set is confirmed. Do not start gradient updates or train on the reviewer's voice. The historical duration-only experiment is not permission to move those recordings into a voice-training corpus or publish any derivative. Require explicitly permitted actual audio/text pairs from a consenting narrator, clean speech, carefully checked transcripts, original sample/file provenance, permitted model release scope, and text/audio-license checks. Public domain written text does not necessarily mean its audio recording is public domain. Preserve private permission docs separately.

Suggested initial corpus target (not an achieved count): 30–60 minutes of aligned single-speaker actual speech including common phrases and controlled difficult contexts, then 2–5 h if evidence supports expansion. Split by session/source and text/near-duplicate family before training, e.g. train 80%, development 10%, test 10%, with a locked evaluation set of 50–100 distinct contexts when enough data exist. Assign source IDs as source groups, never as speaker IDs. Any previously examined holdout remains development evidence for future tuning, not an untouched final test.

Start with the exact existing Meta baseline and the strongest validated no-weight front end. See the [Meta fine-tuning guide](https://github.com/facebookresearch/fairseq/blob/main/examples/mms/README.md#fine-tuning), which links to [the VITS trainer](https://github.com/ylacombe/finetune-hf-vits). Use a pinned, reviewed trainer in a separate environment. Ordinary adversarial fine-tuning needs the matching generator and discriminator; inference VITS alone is not training-complete. Build monotonic alignment in isolation and validate that the alignments agree with manually checked timing on samples. Do not use prior clips with unresolved training rights.

**Resource-constrained GPU pilot gates (proposals):**

| Gate | Trial | Evidence to record |
|---|---|---|
| Hardware/environment | CPU tokenizer already works; future preflight verifies Python, PyTorch/CUDA build, device availability and VRAM free; no changes to production | driver, dependencies and versions; allocated and reserved peak VRAM; baseline retained |
| Narrow duration-only | Start with manually corroborated/aligned real target durations, frozen acoustic modules; first 5–20 optimizer steps | finite loss/gradients, exact parameter deltas and frozen checks, save+reload; not proof of correct pronunciation |
| Development comparison | If timing/prosody warrants, pilot 200 optimizer steps; evaluate before larger runs | source-group dev metrics, blind A/B with unmodified baseline+front-end, no acoustic degradation |
| Broader supervised | If rights and evidence justify, compare text-encoder/duration experiment or full matched GAN objective. Suggested initial 1 sample/device, 1–8s clips, FP16 only if finite; accumulation 4 only after verifying GAN loop semantics; LR around 1e-5, checkpoint at 200/500/1000 steps conditional on quality | actual optimizer step count, pinned config, finite losses, runtime, peaks, checkpoints and exact dataset split, stop on regressions/OOM/nonfinite. These are starting hypotheses, not a proven fit in 8 GB. |
| Fresh test | Choose settings only on dev, evaluate locked new examples once | matched blinded counts, uncertainty and native judgments; consent/quality gates before any promotion |

For OOM, shorten samples or defer full GAN and use a correctly implemented narrower experiment; do not remove hard examples from evaluation merely to reduce memory. Training statistics and duration losses are numerical diagnostics, not speech-quality proof. No one should claim a 30–60 minute corpus or 200 steps guarantees excellent quality.

## 5. How to decide whether speech improved

- Give the same unseen sentences, target spans and matched stochastic seed schedule to baseline and candidate. Randomize version order; hold model, text and audio identity stable throughout the study. Judge the highlighted word only, and separately collect whole-utterance naturalness, phrase-boundary correctness and surrounding-word regressions where needed. Keep reviewer dialect scope and disagreements without exposing identity. Aim for at least two independent native listeners if available; a one-listener study remains explicitly provisional.
- For comparable evaluated pairs, report N, wrong→right, right→wrong, both right, both wrong, skips and unrated. Paired improvement in fraction correct is (wrong→right minus right→wrong)/N. Also report separate denominators for each side; do not count skip as wrong. With repeated contexts and reviewers, avoid treating correlated ratings as independent samples; summarize by sentence/source group and report paired/cluster uncertainty. Use ASR CER/WER and timings only as diagnostic secondary measures.
- Proposed conservative gate for a larger future test: clear targeted improvement (e.g. +10 percentage points over the strongest baseline) with no clinically or linguistically meaningful deterioration in naturalness or intelligibility, no systematic harm to correct controls (e.g. no more than 5 points worse); uncertainty and reviewer disagreement must be considered. Thresholds are experiment design, not existing results, official requirements or proof of generalization.
- Do not use the historical 547 reviews or familiar eight paired items as held-out proof. They identify useful research directions and provide development regressions. If quality remains unclear or decreases, preserve the current production pronunciation behavior and report inconclusive results honestly.

## 6. Alternative projects and collaboration

* [NOHCHO toolkit](https://github.com/alpha-service/chechen-language-toolkit) already offers MT, TTS interfaces, corpus catalogue, and evaluation components. Chechen Speech Check should complement it with human pronunciation review/import/export, not claim to be the first Chechen TTS.
* [Chechen TTS](https://github.com/commander-error404/chechen-tts) already has an MMS baseline and requests native feedback. A useful external pilot would be a reproducible, rights-cleared comparative review, optionally followed by contribution to their tooling. No partnership/adoption is assumed.
* [OmniVoice language list](https://github.com/k2-fsa/OmniVoice/blob/master/docs/languages.md) does not currently list Chechen; their [specific Chechen fine-tuning discussion](https://github.com/k2-fsa/OmniVoice/issues/185) documents interest in adding a new language via a future aligned dataset. This is a separate TTS family, not the previously encountered ASR model with a similar name. It is an alternative research path only after checking its exact model, data, license, local hardware and standalone quality; do not presume native support or download it as a shortcut.

## 7. A lawful release

The independent review application and any independently authored code may be licensed separately from the speech model. The [Meta MMS model card](https://huggingface.co/facebook/mms-tts-che), [MMS code license statement](https://github.com/facebookresearch/fairseq/blob/main/examples/mms/README.md#license), and [CC BY-NC 4.0 legal terms](https://creativecommons.org/licenses/by-nc/4.0/legalcode.en) permit noncommercial adaptation/redistribution subject to terms. A published fine-tuned MMS-derived model or compatible adapter cannot be relicensed as unrestricted MIT; retain NC, attribution, original work links, modifications and upstream notices. Noncommercial refers to the use's purpose, not merely a free download. It does not itself clear recording, personality, or other third-party rights.

If a quality-improved checkpoint is eventually supported by evidence and explicit release approval, release it in a separate research model repository, with base_model/license metadata, upstream citations, required attribution, model revision/hash, data provenance and permitted scope, changes, repeatable configuration/evaluation, limitations and safety notes. Never publish raw private labels, model weights, any person-identifying recordings, internal paths or credentials in the public application. Do not market a research checkpoint as a commercially usable or wholly open model.

**Immediate next work**: test input normalization and carefully isolated context/boundary variants on approved local examples with unchanged base weights, document actual token differences, collect blinded native votes on new examples and correctly pronounced controls. Request distinct permissions and assemble verified paired natural speech before the next supervised training phase. Model quality is a result to measure, not a feature to promise.

**Кратко:** найдено и реально проверено, что стандартный токенизатор MMS игнорирует запятые, прописные буквы как условные знаки ударения и некоторые псевдопалочки. Это исправляется нормализацией/контекстной фонетической разметкой и, позже, обучением явного представления фонем и просодии на разрешённых текст-аудио парах. Бинарная оценка полезна для поиска ошибок и проверки исправлений, но не задаёт точную правильную звуковую цель. Исторический timing-only эксперимент был реальным, однако не подтвердил улучшения произношения; полной обучающей базы с необходимыми правами пока нет. Новое обучение, скачивание весов и публикация в рамках этой проверки не выполнялись.
