# Chechen Speech Check

**Compare two speech recordings. Find which words got better or worse before you release a model.**

Chechen Speech Check is a free, open-source tool. A speech-model update can fix one word while breaking another. Compare two recordings of the same text and find which selected words sound better and which need more work. The tool records the judgments; it does not change either model.

![Illustrative generated tones and fabricated labels—not speech quality evidence](docs/how-it-works.png)

*Illustrative demo: generated tones and fabricated labels, not speech quality evidence.*

**For developers:** import your own audio, let a listener judge the highlighted word without seeing which version produced it, and get a report showing improvements, new errors and unchanged results. Export labeled evidence for future developer-controlled model learning or a private shortlist of recordings to retest. [Test spoken-input variants](ORTHOGRAPHY_PRONUNCIATION.md) while preserving the original written text; a variant still needs native review.

**For reviewers:** listen, then tap Correct, Incorrect or Skip. The next recording appears automatically. After the second answer the pair is saved. No model or account needed to review.

Everything runs locally by default. You may choose to send saved judgments to a configured local collector, without audio, text or notes. This experimental alpha evaluates speech; it does not automatically train or correct models.

**Controlled workflow example:** the project owner rated six prepared Russian/English pairs; all 12 individual judgments matched their intended labels (12/12). This verifies the review workflow only, not pronunciation quality, model improvement or independent adoption. See [Research status](RESEARCH_STATUS.md) for early evaluation results and limitations.

Current version: **v0.2.4-alpha**. Experimental alpha, not a hosted collection service.

**Start in three steps**

1. [Launch the local demo](#1-try-it-in-five-minutes).
2. [Use your own recordings or model](#2-compare-your-own-speech), or [use the optional local MMS adapters](LOCAL_MODELS.md).
3. Listen and tap the three answer buttons; the developer reads the report.

Just want to hear text? [Optional local Speak page](LOCAL_MODELS.md#hear-a-short-text-in-your-browser-optional-baseline) uses an existing permitted MMS model, with no claimed pronunciation correction.

[Optional coding-assistant prompt](INTEGRATION.md) · [Feedback flow and privacy](FEEDBACK.md) · [Development and learning plan](V03_PRODUCT_AND_LEARNING_PLAN.md)

**Already have two lists of rendered WAVs?** [Import paired JSONL/CSV manifests](PAIRED_MANIFEST_BRIDGE.md) with exact target spans instead of renaming files. [Optional local regression gate](REGRESSION_GATE.md) checks a sealed human comparison against a declared zero-protected-regression policy; a separate private tester receipt is optional. [Existing Piper/HF engine export recipes](ENGINE_EXPORT_RECIPES.md) require no additional Speech Check integration package.

[Русский](README_RU.md) · [Contributing](CONTRIBUTING.md) · [Roadmap](ROADMAP.md) · [Research evidence](SOURCE_AUDIT.md) · [Release checks](RELEASE_CHECKS.md)

## 1. Try it in five minutes

For v0.2.4-alpha, download the version source archive or clone the matching repository tag. Open a terminal in the folder containing `server.py`. You need Python 3.10+ and a modern browser. The core review app needs no dependency installation, API key, GPU, or model download. [Optional model adapters](LOCAL_MODELS.md) need your own pre-provisioned compatible model environment.

**One-command start:** on Windows double-click `START_DEMO.cmd` (Python must already be installed), or open the source folder in a terminal:

```console
python quickstart.py
```

On Windows use `py -3 quickstart.py` if needed; on Linux/macOS use `python3 quickstart.py`. The launcher selects an available loopback port and opens your browser. It saves demo judgments in the private study-specific journal under your home folder (`~/.chechen-speech-check/`); it prints the actual address. Supply an explicit private `--ratings` path if you plan to analyze the journal separately. No package installation, model fetch or feedback connection is performed by default. Ctrl+C stops the foreground server. Use `--no-browser` to print the address instead of opening a browser. To resume on a different automatically selected port, retain and restore your private reviewer ID, or use an explicit stable free port and the same browser profile.

**Manual/advanced start** (with your own journal path):

Windows (PowerShell):

```powershell
py -3 --version
py -3 server.py --dataset demo/manifest.json --ratings local/ratings.jsonl --port 8765
```

If the Python launcher is unavailable, use `python`. Linux/macOS:

```sh
python3 --version
python3 server.py --dataset demo/manifest.json --ratings local/ratings.jsonl --port 8765
```

Open **http://127.0.0.1:8765/** on the same computer. The default quick review shows one recording at a time. Listen and choose Correct, Incorrect or Skip for the highlighted word. Your first choice opens the second take; your second choice saves the whole pair and advances automatically. No separate Save click is needed in quick review. You can go back to the first take before submission or explicitly revisit a saved pair. If saving fails, the current pair remains available for retry. Press Ctrl+C in the terminal to stop the server. Use the same browser profile to resume. These examples use port 8765; choose a different unused port if necessary and open the URL printed at startup.

The local server caps concurrent request workers. If it reports HTTP 503 (busy), wait briefly and retry; closing unused review tabs can help. A client that disconnects or stops communicating may not receive the response. If a rating save was interrupted, first check your saved progress and reload if needed. Do not edit the journal to work around a busy server. The first public alpha CI exposed a Windows overload-response issue; the prior 0.2.1 patch addressed it. See [issue #4](https://github.com/1elamaksimilians-glitch/chechen-speech-check/issues/4) and the [verification record](RELEASE_CHECKS.md).

In Review, binary ratings become available after playback has started for that take; Skip stays available if you cannot listen. This only checks player activity, not that anyone heard or understood the audio. The advanced tools provide the side-by-side review, notes, search, filters, navigation, reviewer-ID restore and reports. Open them when needed; the default is the short review. Optional keyboard shortcuts (off by default) work only when their dedicated panel is focused, not while typing in notes: 1/2 play, Q/W/E left correct/incorrect/skip, A/S/D right correct/incorrect/skip, Enter save, [/] navigate. The mappings can be changed.

**The six bundled WAVs are original synthetic non-speech test tones.** They verify playback, blinding, rating, saving and export. Use dummy ratings to try them; they cannot establish pronunciation quality. See [demo provenance](demo/README.md).

After a demo pair has been saved automatically, inspect the local report in the review tools. To generate a file from the earlier manual-start example, run the analyzer in a second terminal (use your explicitly chosen private ratings path, or the default study-specific journal under your home folder, if you used the one-command launcher):

```console
python3 analyze.py --dataset demo/manifest.json --ratings local/ratings.jsonl --out local/report.json
```

Run the standard-library tests:

```console
python3 -B -m unittest discover -v
```

The [CI workflow](.github/workflows/ci.yml) is configured for Windows and Ubuntu, Python 3.10 and 3.13, on a public repository. See [release checks](RELEASE_CHECKS.md) for what has actually run.

## 2. Compare your own speech

1. Choose one question for every item: e.g., "Is this highlighted word pronounced correctly here?" Select the target before hearing which variant performed better.
2. Organize two matched, nonempty **PCM WAV** renders of each sentence. Define A as the baseline and B as the candidate. Keep text, preprocessing and production settings matched, except for the intended comparison. Obtain permission for the specific use of each recording and text.
3. Put your audio, manifest and ratings outside the source repository. A minimal manifest (paths refer to your own files):

```json
{
  "schema_version": 1,
  "items": [
    {
      "id": "sample-01",
      "text": "Please read this aloud.",
      "target_start": 7,
      "target_end": 11,
      "audio_a": "baseline/sample-01.wav",
      "audio_b": "candidate/sample-01.wav"
    }
  ]
}
```

Here, `text[7:11]` is `read`. Offsets are **Unicode code points**, start inclusive, end exclusive, in the exact stored string, not UTF-8 bytes or JavaScript UTF-16 indices. Do not normalize the string after computing offsets. Select the complete intended word (or explicitly intended multi-word span), including combining marks. These are the dataset author's exact spans, not automatic linguistic boundaries. Use unique, stable, printable IDs and relative audio paths with forward slashes; do not use absolute paths or `..`. The server expects 1–10,000 items and PCM WAVs no larger than 128 MiB each.

**Import shortcut:** Prepare a UTF-8 TSV with tab-separated header columns `id`, `text`, `target_start`, `target_end`, and two folders containing matched `<id>.wav` PCM files. Use portable IDs starting with an ASCII letter or digit and containing only ASCII letters, digits, `_` or `-` (no Windows-reserved names or case duplicates). Choose a fresh output directory outside the repository; the parent must exist.

```console
python3 prepare_dataset.py --items ../private/items.tsv --audio-a ../private/baseline --audio-b ../private/candidate --output ../private/listening-set
```

Use the generated manifest as the dataset. This imports recordings you already own or have permission to use, not a shared corpus. If you already have a compatible licensed local MMS-TTS model, the [optional TTS adapter](LOCAL_MODELS.md#generate-two-speech-variants-tts) can instead generate matched pairs; no model is included.

```console
python quickstart.py --dataset ../private/listening-set/manifest.json --ratings ../private/study-ratings.jsonl --port 8765
```

4. Keep model identities and the A/B mapping private during review. The left/right order is randomly assigned; exact numerical balance is not guaranteed. A judgment concerns only the highlighted span, not the entire sentence. A skip is excluded from binary correctness; missing answers are not errors.
5. The interface supports optional notes for each rendering and a general context note. Use a pseudonymous reviewer ID, not your personal name. On a shared computer, retain your own profile or explicitly restore your own reviewer ID; do not assume one browser profile corresponds to different independent reviewers. The local raw journal and raw export may still contain private notes and identifiers. Keep them private and preserve backups for the study operator.
6. Treat study material as immutable. Stop/restart the server and choose a new ratings journal if you change the manifest or WAV content. If the browser's session or item's saved revision is stale, or local data has changed, reload it and listen again before submitting. The server verifies the exact WAV bytes and prevents a concurrent server process from using the same rating journal. Do not edit/replace/delete the journal or its lock sidecar while the server is running. Stop the server before managing a journal or restoring a backup. Use a regular local filesystem, not a network/cloud-sync filesystem; the OS advisory lock may not protect those mounts.

A compatible v0.1 bound ratings journal can be resumed in v0.2; keep a backup and do not rewrite older rows. Legacy unbound rows can be analyzed separately but are not accepted as verified evidence.

### 10–15 minute independent tester quickstart

If you already have permission to compare your own short model outputs, this is a small practical trial, not a representative benchmark:

1. **2 min:** run the synthetic demo and confirm both recordings play, the target is highlighted, and rating and saved progress work. Record your app version (`python3 server.py --version`), Python version, OS and browser.
2. **3–5 min:** select 3–5 brief new sentences with one clear target each. Prepare two matched WAVs per sentence using your own authorized A/B renders; use the importer above, with the target span chosen before evaluation. For exact offsets, Python's `text.index(target)` and `start + len(target)` count code points; if the word repeats, specify the intended occurrence.
3. **3–5 min:** start the private manifest with a fresh journal, listen in random order and assess each take without opening the unblinded report. Skip if unsure. Reopen or refresh once to confirm saved ratings resume. Do not edit the WAVs or study journal.
4. **2 min:** read the local paired report. Check that the selected occurrence is highlighted, both takes play, ratings persist, and `dataset_binding.status` is verified. For 3–5 fully assessed items by one reviewer the paired denominator must match that count; any skip reduces it. Improvements + regressions + both-correct + both-incorrect must equal the paired denominator. A candidate may legitimately be worse; the tool passes when its counts agree with the recorded decisions, not when B wins.

**If something fails:** note the exact step and expected versus observed result; try to reproduce on the synthetic demo. Report via the bug form with version, platform, browser and minimal steps. Do **not** attach a private manifest, WAV, raw ratings, report with sensitive cues, identifiers, notes or secrets. Sharing actual recordings, raw decisions or a voluntary package is never needed to report a bug. For research feedback, provide only authorized aggregate counts and explicitly state the number of listeners, eligible pairs and skips. If no authorization exists, report usability without the speech content. An independent trial is valuable even if it is small or finds a failure.

## 3. Read the local result

Read unblinded reports only after the blind listening stage, since canonical A/B results can reveal the assignment. Reports can include target words, context cues and item IDs; keep the local report private by default.

```console
python3 analyze.py --dataset ../private/listening-set/manifest.json --ratings ../private/study-ratings.jsonl --out ../private/report.json
```

- **Improvement:** A incorrect, B correct. **Regression:** A correct, B incorrect. Both may be right or both wrong. Compare paired rates on exactly the same decided pairs; exclude a pair if either side was skipped. Show the real denominator alongside percentages. The report also includes separate per-model counts/denominators. Use `overall.paired.evaluable` as the matched denominator, and `net_delta = (b_improved - b_regressed) / evaluable`. A zero denominator yields a null fraction, not zero accuracy. Reviewer disagreement is not a verified count of distinct people.
- Use only the latest assessment for a reviewer/item pair, not every click. Counts are assessments, not independent speakers or universal pronunciation rules.
- Read grouped contexts and the review queue to prioritize follow-up listening. A word can improve after one preceding word while getting worse before a comma. A small or one-speaker subgroup suggests follow-up, not a causal or automatic correction rule. Partial spans may not qualify as whole-word contexts.
- Keep a separate set of new sentences/source groups out of rule development. Report matched improvements, regressions, skips, disagreements and sampling limitations on that untouched set. Control synthesis settings and random seeds. Do not convert a single-recording historical label into two model verdicts.

The analyzer recomputes the digest from the ordered item IDs, text, target offsets and WAV bytes before using bound ratings. If it differs, analysis fails. Legacy ratings with no digest are explicitly reported as `dataset_binding.status = unverified`; do not combine them with verified rows. The digest shows that the recordings and targets belong to the same study, not that any particular rating is truthful or authorized.

## 4. Optional manual contribution workflow

Raw export is for the current reviewer's saved decisions and may reveal canonical A/B labels; export after completing the blind review. It can contain private text notes and a reviewer ID. Do not send it by default.

To contribute to a curator, explicitly choose which eligible, binary-rated pairs to include and approve the stated consent purposes. The minimal local contribution package contains the study digest, a study-scoped pseudonymous contributor key, permission scope and selected study-scoped hashed item keys with A/B verdicts. It contains no raw manifest IDs, recording, sentence text, or free-text notes. Guessable IDs and a known study may permit linkage, so this is not guaranteed anonymous. This package is still not automatically safe to publish: it is linkable within a study. Public aggregate reporting requires distinct permission.

Downloading a contribution package does **not** upload or deliver it. Inspect the package, then share it with a curator only if you choose to. The curator must have the identical local manifest and matching authorized WAVs and respect consent. Import packages into a separate curator journal (its parent directory must exist). Repeat `--package` to import multiple files; do not point this tool at the server's live rating journal:

```console
python3 contribution.py import --dataset ../private/listening-set/manifest.json --package ../private/incoming/contribution.json --out ../private/curator-ratings.jsonl
```

Identical re-imports do not count as additional judgments; conflicting labels/consent are rejected. Preserve imported contributions and their permission scope privately. The current importer records each contributor's permission; it does not automatically produce a public-safe report, anonymize a study, filter non-consenting records for publication, or publish anything. Keep the curator journal and all analyzer reports private. Any later public aggregate needs separate consent-aware selection, sensitivity/minimum-group review and authorization. Do not disclose item-level judgments or treat contribution permission as permission to train a model. See [format contracts](FORMATS.md).

## 5. Optional text diagnostics

The separate candidate diagnostic runs without a speech model or GPU:

```console
python3 pronunciation.py --text "к1ант, хьо" --plan-commas
```

It keeps the original text, proposes conservative Unicode/palochka normalization separately, flags ambiguous forms, and lists punctuation boundary candidates. Numeric content and URLs are protected. A user-supplied local `--rules rules.json` can propose an explicitly context-scoped replacement; matches are exact and conflicts are not silently resolved. With `--target-start` and `--target-end` the proposed spans are bound to your original text. This is diagnostic candidate generation only: no synthesis, automatic language correction, inference of stress, audio timing or model updates. Every proposed pronunciation or comma strategy still requires a matched listening comparison. See the [format contract](FORMATS.md) and [model plan](MODEL_DEVELOPMENT_PLAN.md).

The new [word-boundary discrepancy tool](ORTHOGRAPHY_PRONUNCIATION.md#find-possible-word-boundary-discrepancies-in-existing-asr-suggestions) compares already available ASR hypotheses with authorized written text, suggesting spacing-only test inputs without rewriting the transcript or declaring an approved pronunciation.

### Optional book-based punctuation suggestions

The separate text-only `text_restoration.py` baseline can suggest punctuation in an unpunctuated transcript using recurring contexts from your own rights-cleared book texts. It preserves all words, their case and existing punctuation; it never replaces words or judges grammar. The default gate requires at least three examples, at least two distinct source groups and a score of at least 0.85. It can abstain completely, which is not an improvement. Audio/ASR recognition itself is unchanged.

Prepare a private UTF-8 manifest following the [punctuation baseline format](FORMATS.md#private-book-punctuation-baseline), keeping whole source books separate. First evaluate the baseline on held-out whole books, then generate unverified candidates for human review:

```console
python text_restoration.py evaluate --books ../private/books.json
python text_restoration.py suggest --books ../private/books.json --input ../private/raw-asr.txt --out ../private/new-punctuation-candidate.json
```

Whole-book evaluation reports only aggregate precision/recall/F1 on oracle word boundaries, not ASR accuracy or spelling/grammar quality. The private suggestion output preserves the original and lists exact insertions with evidence; no learned contexts or book corpus are bundled or published. Verify every candidate against the actual audio, and keep a separate new holdout before using any rule operationally.

## 6. Optional local transcript review adapter

Use existing ASR suggestions, or generate suggestions locally with the [optional MMS-ASR adapter](LOCAL_MODELS.md#generate-transcript-suggestions-asr) if you already have a compatible licensed model and dependencies. Human correction, not the recognizer, provides the reviewed transcript.

If you already have precomputed ASR transcript suggestions for an authorized audio segment (for example conversation and book recognizers), `asr_review.py` prepares a separate editable human-review template. It runs without a GPU or a recognizer model; it does not operate the recognizers or replace the listening interface. It does not import historical private review forms.

```console
python3 asr_review.py prepare --dataset ../private/asr-suggestions.json --out ../private/asr-review.json
```

Open `web/asr_review.html` directly from the extracted source folder in an up-to-date Chrome or Edge. No server, model or account is required for this form. Select the prepared review JSON, confirm you have permission to review it privately, and choose the matching WAV folder or individual files. It checks WAV SHA-256 locally before playback. Listen to the full segment, choose a preferred suggestion or write a transcript, and select an explicit human decision: confirmed (exactly matches the selected suggestion), corrected (human-edited text), skip, unclear or disfluent. Pending remains unreviewed. Progress in this form is local to the open page; download the `asr-answers.json` before closing, keep it in your private study folder, and choose the same review and saved answer file to resume. Adjust the CLI input path below to that file. Treat answers as private.

Alternatively, without the browser form, create an editable blank answer template and fill it manually:

```console
python3 asr_review.py template --review ../private/asr-review.json --reviewer local-reviewer --out ../private/asr-answers.json
```

Use the form's saved answer file (or the manually edited template) in the next command. Skip/unclear/disfluent entries do not become transcripts.

```console
python3 asr_review.py ingest --review ../private/asr-review.json --answers ../private/asr-answers.json --out ../private/human-transcripts.jsonl
```

Use new output filenames. See [the adapter schema](FORMATS.md#optional-transcript-review-adapter) to prepare the original suggestions. The adapter verifies bound local audio, retains recognition provenance and explicit rights declarations, and marks all ingested records as **not training-eligible**. A permission declaration is not proof of permission, and a human transcript is not a pronunciation score or a confirmed training target. No public model, automation, ASR accuracy comparison, or training follows from creating a review template.

## Optional future training curation (not a trainer)

Actual new model training is separate from rating and feedback. If you have full transcripts from human review of authorized natural speech, a frozen source-group split, and purpose-specific rights and consent evidence, the private `training_candidates.py` tool can prioritize clips for a human admission check. It requires agreeing full-transcript reviews and distinguishes ASR training permission from TTS voice training permission. Choose `--book-only` for explicitly attested matched ebook/audiobook material; a printed book is not automatic ground truth for audio.

```console
python3 training_candidates.py --review ../private/asr-review.json --transcripts ../private/review-first.jsonl --transcripts ../private/review-second.jsonl --rights ../private/rights.json --split ../private/split.json --purpose asr --book-only --out ../private/new-curation-queue.json
```

This command accepts no A/B pronunciation labels as training examples, reads no voice model, runs no training and admits **zero training items**. A candidate still requires verified independent human review, actual source rights, consent, and leakage/quality checks before any separately approved training batch. Its queue stays private, including identifiers and reasons for rejection. See [the curation schema](FORMATS.md#private-training-curation-queue) and [the separate model plan](V03_PRODUCT_AND_LEARNING_PLAN.md).

## Why this exists

Earlier private listening and recognition experiments are documented in [Research status](RESEARCH_STATUS.md), including gains, regressions, limitations and the next validation steps. The alpha is an evaluation tool, not evidence that a new model is generally more accurate or widely adopted. See [source audit](SOURCE_AUDIT.md) and [pilot protocol](PILOT_PROTOCOL.md).

See the [source audit](SOURCE_AUDIT.md), [prior research status](RESEARCH_STATUS.md), [future evaluation protocol](PILOT_PROTOCOL.md), and [ecosystem notes](ECOSYSTEM.md). No private recordings, raw pilot data or model weights are distributed.

## Desired impact — to be measured

We aim to reduce the time and ambiguity of native-speaker review and help developers catch real target-word regressions, without extracting private speech. The plan is to measure operator setup time and reviewer time against a manual review workflow, native-verified follow-up errors on new contexts, independent reproductions of the workflow, and one consented evaluation in another language. These benefits have not yet been measured; [impact criteria and roadmap](ROADMAP.md#impact-checks-measure-dont-promise).

## Scope, privacy and licensing

This development version supports local review, reporting, manual contribution packages and a separately enabled, consent-scoped feedback loop for a local collector. Offline local review is the default and has no external API requirement. When the optional feedback connection is configured and the listener consents, minimal decisions are queued for the designated collector, not recordings, sentence text or notes. The core review app does not synthesize voices. Optional pre-provisioned local adapters can synthesize A/B test inputs or suggest transcripts, but none of these features trains or automatically corrects a model, certifies an accent, or turns judgment labels into supervised speech waveforms. Context findings and candidate rankings are hypotheses. See [feedback data flow and privacy](FEEDBACK.md).

Keep the app on loopback and use trusted local datasets and users; do not expose it through a public tunnel or treat a pseudonym as authentication. See [security policy](SECURITY.md) for reporting risks.

The original application code is under [MIT](LICENSE). The license does not convey rights to outside recordings, text, models, or datasets. Optional Meta MMS research has a separate [model development plan](MODEL_DEVELOPMENT_PLAN.md) and [model/data licensing terms](LICENSE_MODELS.md); do not apply MIT to restricted pretrained or derived weights. For contributing data, follow the [consent and provenance guidance](CONTRIBUTING.md). No public partnership or independent usage is claimed.
