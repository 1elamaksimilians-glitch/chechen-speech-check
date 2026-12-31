# Model licensing and optional MMS research

**Status (2027-01-01):** Research and release policy. No weights have been trained, downloaded, or released as part of this document. Commands and numerical parameters below are a proposed investigation, not a validated training recipe on an RTX 3060 Ti.

## 1. Can we fine-tune and publish Meta MMS-TTS?

Yes, in principle, for genuinely non-commercial research. Meta's [Chechen checkpoint](https://huggingface.co/facebook/mms-tts-che) is licensed **CC BY-NC 4.0**. Its [MMS documentation](https://github.com/facebookresearch/fairseq/blob/main/examples/mms/README.md#license) explicitly places MMS-specific code and weights under the same license. Sections 1(i), 2(a)(1) and 3(a) of the [CC BY-NC 4.0 legal text](https://creativecommons.org/licenses/by-nc/4.0/legalcode.en) describe the relevant scope and attribution obligations: modification and non-commercial redistribution are allowed, with attribution, license notice, and an indication of changes. Section 1(i)'s subject is the definition of NonCommercial; the license's numbered definitions may render differently in different formats.

The purpose of the use matters: simply charging no fee or being an individual does not automatically make the project non-commercial. CC does not itself grant all privacy, publicity, or third-party rights. Do not treat this as legal clearance for paid services, advertising-supported videos, or other revenue-oriented uses. If a use is borderline or commercial, obtain separate permission from the relevant rights holders or use a properly licensed alternative. Do not assume that a complimentary subscription, or an API grant, resolves the NC question. Applying for OSS support for the independently licensed tool is cleaner than relying on a restricted checkpoint as the project.

A derivative checkpoint, an adapter containing or based on these weights, or vendored MMS-specific code must not be presented as unrestricted MIT/Apache software. Preserve the NC restrictions and notices for all applicable upstream material. CC BY-NC is not an OSI open-source software license: see [Open Source Definition, item 6](https://opensource.org/osd).

### Artifact boundaries

| Artifact | Proposed policy |
|---|---|
| Independently written Chechen Speech Check application, review UI, evaluator and tests | Use the maintainer-approved MIT license for the original application code. This independent code accepts ordinary text/local WAV files, has no MMS requirement, and does not inherit the checkpoint license merely by comparing outputs. |
| Independent optional tooling calling MMS/Transformers | Keep the distinction between our own source, upstream dependencies, and the checkpoint. Do not copy MMS-specific NC source into the general code license. Check dependency licenses and preserve notices. |
| MMS base weights, fine-tuned weights, adapters and converted full training checkpoint | Outside the core repo and normal releases, in local private research storage first. Preserve upstream CC BY-NC 4.0; publish a research checkpoint separately only after data rights and acceptance gates are met. Do not imply it is a commercially usable or wholly open model. |
| Training corpus, transcripts, human labels and public example audio | Rights and permissions are independent of software and checkpoint licenses. Use only items with documented scope. |
| Generated output audio | Do not assume all generated audio is automatically licensed the same way as the weights, or that it is cleared for commercial use. Keep the MMS experiment noncommercial and evaluate separate output rights before redistribution. |

A plain open source local evaluation tool is already a useful standalone release. Model training is an optional future stream, not a dependency, and not a criterion for telling users the tool works.

## 2. Dataset admission and documentation

Collect clean Chechen speech with accurate, native-checked text. Begin with one consistent, consenting speaker who permits the specific training purpose and any contemplated dissemination of the trained model; multiple-speaker training of a single-speaker checkpoint is not the first experiment. Independent speakers may separately provide evaluation labels. Never use a person's voice to train/clone when they have only permitted pronunciation checking. No celebrity/film voice imitation, private recordings, downloaded film/music audio, or externally sourced recordings with ambiguous rights in a publishable training set.

Separate permission to **train**, **redistribute source recordings**, **redistribute transcripts**, **publish derived models**, and **publish example audio**. Keep signed permissions and personally identifying information private. A dataset manifest should record a pseudonymous speaker ID, recording/session ID, item ID, relative path, audio SHA-256, text SHA-256, sampling rate, duration, transcript status, dialect/variant if voluntarily provided and appropriate, source/creator attribution, and permission scope. Hash text groups and audio before splitting. Upload nothing by default. Published sample manifests must omit private paths and identifiers.

Human ratings of generated speech are valuable **evaluation labels**, not clean target waveforms. Do not treat a "correct" label for one highlighted word as proof the surrounding sentence is correct. Do not treat an unreviewed item as incorrect or use synthetic mistakes as target speech. Use real, authorized text/audio pairs for ordinary supervised VITS training. Keep correction rules based on word context rather than silently replacing surface text or assuming universal dialect rules.

## 3. Reproducible research path for one 8 GB GPU

### A. Verify before training

- The [Chechen base config](https://huggingface.co/facebook/mms-tts-che/blob/main/config.json) specifies 16 kHz, single-speaker VITS, stochastic duration prediction; its [tokenizer config](https://huggingface.co/facebook/mms-tts-che/raw/main/tokenizer_config.json) uses Cyrillic directly (no UROMAN, no phonemizer). The model page currently reports 36.3M parameters for the inference checkpoint, not the memory footprint of full training.
- Preserve the original checkpoint, tokenizer, and existing working speech pipeline. Use a new isolated environment and a new output directory. Record the upstream git commit, model revision, SHA-256 of local model/data artifacts, Python, PyTorch/CUDA, Transformers, Datasets, Accelerate, GPU driver, and actual argument values. Pin dependencies once a verified combination works; do not install global packages or use unreviewed downloads. Disable automatic Hub publishing, external experiment loggers, telemetry, and any dataset upload.
- Meta's [official MMS README training section](https://github.com/facebookresearch/fairseq/blob/main/examples/mms/README.md#fine-tuning) points to [ylacombe/finetune-hf-vits](https://github.com/ylacombe/finetune-hf-vits). Use a pinned, reviewed version of this MIT-licensed trainer or equivalent local code. Its full GAN path needs the matching discriminator and a Cython monotonic alignment extension; inference alone does not provide a complete trainer. Confirm the compiler/build availability on Windows and small finite-loss smoke test locally before undertaking full training. Do not change the existing production environment. An absent build dependency is a blocker for this recipe, not permission to install unrelated system software.
- Verify tokenizer round trip and coverage on native-approved sentences, including palochka variants. Keep original text alongside canonical Unicode text. Normalize numeral-like `1` only in Chechen letter contexts into Cyrillic palochka (`ӏ`/`Ӏ`); preserve real numbers. Check model token IDs/OOV explicitly. Check whether punctuation is consumed, ignored, or represented by the tokenizer; do not assume a comma has its own token. Use prosody-boundary alternatives in later tests, not an unconditional change to written text.
- Baseline A: unmodified MMS with recorded settings and fixed independent RNG seeds. Baseline B: same weights plus any independently documented input normalization/context/prosody rules. Both evaluated on identical sentences; actual fine-tuning must beat the best fair baseline, not a deliberately misconfigured baseline.

### B. Small, authorized pilot corpus and holdouts

Plan numbers, not existing assets: collect a first 30–60 minutes of aligned clean natural speech from a consenting speaker, then expand toward 2–5 hours if useful. Keep natural punctuation/pronunciation in context. Record or cut short 1–8 second utterances, preserving complete words and sentence/prosodic boundaries (avoid splices inside words). Convert a training copy to match the model's sample rate; retain unmodified originals. Filter clipping, substantial noise, long silence, incorrect transcripts, and duplicates; do not fabricate silence or alter pitch to disguise recording problems.

Create train/dev/test grouped by recording session and distinct text/context families, e.g. 80/10/10 as an initial target, and reserve at least 50–100 distinct native-reviewed held-out contexts when enough examples exist. Prevent identical or near-identical sentences across splits. Include both common words and difficult contextual pronunciation/punctuation examples plus correctly pronounced control sentences. With a single narrator, report speaker-dependent performance; do not claim new-speaker generalization.

Suggested private AudioFolder layout:

```text
train/
  metadata.csv
  001.wav
validation/
  metadata.csv
  101.wav
test/
  metadata.csv
  201.wav
```

Each split's CSV has `file_name,text` and optional authorized metadata. [AudioFolder loader](https://huggingface.co/docs/datasets/audio_dataset) supports local data. The reviewed trainer's current [data-loading implementation](https://github.com/ylacombe/finetune-hf-vits/blob/main/run_vits_finetuning.py) does not pass a data directory to load_dataset. Add a minimal, visible local-only loader for a private AudioFolder or a saved DatasetDict, with audio and text columns. Load train/validation only for training; lock test separately. Verify split counts and decoded audio arrays (pin a compatible version of datasets, as audio decoding APIs can differ). This is a proposed patch; the untouched upstream script is not claimed to accept the local folder layout directly.

### C. Actual training candidates and bounded schedule

Start RAM/VRAM checks with batch 1, short samples, one process, mixed precision if stable. The matching original discriminator is documented by Meta; the upstream converter can build a training-compatible checkpoint:

```powershell
# Examples for a future approved run in the pinned trainer directory.
# Prefer already-authorized local files; the commands do not publish.
python convert_original_discriminator_checkpoint.py --checkpoint_path <verified-local-D_100000.pth> --generator_checkpoint_path <verified-local-generator> --pytorch_dump_folder_path <new-local-train-checkpoint>
# Alternatively --language_code che retrieves the matching official files; only run after download approval.
python run_vits_finetuning.py --help
accelerate launch --num_processes 1 --mixed_precision fp16 run_vits_finetuning.py <reviewed-local-config.json>
```

Use the converter only after inspecting its code and verifying the trusted checkpoint origin; PyTorch pickle checkpoints can execute code when loaded unsafely. Validate weight keys/shapes and baseline inference equivalence before training. The trainer's configuration field names and values need a dry parser/import check once pinned. Keep `push_to_hub=false`, `report_to=[]`, `overwrite_output_dir=false`, distinct output paths, train/dev names separate, and local-only data access. For Windows start with `preprocessing_num_workers=1`, `dataloader_num_workers=0`. Use fixed seeds (e.g. 456, 457, 458 for repeated checks).

Suggested starting **experimental** settings (not measurements or compatibility guarantees):
- 1 sample/device; 4 gradient accumulation steps, only if accumulation really works in the chosen GAN trainer. Otherwise start with accumulation 1 and record the actual effective batch.
- 1–8 s duration; conservative token length cap around 200 model tokens. Verify post-tokenization lengths including blank tokens. Log any removed items rather than silently losing difficult examples.
- Learning rate 1e-5 initially; compare 5e-6 and 2e-5 only if needed. No sweep before the first validation result. Ordinary GAN training uses both generator and discriminator; retain upstream loss coefficient defaults initially, with exact values in config.
- One 5–20 optimizer-step smoke test, then 200-step pilot and evaluation, followed by checkpoints around 500/1000 steps only if earlier evidence improves. Stop for nonfinite losses, unstable speech, clipping, unexpected parameter changes, or memory failure. Log elapsed time/step and peak allocated/reserved memory, not an invented training duration.
- Try a duration-predictor-only experiment first for verified duration/prosody failures, freezing acoustic modules; optional text-encoder plus duration comparison only on independently supported contextual errors. A custom duration-only loss must use real aligned target durations and verify gradients only target intended parameters. The full VITS GAN trainer is a separate route; do not describe the duration-only path as full training or use duration loss as a pronunciation-quality proof.
- Use matching inputs/noise seeds when comparing checkpoints. Save original and candidate. If the full path runs out of GPU memory, reduce utterance length or batch (never below one), switch to a correctly implemented frozen-module experiment, or explicitly defer it. Free unrelated GPU jobs only with permission. Avoid forcing a large training run on an 8 GB card, and do not claim 8 GB is sufficient until the actual pilot verifies it.

### D. Human evaluation and safety gates

1. **Mechanics gate:** finite forward/backward losses, recorded GPU usage; intended parameters change and frozen parameters do not; checkpoint saves/reloads; waveform is audible and finite. This is not a quality finding.
2. **Data gate:** zero detected train/dev/test overlap in grouped text/audio hashes; all training and published examples have the permissions required by section 2. Keep unknown rights excluded.
3. **Blind matched comparison:** identical unseen sentences and comparable seeds/settings, A/B order randomized and hidden until scoring; highlighted target word is correct/incorrect/skip per rendition, and separate whole-utterance naturalness and comma/phrase-boundary judgments. Ask at least two independent native listeners if available, ideally three and varied relevant speech backgrounds. Never publish names without permission. Report disagreement, dialect scope, repeated-seed variability, counts and skipped ratings. Rate the target word in multiple contexts and record punctuation effects; compare the percentage correct on the same decided pairs, improvements/regressions and uncertainty (cluster intervals by sentence, not each rating as independent).
4. **Regression gate:** select settings on dev, not test. Report all candidates and the baseline on the locked test. Proposed acceptance targets for a future experiment, not claims: at least +10 percentage points on targeted difficult contexts over the strongest baseline and no more than -5 points on initially reliable controls, with enough paired labels and no systematic degradation of speech, intonation or intelligibility. If data are too sparse, listeners disagree or differences are uncertain, mark experimental/inconclusive; do not promote the checkpoint. CER/WER with a separate ASR and acoustic timing measures are diagnostic only. They are not substitutes for native pronunciation.
5. **Release gate:** do not publish a new checkpoint until quality evidence, data-license/consent audit, and explicit release approval are available. If weights are released noncommercially, publish model card with precise provenance, limitations, research purpose, checkpoint checksums and test protocol. Continue supporting the evaluation application without the model.

## 4. Attribution for a future derived checkpoint

Use a separate research artifact, for example a Hugging Face model repo. Include metadata `base_model: facebook/mms-tts-che` and `license: cc-by-nc-4.0`, link and retain original copyright/license and warranty notices supplied with the artifact, and describe each modification and prior modification notice. The base work is the Meta AI MMS project by Vineel Pratap and coauthors, [Scaling Speech Technology to 1,000+ Languages](https://arxiv.org/abs/2305.13516), 2023. Preserve the model card and full citation and license link rather than claiming the original model as our creation. Credit the training implementation and data sources separately; do not imply that Meta, Hugging Face, or OpenAI endorse this project. Include a model card disclaimer of research limitations and a completed permission audit. Do not publish private consent documents themselves.

**Russian summary / кратко:** дообучить MMS-TTS и распространять результат для реально некоммерческого использования в принципе можно по CC BY-NC 4.0, с атрибуцией и проверенными правами на данные. Не путать открытый код инструмента для оценивания с весами модели. Рабочий инструмент должен оставаться доступен без модели и видеокарты. Сначала воспроизводимая проверка на новых разрешённых примерах и слепое сравнение с исходной версией. Дообучение/публикация модели сейчас не выполнялись.
