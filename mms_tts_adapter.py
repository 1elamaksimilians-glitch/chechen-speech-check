#!/usr/bin/env python3
"""Optional local MMS-TTS Chechen A/B generator (noncommercial research).

Requires an already available, official MMS-TTS Chechen safetensors directory
and optional torch/transformers/safetensors. No model download, training, voice
conversion, publication or implicit permission. The canonical display text
stays unchanged; input_b is a deliberately supplied experimental engine input.
"""
from __future__ import annotations

import argparse
from array import array
import csv
import hashlib
import io
import json
import math
import os
from pathlib import Path
import stat
import sys
import unicodedata
import wave

from prepare_dataset import (
    check_id, cleanup_created, new_destination, plain_stat, register_file,
    target_offsets, validate_wav,
)
from validation import MAX_MANIFEST
from pronunciation_overrides import (
    MAX_RULE_FILE, apply_overrides, load_rules, model_revision_digest,
)

SOURCE_FIELDS = ["id", "text", "target_start", "target_end", "input_b"]
REQUIRED_MODEL = (
    "config.json", "model.safetensors", "vocab.json",
    "tokenizer_config.json", "special_tokens_map.json",
)
# These can influence an explicit VitsModel/VitsTokenizer load when present.
OPTIONAL_MODEL = ("generation_config.json", "added_tokens.json", "tokenizer.json")
UNSUPPORTED_MODEL = (
    "pytorch_model.bin", "pytorch_model.bin.index.json", "model.safetensors.index.json",
    "adapter_config.json", "adapter_model.safetensors",
)
MAX_PAIRS = 64
MAX_CHARS = 500
MAX_TOKENS = 1024
MAX_SECONDS = 60
MAX_WEIGHT_BYTES = 2 * 1024 * 1024 * 1024
MAX_JSON_BYTES = 16 * 1024 * 1024

class AdapterError(ValueError):
    """Invalid or unsafe local input."""


def _unique_pairs(pairs):
    out = {}
    for key, value in pairs:
        if key in out:
            raise AdapterError("Duplicate JSON key.")
        out[key] = value
    return out


def _bad_constant(value):
    raise AdapterError("Invalid JSON numeric value.")


def _small_json(path):
    if path.stat().st_size > MAX_JSON_BYTES:
        raise AdapterError("A model JSON file exceeds the supported size.")
    data = json.loads(path.read_text(encoding="utf-8-sig"), object_pairs_hook=_unique_pairs,
                      parse_constant=_bad_constant)
    if not isinstance(data, dict):
        raise AdapterError("Expected a model JSON object.")
    return data


def _regular_hash(path, upper):
    """Hash a bounded regular file; disallow redirects and changed file identity."""
    path = Path(path)
    if path.is_symlink() or path.resolve(strict=True) != path:
        raise AdapterError("Inputs must be ordinary files within the selected directory.")
    h = hashlib.sha256()
    with path.open("rb") as f:
        first = os.fstat(f.fileno())
        if not stat.S_ISREG(first.st_mode) or not 1 <= first.st_size <= upper:
            raise AdapterError("Input file size/type is unsupported.")
        read = 0
        for block in iter(lambda: f.read(1024 * 1024), b""):
            read += len(block)
            if read > first.st_size:
                raise AdapterError("An input changed while reading.")
            h.update(block)
        if read != first.st_size or plain_stat(os.fstat(f.fileno())) != plain_stat(first):
            raise AdapterError("An input changed while reading.")
    if plain_stat(path.stat()) != plain_stat(first):
        raise AdapterError("An input was replaced while reading.")
    return {"size": read, "sha256": h.hexdigest()}


def model_snapshot(model_dir):
    """Pin explicit, local unsharded safetensors model/tokenizer input files.

    Fingerprinting proves a local revision, not authenticity or license provenance.
    The operator identifies and authorizes the upstream checkpoint.
    """
    raw = Path(model_dir).expanduser()
    if raw.is_symlink():
        raise AdapterError("Use an ordinary local model directory, not a symlink.")
    folder = raw.resolve(strict=True)
    if not folder.is_dir() or folder.is_relative_to(Path(__file__).resolve().parent):
        raise AdapterError("Model directory must be outside this source repository.")
    if any((folder / f).exists() or (folder / f).is_symlink() for f in UNSUPPORTED_MODEL):
        raise AdapterError("Use the plain official unsharded safetensors directory; no pickle/adapters/shards.")
    names = REQUIRED_MODEL + tuple(f for f in OPTIONAL_MODEL if (folder/f).exists() or (folder/f).is_symlink())
    files = {f: _regular_hash(folder/f, MAX_WEIGHT_BYTES if f == "model.safetensors" else MAX_JSON_BYTES)
             for f in names}
    config = _small_json(folder / "config.json")
    vocab = _small_json(folder / "vocab.json")
    # The stock official checkpoint uses a Cyrillic/palochka vocab and VITS.
    if config.get("model_type") != "vits" or config.get("sampling_rate") != 16000:
        raise AdapterError("Expected the local 16 kHz MMS VITS checkpoint.")
    if not all(c in vocab and type(vocab[c]) is int for c in ("\u0430", "\u043d", "\u0445", "\u04cf")):
        raise AdapterError("Expected the Chechen Cyrillic tokenizer vocabulary.")
    return folder, files


def _check_text(value):
    if (not isinstance(value, str) or not 1 <= len(value) <= MAX_CHARS or not value.strip() or
            any(unicodedata.category(c) in ("Cc", "Cs") for c in value)):
        raise AdapterError("Each engine/display input must contain 1..500 valid non-control Unicode characters.")
    try:
        value.encode("utf-8")
    except UnicodeError:
        raise AdapterError("Invalid Unicode text.") from None


def read_source(path):
    path = Path(path).expanduser().resolve(strict=True)
    snapshot = _regular_hash(path, MAX_MANIFEST)
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != snapshot["sha256"]:
        raise AdapterError("Source changed during reading.")
    reader = csv.reader(io.StringIO(data.decode("utf-8-sig"), newline=""), delimiter="\t", strict=True)
    if next(reader, None) != SOURCE_FIELDS:
        raise AdapterError("TSV header must be: " + "\\t".join(SOURCE_FIELDS))
    rows, seen = [], set()
    for row in reader:
        if len(row) != 5:
            raise AdapterError(f"TSV line {reader.line_num}: expected five columns.")
        uid, text, lo, hi, candidate = row
        try:
            check_id(uid)
            if uid.casefold() in seen:
                raise AdapterError("Duplicate portable ID.")
            _check_text(text)
            _check_text(candidate)
            lo, hi = target_offsets(text, lo, hi)
            if candidate == text:
                raise AdapterError("Candidate input is identical to canonical text.")
        except ValueError as exc:
            raise AdapterError(f"TSV line {reader.line_num}: {exc}") from None
        seen.add(uid.casefold())
        rows.append({"id":uid, "text":text, "target_start":lo, "target_end":hi, "input_b":candidate})
        if len(rows) > MAX_PAIRS:
            raise AdapterError("Maximum 64 pairs per run; split large studies.")
    if not rows:
        raise AdapterError("Supply at least one TSV item.")
    return path, snapshot, rows


def map_weight_norm_keys(state, expected_keys):
    """Match only exact keys or the known old/new PyTorch weight_norm names.

    Never initialize absent checkpoint tensors silently. A model/runtime pair
    with any other missing, extra or colliding key is refused.
    """
    expected = set(expected_keys)
    mapped = {}
    renamed = 0
    aliases = (
        (".weight_g", ".parametrizations.weight.original0"),
        (".weight_v", ".parametrizations.weight.original1"),
    )
    for key, value in state.items():
        dest = key
        if key not in expected:
            for old, new in aliases:
                if key.endswith(old) and key[:-len(old)] + new in expected:
                    dest = key[:-len(old)] + new
                    break
                if key.endswith(new) and key[:-len(new)] + old in expected:
                    dest = key[:-len(new)] + old
                    break
        if dest not in expected or dest in mapped:
            raise AdapterError("Checkpoint state keys incompatible or ambiguous; use a compatible official runtime.")
        mapped[dest] = value
        renamed += int(dest != key)
    if set(mapped) != expected:
        raise AdapterError("Checkpoint is missing model tensors; no random weight fallback.")
    return mapped, renamed


class LocalMMSEngine:
    """Optional dependencies are imported only for actual synthesis."""
    def __init__(self, folder):
        # Explicit offline class load, no URL or remote model identifier.
        os.environ["HF_HUB_OFFLINE"] = "1"
        os.environ["TRANSFORMERS_OFFLINE"] = "1"
        os.environ["HF_HUB_DISABLE_TELEMETRY"] = "1"
        os.environ["DO_NOT_TRACK"] = "1"
        try:
            import torch
            import transformers
            import safetensors
            from transformers import VitsConfig, VitsModel, VitsTokenizer
            from safetensors.torch import load_file
        except ImportError:
            raise AdapterError("Optional torch, transformers and safetensors are required for MMS inference; no automatic installation.") from None
        self.torch = torch
        self.tokenizer = VitsTokenizer.from_pretrained(str(folder), local_files_only=True)
        # Explicit safetensors + local config and strict state load. Some
        # Torch/Transformers combinations otherwise warn about old weight_norm
        # keys, randomly initialize missing tensors and still return audio.
        config = VitsConfig.from_dict(_small_json(folder / "config.json"))
        self.model = VitsModel(config).to("cpu")
        expected = self.model.state_dict()
        mapped, renamed = map_weight_norm_keys(load_file(str(folder/"model.safetensors"), device="cpu"), expected)
        for key, tensor in mapped.items():
            ref = expected[key]
            if tensor.shape != ref.shape or tensor.dtype != ref.dtype:
                raise AdapterError("Checkpoint tensor shape/dtype does not match the selected runtime.")
            if tensor.is_floating_point() and not torch.isfinite(tensor).all().item():
                raise AdapterError("Checkpoint contains nonfinite tensors.")
        result = self.model.load_state_dict(mapped, strict=True)
        if result.missing_keys or result.unexpected_keys:
            raise AdapterError("Checkpoint was not loaded strictly.")
        loaded = self.model.state_dict()
        if any(not torch.equal(loaded[key], tensor) for key,tensor in mapped.items()):
            raise AdapterError("Loaded state does not match checkpoint tensors.")
        tensor_count = len(mapped)
        del expected, mapped, loaded
        self.model.eval()
        self.sampling_rate = self.model.config.sampling_rate
        self.versions = {"torch":str(torch.__version__), "transformers":str(transformers.__version__),
                         "safetensors":str(safetensors.__version__), "device":"cpu",
                         "strict_state_load_verified":True, "state_tensors_loaded":tensor_count,
                         "weight_norm_key_mappings":renamed}

    def encode(self, text):
        result = self.tokenizer(text)["input_ids"]
        return list(result)

    def render(self, ids, seed):
        # Fix seed for each side independently. Reproducibility still depends on
        # exact runtime/hardware; the realized output is pinned by WAV hash.
        t = self.torch
        with t.random.fork_rng(devices=[]):
            t.manual_seed(seed)
            with t.inference_mode():
                out = self.model(input_ids=t.tensor([ids], dtype=t.long, device="cpu")).waveform
        if out.ndim != 2 or out.shape[0] != 1 or out.shape[1] > self.sampling_rate * MAX_SECONDS:
            raise AdapterError("Unsupported or oversized waveform.")
        return out[0].detach().to(device="cpu", dtype=t.float32).tolist()


def _token_ids(engine, text):
    ids = engine.encode(text)
    if (not isinstance(ids, list) or not 2 <= len(ids) <= MAX_TOKENS or
            any(type(n) is not int or n < 0 for n in ids) or not any(ids)):
        raise AdapterError("Input has no usable MMS tokens or exceeds the token cap.")
    return ids


def _private_dir(path, created):
    path.mkdir(mode=0o700, exist_ok=False)
    st = path.lstat()
    created.append((path, True, st.st_dev, st.st_ino))


def _private_file(dest, created):
    fd = os.open(dest, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    f = os.fdopen(fd, "wb")
    register_file(f, dest, created)
    return f


def _write_wave(samples, rate, dest, created):
    if type(rate) is not int or rate != 16000 or not 1 <= len(samples) <= rate * MAX_SECONDS:
        raise AdapterError("Expected nonempty, bounded 16 kHz mono samples.")
    pcm = array("h")
    clipped = 0
    peak = 0.0
    for sample in samples:
        v = float(sample)
        if not math.isfinite(v):
            raise AdapterError("MMS generated nonfinite samples.")
        peak = max(peak, abs(v))
        clipped += int(abs(v) > 1)
        pcm.append(round(max(-1.0, min(1.0, v)) * 32767))
    if not any(pcm):
        raise AdapterError("MMS generated empty/silent PCM.")
    if sys.byteorder != "little":
        pcm.byteswap()
    with _private_file(dest, created) as output:
        with wave.open(output, "wb") as w:
            w.setparams((1, 2, rate, 0, "NONE", "not compressed"))
            w.writeframes(pcm.tobytes())
    _, digest = validate_wav(dest)
    return dict(sha256=digest, samples=len(pcm), sample_rate=rate,
                clipped_samples=clipped, peak_before_pcm16=peak)


def _write_json(path, obj, created):
    raw = json.dumps(obj, ensure_ascii=False, indent=2, allow_nan=False).encode("utf-8") + b"\n"
    if len(raw) > MAX_MANIFEST:
        raise AdapterError("Output metadata exceeds the supported size.")
    with _private_file(path, created) as f:
        f.write(raw)


def prepare_mms_pairs(model_dir, items, output, seed=123, *, authorized=False, engine_factory=None):
    """Build fresh private paired study. Never mutate model/source files.

    authorized is an explicit operator declaration, not an independent rights
    check. The injectable engine_factory is used by dependency-free tests only.
    """
    if authorized is not True:
        raise AdapterError("Explicit noncommercial model-use and text-rights declaration required.")
    if type(seed) is not int or not 0 <= seed <= 2**32-1:
        raise AdapterError("Seed must be an unsigned 32-bit integer.")
    folder, model_files = model_snapshot(model_dir)
    source, source_hash, rows = read_source(items)
    dest = new_destination(output)
    if dest.is_relative_to(folder):
        raise AdapterError("Output must not be inside the model directory.")
    engine = (engine_factory or LocalMMSEngine)(folder)
    prepared = []
    # Preflight all token sequences before creating an output directory.
    for i, row in enumerate(rows, 1):
        a = _token_ids(engine, row["text"])
        b = _token_ids(engine, row["input_b"])
        if a == b:
            raise AdapterError(f"Item {i}: A/B map to identical MMS token IDs; case, accent or punctuation may have collapsed. Choose a real representable input intervention.")
        prepared.append((row, a, b))
    created = []
    try:
        _private_dir(dest, created)
        _private_dir(dest/"audio", created)
        for side in ("a", "b"):
            _private_dir(dest/"audio"/side, created)
        manifest_rows, provenance_rows = [], []
        for i, (row, a, b) in enumerate(prepared):
            pair_seed = (seed + i) % (2**32)
            item = {k:v for k,v in row.items() if k != "input_b"}
            p = {"id":row["id"], "input_b":row["input_b"], "seed":pair_seed, "sides":{}}
            for side, ids in (("a", a), ("b", b)):
                rel = "audio/" + side + "/" + row["id"] + ".wav"
                p["sides"][side] = _write_wave(engine.render(ids, pair_seed), engine.sampling_rate, dest/rel, created)
                p["sides"][side]["token_count"] = len(ids)
                p["sides"][side]["token_ids_sha256"] = hashlib.sha256(json.dumps(ids, separators=(",",":")).encode("ascii")).hexdigest()
                item["audio_" + side] = rel
            p["identical_pcm_wav"] = p["sides"]["a"]["sha256"] == p["sides"]["b"]["sha256"]
            manifest_rows.append(item)
            provenance_rows.append(p)
        if model_snapshot(folder)[1] != model_files or _regular_hash(source, MAX_MANIFEST) != source_hash:
            raise AdapterError("Model or source changed; output not accepted.")
        _write_json(dest/"provenance.private.json", {
            "schema_version":1, "private":True, "kind":"mms-tts-che-experimental-pairs",
            "model_claimed_by_operator":"facebook/mms-tts-che",
            "model_card":"https://huggingface.co/facebook/mms-tts-che",
            "model_license":"CC-BY-NC-4.0", "operator_noncommercial_and_text_rights_declared":True,
            "model_files":model_files, "source_tsv":source_hash, "runtime":engine.versions,
            "seed_start": seed, "display_text_unchanged":True,
            "intervention":"explicit experimental candidate text passed to same tokenizer/model; same seed per pair",
            "verified_pronunciation":False, "trained_weights":False, "items":provenance_rows,
        }, created)
        manifest = dest/"manifest.json"
        _write_json(manifest, {"schema_version":1, "items":manifest_rows}, created)
        # Shared server validation verifies the generated study's exact PCM and manifest.
        from server import compute_study_digest
        compute_study_digest(manifest)
        return manifest
    except BaseException:
        cleanup_created(dest, created)
        raise


def speak_baseline(model_dir, text, output, seed=123, *, authorized=False, engine_factory=None,
                   overrides=None, enable_approved_exact_preview=False):
    """Generate baseline (default), or an explicitly enabled exact-input preview.

    This is still the immutable local MMS model, not trained weights. Rules
    must be explicitly approved for local exact preview, match the literal
    scope and pin the actual model snapshot. No inferred approval, silent
    source rewrite, actor/timbre conversion or automatic publication.
    """
    if authorized is not True:
        raise AdapterError("Explicit noncommercial model-use and text-rights declaration required.")
    if type(seed) is not int or not 0 <= seed <= 2**32-1:
        raise AdapterError("Seed must be an unsigned 32-bit integer.")
    _check_text(text)
    if type(enable_approved_exact_preview) is not bool or bool(overrides is not None) != enable_approved_exact_preview:
        raise AdapterError("Use both a private override file and explicit exact-preview enable, or neither.")
    folder, model_files = model_snapshot(model_dir)
    model_revision = model_revision_digest(model_files)
    synthesis_text = text
    override_audit = None
    rules_path = rules_snapshot = None
    if enable_approved_exact_preview:
        raw_rules_path = Path(overrides).expanduser().absolute()
        rules_path = Path(os.path.abspath(os.fspath(raw_rules_path)))
        if raw_rules_path.resolve(strict=True) != rules_path:
            raise AdapterError("Use an ordinary private rule file, not a redirected path.")
        if rules_path.is_relative_to(Path(__file__).resolve().parent) or rules_path.is_relative_to(folder):
            raise AdapterError("Keep private override files outside the source and model directories.")
        rules_snapshot = _regular_hash(rules_path, MAX_RULE_FILE)
        preview = apply_overrides(text, load_rules(rules_path), model_revision=model_revision, enabled=True)
        if _regular_hash(rules_path, MAX_RULE_FILE) != rules_snapshot:
            raise AdapterError("Override file changed during reading.")
        synthesis_text = preview["synthesis_text"]
        override_audit = preview["audit"]
        _check_text(synthesis_text)
    raw = Path(output).expanduser()
    if raw.exists() or raw.is_symlink() or raw.suffix.lower() != ".wav":
        raise AdapterError("Choose a new private .wav filename; no overwrite.")
    check_id(raw.stem)
    parent = raw.parent.resolve(strict=True)
    if not parent.is_dir():
        raise AdapterError("Output parent must be an existing directory.")
    dest = parent / raw.name
    provenance = dest.with_name(dest.name + ".provenance.private.json")
    if (dest.is_relative_to(Path(__file__).resolve().parent) or dest.is_relative_to(folder) or
            dest.exists() or dest.is_symlink() or provenance.exists() or provenance.is_symlink()):
        raise AdapterError("Choose a fresh WAV and provenance destination outside model and source directories.")
    engine = (engine_factory or LocalMMSEngine)(folder)
    ids = _token_ids(engine, synthesis_text)
    applied = override_audit is not None and override_audit["status"] == "applied"
    if applied and ids == _token_ids(engine, text):
        raise AdapterError("Override maps to identical MMS token IDs; no acoustic intervention to preview.")
    created = []
    try:
        info = _write_wave(engine.render(ids, seed), engine.sampling_rate, dest, created)
        if model_snapshot(folder)[1] != model_files:
            raise AdapterError("Model changed; output not accepted.")
        if rules_path is not None and _regular_hash(rules_path, MAX_RULE_FILE) != rules_snapshot:
            raise AdapterError("Override file changed; output not accepted.")
        _write_json(provenance, {
            "schema_version":1,"private":True,"kind":"mms-tts-che-exact-preview-wave" if applied else "mms-tts-che-baseline-wave",
            "model_claimed_by_operator":"facebook/mms-tts-che",
            "model_card":"https://huggingface.co/facebook/mms-tts-che","model_license":"CC-BY-NC-4.0",
            "operator_noncommercial_and_text_rights_declared":True,
            "model_files":model_files,"model_revision":model_revision,"runtime":engine.versions,"seed":seed,
            "input_sha256":hashlib.sha256(synthesis_text.encode("utf-8")).hexdigest(),
            "input_codepoints":len(synthesis_text),"token_count":len(ids),"audio":info,
            "display_sha256":hashlib.sha256(text.encode("utf-8")).hexdigest(),
            "display_text_unchanged":True,
            "override_audit":override_audit,"override_file_snapshot":rules_snapshot,
            "verified_pronunciation":False,"trained_weights":False,
            "note":("Explicitly enabled exact-input preview only; not a new improved model."
                    if applied else "Original local baseline synthesis; not a new improved model."),
        }, created)
        return dest
    except BaseException:
        cleanup_created(parent, created)
        raise


def _text_from_file(path):
    path = Path(path).expanduser().resolve(strict=True)
    before = _regular_hash(path, 16 * 1024)
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != before["sha256"]:
        raise AdapterError("Text file changed while reading.")
    # Allow normal final file newline; internal controls/oversize still rejected.
    return raw.decode("utf-8-sig").rstrip("\r\n")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    prepare = sub.add_parser("prepare", help="Prepare matched A/B private study")
    speak = sub.add_parser("speak", help="Generate one short baseline WAV offline")
    for p in (prepare, speak):
        p.add_argument("--model-dir", required=True, help="Already downloaded local official MMS Chechen safetensors directory")
        p.add_argument("--seed", type=int, default=123)
        p.add_argument("--confirm-noncommercial-text-rights", action="store_true",
                       help="You authorize noncommercial use and have rights to all input text; not permission to publish outputs/models")
    prepare.add_argument("--items", required=True, help="Private UTF-8 TSV: " + ", ".join(SOURCE_FIELDS))
    prepare.add_argument("--output", required=True, help="Fresh private output folder outside source and model directories")
    txt = speak.add_mutually_exclusive_group(required=True)
    txt.add_argument("--text", help="Short text up to 500 characters; command history may retain it")
    txt.add_argument("--text-file", help="Private short UTF-8 text file (prefer for private text)")
    speak.add_argument("--out", required=True, help="Fresh private .wav outside source and model directories")
    speak.add_argument("--overrides", help="Private approved exact-preview rules JSON, outside source and model directories")
    speak.add_argument("--enable-approved-exact-preview", action="store_true",
                       help="Explicitly enable only approved literal-scope rules matching the actual model revision; requires --overrides")
    argv = list(sys.argv[1:] if argv is None else argv)
    # Accept earlier direct prepare flags too; no change to safety checks.
    if argv and argv[0].startswith("--") and argv[0] != "--help":
        argv.insert(0, "prepare")
    args = parser.parse_args(argv)
    try:
        if args.command == "speak":
            text = args.text if args.text is not None else _text_from_file(args.text_file)
            p = speak_baseline(args.model_dir, text, args.out, args.seed,
                               authorized=args.confirm_noncommercial_text_rights,
                               overrides=args.overrides,
                               enable_approved_exact_preview=args.enable_approved_exact_preview)
        else:
            p = prepare_mms_pairs(args.model_dir, args.items, args.output, args.seed,
                                  authorized=args.confirm_noncommercial_text_rights)
    except AdapterError as err:
        parser.exit(2, f"Local MMS operation refused: {err}\n")
    except (OSError, ValueError, UnicodeError, csv.Error, RuntimeError) as err:
        # Keep private input/model text and paths out of failure logs.
        parser.exit(2, f"Local MMS operation failed ({type(err).__name__}); check model, input, runtime and destination.\n")
    if args.command == "speak":
        if args.enable_approved_exact_preview:
            provenance = json.loads(p.with_name(p.name + ".provenance.private.json").read_bytes())
            status = provenance["override_audit"]["status"]
            if status == "applied":
                print(f"Prepared private exact-preview WAV: {p}\nExplicit approved local input override applied; model weights unchanged. Listen and verify; keep provenance private.")
            else:
                print(f"Prepared private baseline WAV: {p}\nNo eligible matching approved override; original input used. Keep provenance private.")
        else:
            print(f"Prepared private baseline WAV: {p}\nThis is the original local MMS model, not an approved pronunciation correction. Keep provenance private.")
    else:
        print(f"Prepared private A/B study: {p}\nNo pronunciation approval, weight update or publication. Keep the provenance file private.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

