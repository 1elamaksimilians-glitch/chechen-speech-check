# Optional offline local model adapters

You do not need these adapters to use Speech Check. If you already have model outputs, use ordinary WAV import. If you already have a compatible local Meta MMS model and its Python dependencies, these optional commands can generate private audio comparisons or raw transcript suggestions. No model or package is downloaded by the tool. There are no bundled model weights, training runs, public uploads or cloud service requirements.

Read [model and data licensing](LICENSE_MODELS.md) first. Official Meta MMS weights use CC BY-NC 4.0: use them only when your purpose is genuinely within their permitted noncommercial scope, or obtain other authorization. A CLI flag or local presence of files does not establish rights. Keep model assets and all generated speech, text, provenance, manifests and ratings private. The application code is separately MIT-licensed.

**По-русски:** если уже есть совместимая локальная модель Meta MMS и разрешение на некоммерческое использование, можно открыть простую страницу Speak и услышать введённый текст, подготовить две тестовые озвучки для сравнения или получить предварительную транскрипцию записи. Основной инструмент работает и без модели. Ни один адаптер не скачивает веса, не клонирует голос, не обучает модель и не публикует данные. Параметры путей в командах ниже необходимо заменить своими разрешёнными локальными файлами. Тестовые варианты оценивает человек; ни один вариант не считается автоматически исправленным.

## Hear a short text in your browser (optional baseline)

If you only want to hear a short noncommercially authorized text, use the separate Speak page. With an already available compatible local MMS Chechen model and its dependencies, run:

```console
python speak_ui.py --model-dir ../private/mms-che-local --open
```

The default port is 8781, and `--open` opens the local browser page; choose another free port with `--port` or omit `--open` and open the printed address yourself. If the optional MMS dependencies have been installed in another local Python environment, supply its interpreter through `--python`. Paste a short single-line text (1-500 characters), confirm noncommercial use and text rights for that generation, click Generate, then listen or save the WAV yourself. No signup, model download, audio upload, hidden voice conversion, or public hosting. One CPU synthesis can run at a time; large/slow jobs may be refused or time out (default 90 seconds). Close the page and press Ctrl+C in the terminal to stop.

This is the original unmodified MMS baseline, **not an improved voice or automatic correction**. The temporary synthesis files are cleaned; browser downloads you choose remain your responsibility. Use the CLI below to retain local provenance when conducting a reproducible experiment. Actual local HTTP synthesis was mechanically smoke-tested and produced a valid PCM WAV; pronunciation itself was not rated.

## Generate two speech variants (TTS)

Requires an already available, trusted, materialized official MMS-TTS Chechen safetensors folder with tokenizer/configuration, and optional compatible torch, transformers and safetensors packages. The adapter runs on CPU and checks model files and tensor loading. It does not install dependencies, fetch a checkpoint, clone a speaker, modify model weights or infer which pronunciation is right.

Make a private UTF-8 TSV with exact tab-separated header `id`, `text`, `target_start`, `target_end`, `input_b`. Each row contains an original display sentence (also input A), one exact target span, and an explicitly proposed alternative engine input B. Offsets are Unicode code points, start inclusive/end exclusive. Keep the written display text unchanged; avoid splitting combining marks. Use portable ASCII ids. Limit: 1-64 pairs, up to 500 code points per input and 60 seconds per output.

For already permitted noncommercial use and input text:

```console
python mms_tts_adapter.py prepare --model-dir ../private/mms-che-local --items ../private/pairs.tsv --output ../private/new-mms-study --seed 123 --confirm-noncommercial-text-rights
python quickstart.py --dataset ../private/new-mms-study/manifest.json --ratings ../private/mms-ratings.jsonl --port 8780
```

All input paths are placeholders for your own permitted local files; the output directory must be fresh, with an existing parent outside the source and model folders. The adapter rejects pairs whose actual tokenizer IDs match instead of manufacturing an apparent spelling improvement or treating a comma as a verified pause. Both sides use the same per-pair seed and model revision. Private provenance accompanies the matched PCM WAVs. Compare the exact target in the browser; one correct choice is a hypothesis worth retesting, not an instruction to replace text everywhere.

To hear one short baseline without creating a pair, use a private UTF-8 text file rather than putting the text in shell history:

```console
python mms_tts_adapter.py speak --model-dir ../private/mms-che-local --text-file ../private/short-text.txt --out ../private/baseline.wav --seed 123 --confirm-noncommercial-text-rights
```

This creates a fresh WAV with a private provenance sidecar. Actual strict local CPU preparation and speech generation were mechanically smoke-tested with a compatible local environment; these tests establish valid audio and model loading, not native pronunciation accuracy or learned correction. See [release verification](RELEASE_CHECKS.md).

After a real matched A/B review, the optional [explicit exact-context synthesis preview](ORTHOGRAPHY_PRONUNCIATION.md#actually-listen-to-an-explicitly-approved-exact-preview) can render a separate private WAV with a deliberately selected rule bound to the actual model revision. It uses two explicit flags; ordinary Speak and baseline synthesis remain unchanged. The result is not a new improved model.

## Generate transcript suggestions (ASR)

This separate adapter is for a trusted, already materialized compatible Hugging Face MMS Wav2Vec2ForCTC safetensors model, processor/tokenizer/vocabulary and requested language adapter, with compatible torch, transformers, numpy and safetensors packages already available. It uses explicit CPU or CUDA, with no silent fallback. Custom remote code, pickle-only weights and escaping asset links are rejected. Language code `che` is an example, not a guarantee of your local model's coverage.

Create an authorized pre-segmented clip manifest in a private folder. Each clip must be 16 kHz, mono, PCM16 WAV, 250 ms-30 s long and match its declared source-relative interval. Assign stable source groups before evaluation. Use explicit permission declarations; these are not independently verified rights. Example dummy metadata (not bundled real data):

```json
{
  "schema_version": 1,
  "kind": "asr-adapter-input",
  "items": [
    {
      "id": "sample-01",
      "audio": "audio/sample-01.wav",
      "source_group": "source-01",
      "start_ms": 0,
      "end_ms": 1000,
      "domain": "book",
      "rights": {
        "private_review": true,
        "training_use": false,
        "redistribute_audio": false,
        "publish_derived_model": false
      }
    }
  ]
}
```

Choose domain book, conversation or unknown. The example assumes you have separately obtained private-review permission; it grants no other rights. Supply actual authorized WAVs and matching metadata.

```console
python mms_asr_adapter.py generate --input ../private/clips.json --model-dir ../private/mms-asr-local --model-id local-mms --revision pinned-local-revision --language che --device cpu --out ../private/suggestions.json
python asr_review.py prepare --dataset ../private/suggestions.json --out ../private/asr-review.json
```

The output must be a fresh JSON beside the input manifest. Raw suggestions retain model/revision fingerprint and have no inferred confidence or preferred ground truth. Open `web/asr_review.html` locally and listen/correct as described in the [transcript review guide](README.md#6-optional-local-transcript-review-adapter). ASR text is a suggestion, not a pronunciation score or approved training example. The adapter's unit tests use synthetic PCM and fake recognizers; actual model inference/platform compatibility has not been validated by those tests.

The [optional training curation](README.md#optional-future-training-curation-not-a-trainer) is separate. Neither adapter learns from feedback or automatically trains weights.
