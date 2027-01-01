#!/usr/bin/env python3
"""Bridge two literal TTS manifests and explicit codepoint targets to Speech Check's existing TSV importer.

Local files only. No synthesis, network, normalization, guessed spans, or overwrite.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import importlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import stat
import struct
import sys
import tempfile
import wave

HERE=Path(__file__).resolve().parent
ENGINE_FIELDS=("id","text","audio_path")
TARGET_FIELDS=("id","target_start","target_end")
DEVICE=re.compile(r"(?:CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9])(?:\..*)?\Z",re.I)
MAX_TOTAL_BYTES=4*1024**3

class BridgeError(ValueError):
    """Malformed inputs or unsafe preparation."""

def _require(ok,message):
    if not ok:raise BridgeError(message)

def existing_importer():
    """Import the existing, unmodified importer from this exact source directory."""
    sys.dont_write_bytecode=True
    directory=HERE
    try:
        paths={name:_ordinary(directory/(name+".py")) for name in ("prepare_dataset","validation")}
        if not sys.path or sys.path[0]!=str(directory):
            sys.path.insert(0,str(directory))
        module=importlib.import_module("prepare_dataset")
        validation=importlib.import_module("validation")
        _require(Path(module.__file__).resolve(strict=True)==paths["prepare_dataset"] and
                 Path(validation.__file__).resolve(strict=True)==paths["validation"],
                 "Existing importer module does not match this source directory.")
        return module,validation
    except (OSError,ValueError,TypeError,ImportError,AttributeError) as err:
        raise BridgeError("Exact adjacent prepare_dataset.py and validation.py are required; no sibling fallback.") from None


def _sha(data):return hashlib.sha256(data).hexdigest()

def _identity(st):return st.st_dev,st.st_ino,st.st_size,st.st_mtime_ns

def _reparse(st):
    return bool(getattr(st,"st_file_attributes",0)&getattr(stat,"FILE_ATTRIBUTE_REPARSE_POINT",0x400))

def _ordinary(path,*,directory=False):
    """Require exact ordinary local path with no link/junction in any component."""
    p=Path(path).expanduser().absolute()
    _require(not (p.drive.startswith("\\\\") or str(p).startswith("\\\\")),"Network paths are not accepted.")
    try:
        # Resolve all components and reject even an in-root redirect.
        _require(p.resolve(strict=True)==p,"Redirected/symbolic paths are not accepted.")
        for part in reversed((p,*p.parents)):
            st=part.lstat()
            _require(not part.is_symlink() and not _reparse(st),"Symbolic links and junctions are not accepted.")
        st=p.lstat()
        _require(stat.S_ISDIR(st.st_mode) if directory else stat.S_ISREG(st.st_mode),
                 "Expected an ordinary local directory." if directory else "Expected an ordinary local file.")
        return p
    except (OSError,RuntimeError) as err:
        raise BridgeError("Required ordinary local path is unavailable.") from None

def _bounded_read(path,max_bytes):
    p=_ordinary(path)
    try:
        with p.open("rb") as f:
            before=os.fstat(f.fileno())
            _require(stat.S_ISREG(before.st_mode) and not _reparse(before) and 0<before.st_size<=max_bytes,
                     "Input manifest is empty, oversized, or not regular.")
            raw=f.read(max_bytes+1)
            _require(len(raw)==before.st_size and _identity(os.fstat(f.fileno()))==_identity(before),
                     "Input manifest changed while reading; retry.")
        _require(_identity(p.lstat())==_identity(before),"Input manifest changed after reading; retry.")
        return p,raw,(_identity(before),_sha(raw))
    except OSError:
        raise BridgeError("Cannot read the input manifest.") from None

def _strict_pairs(pairs):
    result={}
    for k,v in pairs:
        if k in result:raise BridgeError("Duplicate JSON key.")
        result[k]=v
    return result

def _bad_constant(_):raise BridgeError("Nonfinite JSON is not accepted.")

def _text(raw):
    try:return raw.decode("utf-8-sig",errors="strict")
    except UnicodeError:raise BridgeError("Input must be strict UTF-8.") from None

def _rows(path,raw,fields,*,targets=False,max_items=10000):
    suffix=path.suffix.lower();data=_text(raw)
    if suffix==".jsonl":
        output=[]
        lines=data.split("\n")
        if lines and lines[-1]=="":lines.pop()
        for number,line in enumerate(lines,1):
            # CRLF is record framing, not normalization of JSON string values.
            if line.endswith("\r"):line=line[:-1]
            _require(bool(line.strip()),f"Blank JSONL record at line {number}.")
            try:row=json.loads(line,object_pairs_hook=_strict_pairs,parse_constant=_bad_constant)
            except (json.JSONDecodeError,RecursionError,ValueError) as exc:
                if isinstance(exc,BridgeError):raise BridgeError(f"Invalid JSONL line {number}: {exc}") from None
                raise BridgeError(f"Invalid JSONL line {number}.") from None
            _require(type(row) is dict and set(row)==set(fields),f"JSONL line {number} requires exact fields: {', '.join(fields)}.")
            output.append(row)
            _require(len(output)<=max_items,"Too many manifest rows.")
        _require(bool(output),"Manifest contains no rows.")
        return output
    _require(suffix in ((".csv",".tsv") if targets else (".csv",)),"Use JSONL or CSV for engine manifests; targets may also be TSV.")
    delimiter="\t" if suffix==".tsv" else ","
    try:
        reader=csv.reader(io.StringIO(data,newline=""),delimiter=delimiter,strict=True)
        _require(tuple(next(reader,()))==fields,"CSV/TSV header must be exactly: "+", ".join(fields)+".")
        output=[]
        for row in reader:
            _require(len(row)==len(fields),f"Invalid column count at line {reader.line_num}.")
            output.append(dict(zip(fields,row)))
            _require(len(output)<=max_items,"Too many manifest rows.")
    except csv.Error:
        raise BridgeError("Malformed quoted CSV/TSV.") from None
    _require(bool(output),"Manifest contains no rows.")
    return output

def _index(rows,importer,*,targets=False):
    ids=set();items={}
    for row in rows:
        try:importer.check_id(row["id"])
        except (ValueError,TypeError):raise BridgeError("Invalid portable ID (duplicate, device, or filename-unsafe).") from None
        uid=row["id"];folded=uid.casefold()
        _require(folded not in ids,"Duplicate ID (IDs are case-insensitive for portability).")
        ids.add(folded)
        if targets:
            for field in ("target_start","target_end"):
                value=row[field]
                if type(value) is str:
                    _require(re.fullmatch(r"[0-9]{1,5}",value) is not None,"Target offsets must be explicit non-negative integers.")
                    row[field]=int(value)
                else:_require(type(value) is int and 0<=value<=99999,"Target offsets must be explicit non-negative integers.")
        else:
            _require(type(row["text"]) is str and type(row["audio_path"]) is str,"Engine text and relative audio_path must be literal strings.")
            # Invalid surrogate strings may arise through JSON escapes.
            try:row["text"].encode("utf-8");row["audio_path"].encode("utf-8")
            except UnicodeEncodeError:raise BridgeError("Input contains an invalid Unicode surrogate.") from None
        items[uid]=row
    return items

def _audio_path(root,value):
    _require(type(value) is str and value and not any(ord(c)<32 or ord(c)==127 for c in value),"Audio path is invalid.")
    portable=value.replace("\\","/")
    # Relative only. No drive-relative paths, UNC, ADS, empty/dot components,
    # reserved device stems or Windows trailing-dot/space aliases.
    _require(not portable.startswith("/") and ":" not in portable,"Audio paths must be relative to the explicit audio root.")
    parts=portable.split("/")
    _require(all(part not in ("",".","..") and part.rstrip(" .")==part and not DEVICE.fullmatch(part)
                 and not any(c in '<>"|?*' for c in part) for part in parts),
             "Audio path has traversal, alias, or reserved component.")
    _require(PurePosixPath(portable).suffix.lower()==".wav","Only existing PCM WAV files are accepted.")
    candidate=root.joinpath(*parts)
    resolved=_ordinary(candidate)
    _require(resolved==candidate and resolved.is_relative_to(root),"Audio path escapes its declared root.")
    return resolved

def _pcm_fingerprint(path,importer):
    """Reuse exact existing WAV validator; additionally fingerprint decoded PCM."""
    try:identity,raw_sha=importer.validate_wav(path)
    except (OSError,ValueError,RuntimeError):raise BridgeError("Malformed, truncated, or unsupported PCM WAV.") from None
    try:
        _ordinary(path)
        with path.open("rb") as f:
            _require(_identity(os.fstat(f.fileno()))==identity,"Audio changed after PCM preflight.")
            sha=hashlib.sha256()
            with wave.open(f,"rb") as w:
                channels,width,rate,frames=w.getnchannels(),w.getsampwidth(),w.getframerate(),w.getnframes()
                sha.update(struct.pack(">QQQQ",channels,width,rate,frames))
                remaining=frames
                while remaining:
                    n=min(remaining,max(1,65536//(channels*width)))
                    chunk=w.readframes(n)
                    _require(len(chunk)==n*channels*width,"PCM changed or truncated during fingerprint.")
                    sha.update(chunk);remaining-=n
            f.seek(0)
            raw_check=hashlib.sha256()
            for block in iter(lambda:f.read(128*1024),b""):raw_check.update(block)
            _require(raw_check.hexdigest()==raw_sha and _identity(os.fstat(f.fileno()))==identity,"Audio changed during PCM fingerprint.")
        _require(_identity(path.lstat())==identity,"Audio changed after PCM fingerprint.")
        return {"source":path,"identity":identity,"sha256":raw_sha,"pcm_sha256":sha.hexdigest(),
                "bytes":identity[2],"channels":channels,"sample_width":width,"sample_rate":rate,"frames":frames}
    except (OSError,wave.Error,EOFError,OverflowError,struct.error):
        raise BridgeError("PCM cannot be fingerprinted.") from None

def _new_output(output,importer):
    p=Path(output).expanduser().absolute()
    _ordinary(p.parent,directory=True)
    _require(p.name not in ("",".","..") and p.name.rstrip(" .")==p.name and
             not DEVICE.fullmatch(p.name) and not any(ord(c)<32 or c in '<>:"|?*' for c in p.name),
             "Output directory name is not portable.")
    _require(not p.is_relative_to(HERE),"Output must be outside this prototype's source directory.")
    try:return importer.new_destination(p)
    except (OSError,ValueError,RuntimeError):raise BridgeError("Output must be a fresh directory outside the existing importer repository.") from None

def _planned(a_path,b_path,target_path,root_a,root_b,output):
    importer,validation=existing_importer();out=_new_output(output,importer)
    a_root=_ordinary(root_a,directory=True);b_root=_ordinary(root_b,directory=True)
    source_info=[]
    indices=[]
    for path,fields,targets in ((a_path,ENGINE_FIELDS,False),(b_path,ENGINE_FIELDS,False),(target_path,TARGET_FIELDS,True)):
        p,raw,fp=_bounded_read(path,validation.MAX_MANIFEST)
        source_info.append((p,fp))
        rows=_rows(p,raw,fields,targets=targets,max_items=validation.MAX_ITEMS)
        indices.append(_index(rows,importer,targets=targets))
    a,b,targets=indices
    _require(set(a)==set(b)==set(targets),"A, B and targets must have exactly the same literal ID set.")
    tasks=[];seen_paths={};seen_pcm={};seen_raw={};total=0;identical=0
    for uid,row_a in a.items():
        row_b=b[uid];target=targets[uid]
        _require(row_a["text"]==row_b["text"],"A/B literal texts differ. Do not normalize, trim or guess the intended text.")
        text=row_a["text"];lo,hi=target["target_start"],target["target_end"]
        try:validation.validate_span(text,lo,hi)
        except (ValueError,TypeError):raise BridgeError("Invalid explicit Unicode codepoint target span (end excluded).") from None
        item={"id":uid,"text":text,"target_start":lo,"target_end":hi}
        pair={}
        for side,root,row in (("a",a_root,row_a),("b",b_root,row_b)):
            path=_audio_path(root,row["audio_path"]);meta=_pcm_fingerprint(path,importer)
            total+=meta["bytes"];_require(total<=MAX_TOTAL_BYTES,"Total source WAV bytes exceed the 4 GiB bridge budget.")
            # Identical A/B for the same item is an explicit no-change control.
            # Reuse across distinct IDs (including header-only variation) is refused.
            for cache,key in ((seen_paths,meta["identity"][:2]),(seen_raw,meta["sha256"]),(seen_pcm,meta["pcm_sha256"])):
                prior=cache.get(key)
                _require(prior is None or prior==uid,"Duplicate WAV or decoded PCM reused across different IDs.")
                cache[key]=uid
            pair[side]=meta
        if pair["a"]["pcm_sha256"]==pair["b"]["pcm_sha256"]:identical+=1
        tasks.append((item,pair))
    # Match the existing importer manifest serialization and size constraints for dry-run.
    expected={"schema_version":1,"items":[row|{"audio_a":"audio/a/"+row["id"]+".wav","audio_b":"audio/b/"+row["id"]+".wav"} for row,_ in tasks]}
    expected_bytes=json.dumps(expected,ensure_ascii=False,indent=2,allow_nan=False).encode("utf-8")+b"\n"
    _require(len(expected_bytes)<=validation.MAX_MANIFEST,"Prepared manifest would exceed the 8 MiB server limit.")
    return importer,validation,out,tasks,source_info,total,identical,expected,expected_bytes

def _recheck_manifests(source_info,max_bytes):
    for path,expected in source_info:
        _,_,actual=_bounded_read(path,max_bytes)
        _require(actual==expected,"A source manifest changed after preflight; retry preparation.")

def _disk_check(out,total):
    # Staging and existing importer output each require the source byte budget.
    temp=Path(tempfile.gettempdir()).resolve(strict=True)
    margin=16*1024**2
    try:
        if temp.stat().st_dev==out.parent.stat().st_dev:
            _require(shutil.disk_usage(temp).free>=2*total+margin,"Not enough free space for staging plus output.")
        else:
            _require(shutil.disk_usage(temp).free>=total+margin and shutil.disk_usage(out.parent).free>=total+margin,
                     "Not enough free space for temporary staging or output.")
    except OSError:raise BridgeError("Cannot verify destination free space.") from None

def bridge(a_path,b_path,targets_path,audio_root_a,audio_root_b,output,*,dry_run=False):
    importer,validation,out,tasks,sources,total,identical,expected,expected_bytes=_planned(a_path,b_path,targets_path,audio_root_a,audio_root_b,output)
    summary={"schema_version":1,"kind":"private-paired-manifest-bridge","dry_run":bool(dry_run),"items":len(tasks),
             "source_wav_bytes":total,"estimated_temporary_plus_output_wav_bytes":2*total,
             "identical_pcm_control_pairs":identical,"different_pcm_pairs":len(tasks)-identical,
             "source_manifest_sha256":{"a":sources[0][1][1],"b":sources[1][1][1],"targets":sources[2][1][1]},
             "planned_manifest_sha256":_sha(expected_bytes),"input_text_normalized":False,"audio_transcoded":False,
             "external_requests":0}
    _recheck_manifests(sources,validation.MAX_MANIFEST)
    if dry_run:return summary
    _disk_check(out,total)
    with tempfile.TemporaryDirectory(prefix="csc-paired-manifest-bridge-") as temp:
        stage=Path(temp).resolve(strict=True);a=stage/"a";b=stage/"b";a.mkdir();b.mkdir();tsv=stage/"items.tsv"
        with tsv.open("x",encoding="utf-8",newline="") as f:
            writer=csv.writer(f,delimiter="\t",lineterminator="\n")
            writer.writerow(importer.FIELDS)
            for row,_ in tasks:writer.writerow([row[k] for k in importer.FIELDS])
        created=[]
        try:
            for row,pair in tasks:
                for side,dest in (("a",a),("b",b)):
                    meta=pair[side]
                    _ordinary(meta["source"])
                    importer.copy_wav(meta["source"],(meta["identity"],meta["sha256"]),dest/(row["id"]+".wav"),created)
            _recheck_manifests(sources,validation.MAX_MANIFEST)
            _require(_new_output(out,importer)==out,"Output destination changed after preflight.")
            # Original importer owns actual manifest/output creation and scoped cleanup.
            manifest=importer.prepare_dataset(tsv,a,b,out)
        except (OSError,ValueError,RuntimeError) as exc:
            if isinstance(exc,BridgeError):raise
            raise BridgeError("Existing TSV importer refused preparation; no existing output was overwritten.") from None
    _require(manifest==out/"manifest.json" and manifest.read_bytes()==expected_bytes,"Output manifest verification failed; keep the fresh output for inspection.")
    # Verify exact copied WAVs again, then create a private evidence receipt.
    receipt_items=[]
    for row,pair in tasks:
        entry={"id":row["id"],"text_sha256":_sha(row["text"].encode("utf-8")),"target_start":row["target_start"],"target_end":row["target_end"]}
        for side in ("a","b"):
            path=out/"audio"/side/(row["id"]+".wav");outmeta=_pcm_fingerprint(path,importer)
            old=pair[side];_require(outmeta["sha256"]==old["sha256"] and outmeta["pcm_sha256"]==old["pcm_sha256"],
                                    "Output WAV verification failed; keep the fresh output for inspection.")
            entry[side]={k:old[k] for k in ("sha256","pcm_sha256","bytes","channels","sample_width","sample_rate","frames")}
        receipt_items.append(entry)
    receipt=summary|{"manifest_sha256":_sha(manifest.read_bytes()),"verified_items":len(tasks),"bindings":receipt_items}
    try:
        with (out/"bridge_receipt.json").open("xb") as f:
            f.write(json.dumps(receipt,ensure_ascii=True,indent=2,allow_nan=False).encode("utf-8")+b"\n")
    except OSError:raise BridgeError("Dataset prepared but private evidence receipt could not be saved; inspect the new output.") from None
    return summary|{"verified_items":len(tasks),"manifest_sha256":receipt["manifest_sha256"],"manifest":str(manifest)}

class _SafeParser(argparse.ArgumentParser):
    def error(self, _):
        self.exit(2, "Bridge refused: Invalid arguments. Use --help.\n")


def main():
    parser=_SafeParser(description=__doc__)
    parser.add_argument("--a",required=True,help="A JSONL or CSV with id,text,audio_path")
    parser.add_argument("--b",required=True,help="B JSONL or CSV with id,text,audio_path")
    parser.add_argument("--targets",required=True,help="TSV, CSV or JSONL with id,target_start,target_end")
    parser.add_argument("--audio-root-a",required=True,help="Explicit local root for A relative WAVs")
    parser.add_argument("--audio-root-b",required=True,help="Explicit local root for B relative WAVs")
    parser.add_argument("--output",required=True,help="Fresh private dataset directory")
    parser.add_argument("--dry-run",action="store_true",help="Validate and fingerprint all sources without writing any output")
    parser.add_argument("--private-details",action="store_true",help="Also print private path/hash bindings; never send that output to shared logs.")
    args=parser.parse_args()
    try:result=bridge(args.a,args.b,args.targets,args.audio_root_a,args.audio_root_b,args.output,dry_run=args.dry_run)
    except BridgeError as exc:
        # BridgeError strings are deliberate fixed diagnostics (may contain only
        # record numbers/expected field names), never original row data.
        parser.exit(2,"Bridge refused: "+str(exc)+"\n")
    except (OSError,ValueError,RuntimeError,RecursionError):
        parser.exit(2,"Bridge refused: Unsafe or unverifiable local inputs.\n")
    # Positive field allowlist: most invocations and CI logs do not need the
    # absolute private destination path or the source/study digest bindings.
    # ASCII JSON always survives legacy Windows console/piped encodings.
    if args.private_details:
        output=dict(result)
    else:
        keys=("schema_version","kind","dry_run","items","source_wav_bytes",
              "estimated_temporary_plus_output_wav_bytes","identical_pcm_control_pairs",
              "different_pcm_pairs","input_text_normalized","audio_transcoded",
              "external_requests","verified_items")
        output={k:result[k] for k in keys if k in result}
    output["status"]="VALIDATED" if args.dry_run else "PREPARED"
    output["private_details_included"]=bool(args.private_details)
    print(json.dumps(output,ensure_ascii=True,allow_nan=False,indent=2))


if __name__=="__main__":main()
