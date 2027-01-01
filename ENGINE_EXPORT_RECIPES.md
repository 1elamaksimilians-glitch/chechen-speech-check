# Export from existing speech engines

Speech Check is a local evaluator, not an engine or a model download manager. If you already have authorized local model files and a working renderer, export two matched versions to ordinary PCM WAV and a literal table with the same IDs and display text. No engine package is required for the bundled non-speech [mechanical example](PAIRED_MANIFEST_BRIDGE.md). The following are version-pinned integration examples for already provisioned environments, not claims about available Chechen voices or tested native quality.

## Shared output contract

Freeze the evaluation items/targets first. Use one explicit stable filename per ID in a new private folder, not a filename inferred from text. For example, produce these literal JSON Lines records for each version, changing only the relative audio filename:

```
{"id":"sample-01","text":"Example target.","audio_path":"renders/sample-01.wav"}
```

Use the exact original canonical display string (including punctuation, whitespace and Unicode). In the separate target table, the exact span for `target` is 8 through 14 (end exclusive). Python codepoint indices, not UTF-16 indices. Keep the actual rendering settings and model revision in a separate private provenance record; if the technical engine input differs from canonical display, record that fact there rather than silently changing the displayed text.

For imports where the engines already output `<id>.wav`, use `prepare_dataset.py` with the ordinary TSV workflow. If filenames are arbitrary, use [paired-manifest bridge](PAIRED_MANIFEST_BRIDGE.md), which retains literal text/target identity and exact WAV bytes. Both methods expect complete ordinary PCM WAV. Create only fresh destinations outside the source checkout. Never put private render manifests, WAVs or outputs in public issue/CI logs.

## Piper (existing v1.9.3 installation)

The [official v1.9.3 CLI](https://raw.githubusercontent.com/OHF-Voice/piper1-gpl/v1.9.3/docs/CLI.md) supports a selected existing model and explicit output file. For a single input line already prepared without hidden trimming/reformatting:

```console
python -m piper_tts -m existing.onnx -f sample-01.wav --input-file one-line.txt
```

If using the [official Python API](https://raw.githubusercontent.com/OHF-Voice/piper1-gpl/v1.9.3/docs/API_PYTHON.md), an explicit filename and exact string can be passed independently. Example with an already installed voice and already authorized local model:

```python
from pathlib import Path
import json
import wave
from piper_tts import PiperVoice

text = "Example target."
item_id = "sample-01"
out = Path("fresh-private-version-a")
out.mkdir(exist_ok=False)
voice = PiperVoice.load("existing.onnx")
name = item_id + ".wav"
with (out / name).open("xb") as raw, wave.open(raw, "wb") as wav:
    voice.synthesize_wav(text, wav)
with (out / "renders.jsonl").open("x", encoding="utf-8") as f:
    f.write(json.dumps({"id": item_id, "text": text, "audio_path": name},
                       ensure_ascii=False) + "\n")
```

Run the other variant in a separate fresh directory with identical IDs and display text. Do not rely on filename timestamps or text-derived names for pairing, and do not claim that a seed is frozen unless your actual engine supports and records it. Use a single compatible voice/model already supplied by you; Speech Check does not download one. Inspect PCM metadata before import.

## Transformers / VITS (existing local environment)

The [official VITS docs (Transformers v4.35.2)](https://huggingface.co/docs/transformers/v4.35.2/en/model_doc/vits) expose the generated waveform and configured sampling rate. Do not use a floating-point WAV as though it were integer PCM; some standard readers refuse it. A finite, mono waveform in range can be converted explicitly to PCM16 with no retiming, peak normalization, pitch change or silent clipping. This is a private example with preinstalled dependencies and an already-provisioned compatible model/tokenizer directory, not an engine dependency of Speech Check.

```python
from pathlib import Path
import json
import wave
import torch
from transformers import AutoTokenizer, VitsModel

root = "existing-local-vits-model"
tokenizer = AutoTokenizer.from_pretrained(root, local_files_only=True)
model = VitsModel.from_pretrained(root, local_files_only=True).eval()
text = "Example target."
item_id = "sample-01"
# Freeze per-item seed/config before producing a matched study.
torch.manual_seed(42)
inputs = tokenizer(text, return_tensors="pt")
with torch.no_grad():
    waveform = model(**inputs).waveform
if waveform.ndim != 2 or waveform.shape[0] != 1:
    raise ValueError("Expected one mono waveform")
x = waveform[0].detach().cpu().float()
if not x.numel() or not torch.isfinite(x).all() or x.min() < -1 or x.max() >= 1:
    raise ValueError("Nonfinite or out-of-range waveform; inspect, do not clip")
pcm = (x * 32767).round().to(torch.int16).numpy().astype("<i2", copy=False)
out = Path("fresh-private-version-a")
out.mkdir(exist_ok=False)
name = item_id + ".wav"
with (out / name).open("xb") as raw, wave.open(raw, "wb") as wav:
    wav.setnchannels(1)
    wav.setsampwidth(2)
    wav.setframerate(int(model.config.sampling_rate))
    wav.writeframes(pcm.tobytes())
with (out / "renders.jsonl").open("x", encoding="utf-8") as f:
    f.write(json.dumps({"id": item_id, "text": text, "audio_path": name},
                       ensure_ascii=False) + "\n")
```

The example checks waveform structure/range before quantization and preserves the actual sample rate. The alternative variant uses its own pinned model/settings and distinct folder. Matching seeds do not prove determinism across changing hardware/versions. Verify the actual model/data permissions separately. Public test fixtures are fabricated tones; these snippets do not establish native speech accuracy, corpus licensing or independent provenance.

## Prepare and listen

```console
python -B paired_manifest_bridge.py --a version-a/renders.jsonl --b version-b/renders.jsonl --targets targets.tsv --audio-root-a version-a --audio-root-b version-b --output ../fresh-private-study --dry-run
```

Repeat without `--dry-run` only after the literal comparison passes. Start the existing local reviewer as shown in the [bridge guide](PAIRED_MANIFEST_BRIDGE.md), and use a fresh private journal. Any real voice quality claim needs separate blind human judgment. If needed, freeze a [local regression gate](REGRESSION_GATE.md) policy before collecting ratings; small samples are not a population-wide result and skip is not a pronunciation error.
