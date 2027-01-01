#!/usr/bin/env python3
"""Build a minimal PRIVATE tester receipt from an explicitly selected bound study/export.

No publication, network, raw text, paths, identifiers, notes, audio, or study digest in the output.
"""
from __future__ import annotations
import argparse
import importlib
import json
import os
from pathlib import Path
import platform
import re
import sys
import paired_manifest_bridge as bridge

MAX_RATINGS=32*1024*1024
KINDS={"synthetic-mechanics","owner-authorized-speech"}
PAIR_FIELDS=("evaluable","b_improved","b_regressed","both_correct","both_incorrect","excluded_with_skip")
LABEL_FIELDS=("correct","incorrect","skip","evaluable")

class ReceiptError(ValueError):pass

def require(ok,message):
    if not ok:raise ReceiptError(message)

def _count(v):
    require(type(v) is int and v>=0,"Unexpected aggregate count from the local analyzer.")
    return v

def _selected(source,keys):return {key:_count(source[key]) for key in keys}

def _duration(v):
    if v is None:return None
    require(type(v) is int and 0<=v<=86400,"Reported timing must be whole seconds from 0 to 86400.")
    return v

def _module(name,directory):
    expected=bridge._ordinary(directory/(name+".py"))
    m=importlib.import_module(name)
    require(Path(m.__file__).resolve()==expected,"Cannot verify exact local analyzer/server version.")
    return m

def _new_output(path):
    p=Path(path).expanduser().absolute()
    bridge._ordinary(p.parent,directory=True)
    require(p.suffix.lower()==".json" and p.name.rstrip(" .")==p.name and
            not bridge.DEVICE.fullmatch(p.name) and not any(ord(c)<32 or c in '<>:"|?*' for c in p.name),
            "Use a fresh ordinary JSON output file.")
    require(not p.is_relative_to(bridge.HERE),"Choose a private output outside the application source directory.")
    require(not p.exists() and not p.is_symlink(),"Output already exists; choose a fresh name.")
    return p

def build_receipt(manifest,ratings,output,*,evidence_kind,acknowledge_private_output=False,
                  setup_seconds=None,review_seconds=None):
    # Explicit opt-in before opening any selected file. This is not consent to share.
    require(acknowledge_private_output is True,"Explicit acknowledgement of private aggregate output is required.")
    require(evidence_kind in KINDS,"Select synthetic-mechanics or owner-authorized-speech explicitly.")
    setup_seconds=_duration(setup_seconds);review_seconds=_duration(review_seconds)
    out=_new_output(output)
    importer,validation=bridge.existing_importer()
    core=Path(importer.__file__).resolve().parent
    analyzer=_module("analyze",core);server=_module("server",core)
    # Exact software version whose analyzer/server validates this receipt, not a
    # claim about the software that originally generated the user-supplied export.
    version=server.VERSION
    require(type(version) is str and re.fullmatch(r"[0-9A-Za-z.-]{1,48}",version) is not None,
            "Unexpected local software version.")
    try:
        mp,_,mf=bridge._bounded_read(manifest,validation.MAX_MANIFEST)
        rp,_,rf=bridge._bounded_read(ratings,MAX_RATINGS)
        require(mp!=rp and out not in (mp,rp),"Manifest, ratings and output must be separate local files.")
        report=analyzer.analyze_study(mp,rp)
        # Recheck exact selected inputs after the existing analyzer; never implicitly
        # read historic browser state or accept a mixed/unbound/stale export.
        _,_,mf2=bridge._bounded_read(mp,validation.MAX_MANIFEST)
        _,_,rf2=bridge._bounded_read(rp,MAX_RATINGS)
        require(mf==mf2 and rf==rf2,"Selected input files changed; retry with a stable export.")
        require(report["dataset_binding"]["status"]=="verified","Ratings must be bound to the exact selected study.")
        coverage=_selected(report["coverage"],("manifest_items","rated_items","reviewer_ids_with_records",
                           "latest_reviewer_item_rows","superseded_rows"))
        paired=_selected(report["overall"]["paired"],PAIR_FIELDS)
        models={side:_selected(report["overall"]["models"][side],LABEL_FIELDS) for side in ("a","b")}
        n=_count(report["overall"]["reviewed_pairs_including_skips"])
        require(n>0 and n==coverage["latest_reviewer_item_rows"],"No bound review rows are available.")
        require(paired["evaluable"]+paired["excluded_with_skip"]==n and
                sum(paired[k] for k in ("b_improved","b_regressed","both_correct","both_incorrect"))==paired["evaluable"],
                "Unexpected paired denominator.")
        require(all(m["correct"]+m["incorrect"]==m["evaluable"] and m["evaluable"]+m["skip"]==n
                    for m in models.values()),"Unexpected per-version denominator.")
    except ReceiptError:raise
    except (OSError,ValueError,TypeError,RuntimeError,KeyError,RecursionError) as err:
        # The original analyzer may include target words or file paths in its
        # diagnostics. This aggregate-only CLI deliberately does not echo them.
        raise ReceiptError("Could not verify the selected manifest and ratings export. They must be exact, bound, stable local files.") from None
    family={"Windows":"Windows","Linux":"Linux","Darwin":"macOS"}.get(platform.system(),"Other")
    # Positive field allowlist only; never include arbitrary analyzer fields.
    result={
       "schema_version":1,
       "kind":"private-tester-receipt",
       "sharing":"private_only_not_approved_for_publication",
       "software":{"verification_tool_version":version,"os_family":family},
       "evidence":{"kind":evidence_kind,"classification":"tester_selected_not_independently_certified",
                   "exact_study_binding_verified":True,"linguistic_improvement_certified":False},
       "timing":{"method":"tester_reported_seconds_not_automatically_measured",
                 "setup_seconds":setup_seconds,"review_seconds":review_seconds,
                 "setup_boundary":"prepared_inputs_available_to_first_playable_review_card",
                 "review_boundary":"first_review_card_available_to_final_saved_answer_including_listening",
                 "unreported_is_null":True},
       "coverage":coverage|{"reviewed_pairs_including_skips":n},
       "paired":paired,
       "versions":models,
       "interpretation":{
           "unit":"latest reviewer-identifier/item pair; a reviewer identifier is not proof of a unique human",
           "comparison":"A baseline, B candidate; any skip excludes a pair from paired evaluation",
           "source_binding":"verified matching study fingerprint; not proof of authentic human judgments",
           "privacy":"Aggregate counts may still be sensitive or identifiable for small studies; no automatic public release."
       }
    }
    # Revalidate fresh path immediately before exclusive create; no overwrite.
    require(_new_output(out)==out,"Output destination changed.")
    try:
        raw=json.dumps(result,ensure_ascii=True,allow_nan=False,indent=2).encode("utf-8")+b"\n"
        with out.open("xb") as f:f.write(raw);f.flush();os.fsync(f.fileno())
    except OSError:raise ReceiptError("Private aggregate receipt could not be saved; no existing file was replaced.") from None
    return result

class _SafeParser(argparse.ArgumentParser):
    def error(self, _):
        self.exit(2, "Receipt refused: Invalid arguments. Use --help.\n")


def main():
    p=_SafeParser(description=__doc__)
    p.add_argument("--manifest",required=True)
    p.add_argument("--ratings",required=True,help="Explicit stable exported JSONL with exact matching study binding")
    p.add_argument("--output",required=True,help="Fresh private JSON file")
    p.add_argument("--evidence-kind",required=True,choices=sorted(KINDS))
    p.add_argument("--setup-seconds",type=int)
    p.add_argument("--review-seconds",type=int)
    p.add_argument("--acknowledge-private-output",action="store_true",help="I choose to create this local aggregate receipt; not publication consent")
    a=p.parse_args()
    try:
        result=build_receipt(a.manifest,a.ratings,a.output,evidence_kind=a.evidence_kind,
              acknowledge_private_output=a.acknowledge_private_output,setup_seconds=a.setup_seconds,review_seconds=a.review_seconds)
    except (ReceiptError,bridge.BridgeError,OSError,ValueError,RuntimeError) as err:
        p.exit(2,"Receipt refused: "+(str(err) if isinstance(err,ReceiptError) else "Unsafe or unverifiable local inputs.")+"\n")
    # Do not echo paths or private content; output is explicitly chosen by the tester.
    print(json.dumps({"created":True,"paired_evaluable":result["paired"]["evaluable"],"private_only":True}))

if __name__=="__main__":main()
