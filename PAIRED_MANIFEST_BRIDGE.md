# Paired-manifest bridge

Turn two existing TTS output manifests into a normal Chechen Speech Check dataset without renaming files manually or rebuilding the reviewer. Works with prepared waveforms from any engine. No model invocation, upload, normalization, guessed targets, new UI, dependencies, or training.

It delegates to the unchanged project's adjacent `prepare_dataset.py` / `validation.py`. The exact local core is required; no search of sibling projects or separate engine dependencies.

## One-minute mechanical smoke test (PowerShell)

Run from the extracted source directory. The generated examples are fabricated non-speech PCM, **not pronunciation quality evidence**.

```powershell
$demo = Join-Path $env:TEMP ("csc-bridge-" + [guid]::NewGuid().ToString("N"))
python -B make_synthetic_example.py --out $demo
$bridgeArgs = @(
  "--a", "$demo\engine_a\a.jsonl",
  "--b", "$demo\engine_b\b.csv",
  "--targets", "$demo\targets.tsv",
  "--audio-root-a", "$demo\engine_a",
  "--audio-root-b", "$demo\engine_b",
  "--output", "$demo\review"
)
python -B paired_manifest_bridge.py @bridgeArgs --dry-run
python -B paired_manifest_bridge.py @bridgeArgs
python -B server.py --dataset "$demo\review\manifest.json" --ratings "$demo\synthetic-ratings.jsonl" --port 0
```

Open the loopback address printed by the server, or use its unchanged reviewer. It does not use a public server or sharing endpoint. Stop this synthetic server with Ctrl+C. Expected dry-run result: 3 pairs, 1 exact-PCM control, 2 differing waveforms, no output directory. The real invocation should report PREPARED and six exact copies; the private receipt records the exact planned and final manifest hash. The default CLI prints only redacted preparation counts/status, encoded as ASCII JSON, so it remains usable when a Windows console cannot represent a Unicode destination. Use the explicitly supplied output directory to find the manifest. If you enter test ratings, they are synthetic mechanics-only test data; never import into a real language study.

## Your own data

Both A and B have exact fields `id,text,audio_path`. JSONL (one object per line) and CSV are accepted; row ordering may differ; optional UTF-8 BOM is accepted. A and B must have the same literal ID set and exact literal text, including whitespace, punctuation, and Unicode normalization form. Do not copy different TTS input spellings as if they were the same canonical display: this bridge is for the same display text. A distinct experiment must establish its own technical provenance separately.

**A JSONL**

```json
{"id":"sample-01","text":"🔬 Demo: Ӏа.","audio_path":"renders/out-17.wav"}
```

**B CSV**

```csv
id,text,audio_path
sample-01,🔬 Demo: Ӏа.,other/out-12.wav
```

**Targets TSV** (tabs separating the three fields)

```tsv
id	target_start	target_end
sample-01	8	10
```

Targets may also be CSV or JSONL. Offsets are **Unicode codepoints, end exclusive** (Python indices, not UTF-16 offsets). `text[8:10]` is the intended target here. No word search or fuzzy match. A split combining mark is rejected. The same validated target is used for both waveforms, and neither engine name nor source filename is exposed in the reviewer.

```powershell
python -B paired_manifest_bridge.py --a a.jsonl --b b.csv --targets targets.tsv --audio-root-a .\a_audio --audio-root-b .\b_audio --output C:\private\new-study --dry-run
```

After a successful preflight, run the exact same command without `--dry-run`. Optional `--private-details` includes the old private absolute destination path and source/study hash bindings in stdout, as ASCII-escaped JSON. Keep that output local; never include private paths or identifying hashes in shared CI logs. The returned programmatic bridge result and on-disk private receipt are unchanged. The output directory must not already exist. Output is the standard `manifest.json`, exact original PCM WAV copies in `audio/a` and `audio/b`, plus a **private** `bridge_receipt.json` with source manifest SHA-256, literal text hashes, codepoint ranges, exact WAV/decoded-PCM hashes and format counts. It contains private stable IDs and hash bindings; it is not an anonymous public impact report. No original text or source path appears in the receipt, but the normal local dataset manifest necessarily contains the supplied text.

## Refusals and practical limits

- Refuses duplicate or mismatched IDs, text mismatch even after Unicode normalization, missing/invalid targets, malformed/nonfinite JSON, extra columns, and invalid UTF-8.
- Relative ordinary PCM WAV paths only under each explicit local audio root; rejects traversal, absolute paths, UNC/ADS, symlinks/junctions, reserved names, malformed or truncated PCM. No transcoding.
- Rejects duplicate raw file, hardlinked file, or same decoded PCM (including a changed WAV header) across different IDs. Byte-identical or same-PCM A/B **for the same ID** is accepted as an explicit no-change control. Same spoken utterance with different encoding/sample rate/processing is not detected as duplicate by this literal PCM fingerprint; do not infer semantic independence.
- Uses the existing validation limits: 10,000 rows, 16,000 codepoints/text, 8 MiB each input/output manifest, 128 MiB per WAV; bridge additionally limits total WAV input to 4 GiB. Staging plus final output may require roughly double the WAV bytes. `--dry-run` reads and validates explicitly named input files but creates no output. It does not reserve free disk space or make files immutable.
- No existing output is replaced. Source manifests are rechecked and source WAV copies are verified against preflight identity/hash; import is delegated to the project's original exclusive-create importer. If a final receipt/verification fails, preserve the newly created data for inspection rather than issuing broad cleanup. As with ordinary local tools, do not edit the source/destination directories concurrently during a run.
- A successful bridge proves pairing/format/integrity mechanics only. It does not establish native pronunciation accuracy, licensing, or independent data provenance. Only process recordings/text you are permitted to use.

## Local regression tests

```powershell
python -B -m unittest -v test_paired_manifest_bridge.py
```

The tests use temporary fabricated PCM only, verify Unicode literal consistency, path and duplicate rejection, source mutation detection, exclusive output, and actual unchanged Speech Check loopback server and exact blinded audio endpoints. No external traffic or user ratings. A file-symlink creation test may be skipped if Windows does not permit symlinks; Windows junction and hardlink regressions remain independent.

## Optional private tester receipt

After a local review, explicitly export/choose the ordinary Speech Check ratings JSONL that belongs to the exact selected manifest. Keep that export and its WAVs stable while running the receipt tool. The following is for the fabricated smoke example above, after creating synthetic test ratings (do not mix with real assessments):

```powershell
python -B tester_receipt.py --manifest "$demo\review\manifest.json" --ratings "$demo\synthetic-ratings.jsonl" --output "$demo\private-tester-receipt.json" --evidence-kind synthetic-mechanics --acknowledge-private-output
```

For real material, `--evidence-kind owner-authorized-speech` is a **tester-selected classification**, not an independent rights/accuracy assessment. The optional `--setup-seconds` / `--review-seconds` are your own measured whole seconds. Setup starts when prepared A/B inputs and targets are available and ends at the first playable review card, including preparation/launch. Review starts at the first available card and ends after the final saved answer, including listening. Omit unmeasured times (stored as null). The utility never invents or collects browser timing.

This separate receipt contains only the local verification tool version, general OS family, explicit evidence classification, optional reported elapsed counts, reviewer-identifier/item coverage, paired and per-version count denominators, and cautious interpretation. It reuses the unchanged core analyzer and checks the exact study binding. It **does not** include target/source/item/reviewer IDs, text, notes, audio, hashes identifying the study or source, file paths, exact timestamps, or machine identifiers. The verified binding is not proof of authentic human judgments. Skipped takes do not count as errors and any skipped pair is excluded from paired evaluation.

Creating the receipt requires the explicit `--acknowledge-private-output` flag before any input read; it is **not consent to publish**, and the file is deliberately labeled private-only. Aggregate counts from small datasets can still be sensitive or identify an individual. There is no public upload, share button, sharing permission, or automatic release; any sharing is a separate future decision. Fresh output only, no overwrite. Never present the fabricated example as language accuracy or training evidence.

Receipt regression:

```powershell
python -B -m unittest -v test_paired_manifest_bridge.py test_tester_receipt.py
```

The receipt tests use fabricated bound server-compatible rating rows only. They verify explicit local opt-in, exact binding/mutation refusals, coverage and paired denominators, absence of raw identifiers/private fields, no fabricated timings, and no existing output replacement.
