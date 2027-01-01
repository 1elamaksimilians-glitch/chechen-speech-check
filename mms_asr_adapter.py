#!/usr/bin/env python3
"""Optional LOCAL-only Hugging Face MMS-ASR adapter; outputs unreviewed suggestions.

The core listening tool remains dependency-free. This adapter does not download,
train, publish, or accept a recognizer's text as a human transcription.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import re
import wave

import asr_review as ar
from validation import validate_id


INPUT_KIND = "asr-adapter-input"
INPUT_FIELDS = ar.ITEM_FIELDS - {"preferred_model", "suggestions"}
LANGUAGE = re.compile(r"[a-z0-9][a-z0-9_-]{0,23}\Z")
SAFE_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,127}\Z")
MAX_CONFIG = 16 * 1024 * 1024
MAX_CLIP_BYTES = 2 * 1024 * 1024


def _identity(st):
    return st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns


def _required_file(root, name):
    if (not isinstance(name, str) or not SAFE_NAME.fullmatch(name) or name in (".", "..") or
            name.endswith((".", " "))):
        raise ValueError("Model asset name is not a portable filename")
    p = root / name
    # Deliberately require a materialized standalone folder rather than
    # escaping symlinks into global caches or loading unreviewed remote code.
    if p.is_symlink() or p.resolve(strict=True) != p or not p.is_file():
        raise ValueError("Model assets must be regular files directly inside the supplied local folder")
    return p


def _json_asset(path):
    if path.stat().st_size > MAX_CONFIG:
        raise ValueError("Oversized model JSON configuration")
    with path.open("rb") as f:
        raw = f.read(MAX_CONFIG + 1)
    if len(raw) > MAX_CONFIG:
        raise ValueError("Oversized model JSON configuration")
    return json.loads(raw.decode("utf-8-sig"), object_pairs_hook=ar._pairs, parse_constant=ar._bad_constant)


def _file_hash(path):
    with path.open("rb") as f:
        started = _identity(os.fstat(f.fileno()))
        sha = hashlib.sha256()
        for block in iter(lambda: f.read(1024 * 1024), b""):
            sha.update(block)
        digest = sha.hexdigest()
        if _identity(os.fstat(f.fileno())) != started:
            raise ValueError("Local model asset changed during fingerprinting")
    if _identity(path.stat()) != started:
        raise ValueError("Local model asset changed during fingerprinting")
    return digest, started


def inspect_local_model(model_dir, language):
    """Fingerprint a full local safe-serialization MMS-ASR snapshot before loading."""
    if not isinstance(language, str) or not LANGUAGE.fullmatch(language):
        raise ValueError("Language must be an explicit portable MMS adapter code")
    root = Path(model_dir).expanduser().resolve(strict=True)
    if not root.is_dir():
        raise ValueError("Provide a materialized local MMS-ASR folder, not a Hub ID")
    names = {"config.json", "preprocessor_config.json", "tokenizer_config.json", "vocab.json",
             "adapter." + language + ".safetensors"}
    paths = {name: _required_file(root, name) for name in names}
    cfg = _json_asset(paths["config.json"])
    processor_cfg = _json_asset(paths["preprocessor_config.json"])
    tokenizer_cfg = _json_asset(paths["tokenizer_config.json"])
    if (not isinstance(cfg, dict) or cfg.get("model_type") != "wav2vec2" or
            cfg.get("adapter_attn_dim") is None or
            not isinstance(cfg.get("architectures"), list) or "Wav2Vec2ForCTC" not in cfg["architectures"]):
        raise ValueError("Expected MMS-style Wav2Vec2 CTC checkpoint with language adapters")
    if (not isinstance(processor_cfg, dict) or processor_cfg.get("sampling_rate") != 16000
            or not isinstance(tokenizer_cfg, dict)):
        raise ValueError("Expected a 16 kHz Wav2Vec2 processor/tokenizer setup")
    if any("auto_map" in x for x in (cfg, processor_cfg, tokenizer_cfg)):
        raise ValueError("Custom remote-code mappings are not supported")
    vocab = _json_asset(paths["vocab.json"])
    if not isinstance(vocab, dict) or not isinstance(vocab.get(language), dict) or not vocab[language]:
        raise ValueError("Requested language vocabulary is not present locally")
    if not all(isinstance(k, str) and type(v) is int and v >= 0 for k, v in vocab[language].items()):
        raise ValueError("Invalid local language vocabulary")
    # Use the safe-serialization file or its shard index, never pickle.
    single = root / "model.safetensors"
    index = root / "model.safetensors.index.json"
    if single.exists() and index.exists():
        raise ValueError("Ambiguous checkpoint; supply either one safetensors file or its shard index")
    if single.exists():
        paths[single.name] = _required_file(root, single.name)
    elif index.exists():
        paths[index.name] = _required_file(root, index.name)
        d = _json_asset(paths[index.name])
        m = d.get("weight_map") if isinstance(d, dict) else None
        if not isinstance(m, dict) or not m or not all(isinstance(v, str) and v.endswith(".safetensors") for v in m.values()):
            raise ValueError("Invalid safetensors shard index")
        for name in set(m.values()):
            if name.startswith("adapter."):
                raise ValueError("A base-model shard must not reference the language adapter")
            paths[name] = _required_file(root, name)
    else:
        raise ValueError("Missing local model.safetensors or safetensors shard index; no download attempted")
    # Include known optional assets that can affect built-in HF processor behavior.
    for name in ("special_tokens_map.json", "added_tokens.json", "tokenizer.json",
                 "processor_config.json", "feature_extractor_config.json", "generation_config.json"):
        optional = root / name
        if optional.exists() or optional.is_symlink():
            paths[name] = _required_file(root, name)
            if name != "tokenizer.json":
                value = _json_asset(paths[name])
                if isinstance(value, dict) and "auto_map" in value:
                    raise ValueError("Custom remote-code mappings are not supported")
    fingerprints = {}
    snapshots = {}
    for name, p in sorted(paths.items()):
        digest, st = _file_hash(p)
        fingerprints[name] = digest
        snapshots[p] = st
    digest = hashlib.sha256(json.dumps(fingerprints, sort_keys=True, separators=(",", ":")).encode("ascii")).hexdigest()
    return root, digest, snapshots


def _check_snapshots(snapshots):
    for p, st in snapshots.items():
        if p.is_symlink() or p.resolve(strict=True) != p or _identity(p.stat()) != st:
            raise ValueError("Model snapshot changed; no suggestion output written")


def _pcm16_clip(root, relative, expected):
    from server import portable_file
    file = portable_file(root, relative, {".wav"})
    with file.open("rb") as f:
        blob = f.read(MAX_CLIP_BYTES + 1)
    if len(blob) > MAX_CLIP_BYTES or hashlib.sha256(blob).hexdigest() != expected:
        raise ValueError("Clip exceeds size limit or changed after preflight")
    with wave.open(io.BytesIO(blob), "rb") as w:
        if (w.getframerate(), w.getnchannels(), w.getsampwidth(), w.getcomptype()) != (16000, 1, 2, "NONE"):
            raise ValueError("Adapter requires local 16 kHz mono PCM16 WAV clips")
        frames = w.getnframes()
        data = w.readframes(frames)
        if len(data) != frames * 2 or not .25 <= frames / 16000 <= 30.1:
            raise ValueError("Clip does not contain a complete supported PCM segment")
    return data


class HFLocalMMSRecognizer:
    """Lazy, optional inference backend. CPU or CUDA is chosen explicitly."""

    def __init__(self, root, language, device):
        # Set before heavy imports. The explicit local_files_only and token=False
        # options additionally apply when the libraries were imported earlier.
        for key in ("HF_HUB_OFFLINE", "TRANSFORMERS_OFFLINE", "HF_DATASETS_OFFLINE",
                    "HF_HUB_DISABLE_TELEMETRY", "DISABLE_TELEMETRY"):
            os.environ[key] = "1"
        try:
            import numpy as np
            import torch
            from transformers import Wav2Vec2ForCTC, Wav2Vec2Processor
        except ImportError as exc:
            raise ValueError("Optional local MMS adapter requires compatible installed torch, transformers, numpy and safetensors") from exc
        if device == "cuda" and not torch.cuda.is_available():
            raise ValueError("CUDA explicitly requested but unavailable; no implicit CPU fallback")
        self.np, self.torch, self.device = np, torch, device
        self.processor = Wav2Vec2Processor.from_pretrained(
            str(root), target_lang=language, local_files_only=True, token=False)
        self.processor.tokenizer.set_target_lang(language)
        # Load the base only, then explicitly activate the local safe adapter.
        model, loading = Wav2Vec2ForCTC.from_pretrained(
            str(root), local_files_only=True, token=False, use_safetensors=True,
            ignore_mismatched_sizes=True, output_loading_info=True)
        if getattr(model.config, "adapter_attn_dim", None) is None:
            raise ValueError("Loaded checkpoint does not expose MMS language adapters")
        getter = getattr(model, "_get_adapters", None)
        if not callable(getter):
            raise ValueError("Installed Transformers adapter interface cannot be verified")
        adapter_keys = set(getter())
        missing = set(loading.get("missing_keys") or ())
        mismatch = {x[0] if isinstance(x, (tuple, list)) else x for x in loading.get("mismatched_keys") or ()}
        if (not adapter_keys or missing - adapter_keys or mismatch - adapter_keys or
                loading.get("unexpected_keys") or loading.get("error_msgs")):
            raise ValueError("Unexpected checkpoint loading discrepancy; refusing random non-adapter parameters")
        # In-memory setting ensures the adapter resolver cannot choose any other
        # config _name_or_path. Nothing is written back into the model directory.
        model.config._name_or_path = str(root)
        model.load_adapter(language, force_load=True, local_files_only=True,
                           token=False, use_safetensors=True)
        vocab = self.processor.tokenizer.get_vocab()
        if (not vocab or getattr(model, "target_lang", None) != language or
                getattr(self.processor.tokenizer, "target_lang", None) != language or
                max(vocab.values()) + 1 != model.lm_head.out_features):
            raise ValueError("Loaded language adapter/tokenizer output vocabulary did not match")
        self.model = model.eval().to(device)

    def transcribe(self, pcm):
        audio = self.np.frombuffer(pcm, dtype="<i2").astype(self.np.float32) / 32768.0
        inputs = self.processor(audio, sampling_rate=16000, return_tensors="pt")
        tensors = {"input_values": inputs["input_values"].to(self.device)}
        if "attention_mask" in inputs:
            tensors["attention_mask"] = inputs["attention_mask"].to(self.device)
        with self.torch.inference_mode():
            logits = self.model(**tensors).logits
            ids = logits.argmax(dim=-1).cpu()
        results = self.processor.batch_decode(ids)
        if len(results) != 1 or not isinstance(results[0], str):
            raise ValueError("Recognizer returned an invalid single-clip suggestion")
        return results[0]


def generate_suggestions(input_manifest, model_dir, model_id, revision, language, device,
                         recognizer_factory=HFLocalMMSRecognizer):
    """Generate an exact asr_review source manifest; no writing or gold labels.

    Optional dependency work is isolated in recognizer_factory, enabling tests
    with artificial PCM/recognizers and no real weight loading.
    """
    validate_id(model_id)
    validate_id(revision)
    if (not SAFE_NAME.fullmatch(model_id) or not SAFE_NAME.fullmatch(revision) or len(revision) > 48):
        raise ValueError("Model/revision labels must be portable ASCII identifiers, not local paths; revision at most 48 chars")
    if device not in ("cpu", "cuda"):
        raise ValueError("Explicit device must be cpu or cuda")
    src = Path(input_manifest).resolve(strict=True)
    data = ar._read(src)
    ar._root(data, INPUT_KIND)
    stubs = []
    for row in data["items"]:
        ar._exact(row, INPUT_FIELDS, "adapter input item")
        stubs.append({**row, "preferred_model": None,
                      "suggestions": [dict(model="preflight", revision="not-a-result", text="", confidence=None)]})
    # Validate all rights declarations, audio paths, duration and digests before
    # any inference. Do not mix existing human judgments into the adapter input.
    checked = ar._prepare_items(stubs, src.parent)
    for row in checked:
        _pcm16_clip(src.parent, row["audio"], row["audio_sha256"])
    folder, fingerprint, snapshots = inspect_local_model(model_dir, language)
    recognizer = recognizer_factory(folder, language, device)
    rendered = []
    for row in checked:
        pcm = _pcm16_clip(src.parent, row["audio"], row["audio_sha256"])
        candidate = ar._text(recognizer.transcribe(pcm), "unreviewed ASR suggestion", blank=True)
        original = {key: row[key] for key in INPUT_FIELDS}
        rendered.append({**original, "preferred_model": None,
                         "suggestions": [dict(model=model_id, revision=revision + "@sha256:" + fingerprint,
                                              text=candidate, confidence=None)]})
    _check_snapshots(snapshots)
    # Revalidate input audio at completion; no guessed response if a clip changed.
    final = ar._prepare_items(rendered, src.parent)
    if any(after["audio_sha256"] != before["audio_sha256"] for after, before in zip(final, checked)):
        raise ValueError("One of the clips changed during generation; no result")
    return dict(schema_version=1, kind=ar.SOURCE_KIND, items=rendered)


def main(argv=None):
    cli = argparse.ArgumentParser(description=__doc__)
    sub = cli.add_subparsers(dest="command", required=True)
    gen = sub.add_parser("generate", help="Run optional offline local MMS-ASR on authorized clips")
    gen.add_argument("--input", required=True, help="Local asr-adapter-input JSON with explicit rights and WAVs")
    gen.add_argument("--model-dir", required=True, help="Materialized trusted local HF MMS-ASR folder")
    gen.add_argument("--model-id", required=True, help="Public-safe label for this recognizer; no paths or secrets")
    gen.add_argument("--revision", required=True, help="Operator-specified pinned revision label, at most 48 chars")
    gen.add_argument("--language", required=True, help="Explicit local MMS language adapter code, e.g. che")
    gen.add_argument("--device", required=True, choices=["cpu", "cuda"], help="No automatic device fallback")
    gen.add_argument("--out", required=True, help="New suggestions.json beside input, outside source repository")
    args = cli.parse_args(argv)
    try:
        src, out = Path(args.input).resolve(strict=True), Path(args.out).expanduser().resolve()
        if src.parent != out.parent or out.is_relative_to(Path(__file__).resolve().parent):
            raise ValueError("Output must be beside the local input and outside this application repository")
        if out.exists() or out.suffix.lower() != ".json":
            raise ValueError("Choose a new .json suggestions output")
        value = generate_suggestions(src, args.model_dir, args.model_id, args.revision, args.language, args.device)
        ar._write_new(out, value)
        print(json.dumps({"items":len(value["items"]), "kind":ar.SOURCE_KIND,
                          "scope":"Unreviewed local ASR suggestions only; not human transcripts or training targets."}))
    except (OSError, ValueError, UnicodeError, RuntimeError, TypeError) as err:
        # Optional-model library exceptions may expose local settings/paths;
        # avoid logging them or transcript data from this entry point.
        cli.exit(2, f"speech-check local MMS ASR: {type(err).__name__}; check local model assets, compatible dependencies, rights and explicit device.\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
