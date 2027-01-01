"""Discover exact word-space discrepancies for human review, never automatic corrections."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
import re
import sys
import unicodedata

ROOT=Path(__file__).resolve().parent
MAX_BYTES=16*1024*1024
WORD=re.compile(r"\w+",re.UNICODE)
ID=re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,95}\Z")


def _normalize(s):
    return unicodedata.normalize("NFC",s).casefold()


def _word(s):
    # No numeric, Latin, mixed-script, hyphen or punctuation approximations.
    return bool(s) and all(ch.isalpha() and "CYRILLIC" in unicodedata.name(ch,"") for ch in s)


def _groups(text):
    words=list(WORD.finditer(text)); by_compact=defaultdict(list)
    for i in range(len(words)):
        for count in range(1,min(3,len(words)-i)+1):
            spans=words[i:i+count]; values=[_normalize(m.group()) for m in spans]
            # Refuse Unicode normalization which would alter length/offset mapping.
            if any(not _word(s) or len(s)!=len(m.group()) for s,m in zip(values,spans)):
                continue
            if any(not text[a.end():b.start()].isspace() for a,b in zip(spans,spans[1:])):
                continue
            letters="".join(values)
            if len(letters)<4 or len(letters)>80:
                continue
            boundaries=frozenset(sum(map(len,values[:k])) for k in range(1,len(values)))
            by_compact[letters].append((i,count,values,boundaries,spans))
    return words,by_compact


def _safe_text(s):
    return isinstance(s,str) and 1<=len(s)<=3000 and not any(unicodedata.category(c).startswith("C") and c not in "\r\n\t" for c in s)


def _safe_id(s):
    return isinstance(s,str) and ID.fullmatch(s) is not None


def validate(doc):
    if not isinstance(doc,dict) or doc.get("schema_version")!=1 or doc.get("kind")!="private-boundary-candidate-input" or not isinstance(doc.get("items"),list) or not 1<=len(doc["items"])<=10000:
        raise ValueError("Expected private-boundary-candidate-input schema v1 and 1–10000 items.")
    ids=set()
    for item in doc["items"]:
        if not isinstance(item,dict) or item.get("private_review") is not True or not _safe_id(item.get("id")) or not _safe_id(item.get("source_group")) or item["id"] in ids or not _safe_text(item.get("written_text")):
            raise ValueError("Every item requires unique id, source group, private review permission and written text.")
        ids.add(item["id"])
        variants=item.get("suggestions")
        if not isinstance(variants,list) or not 1<=len(variants)<=8:
            raise ValueError("Supply 1–8 precomputed ASR suggestions.")
        provenance=set()
        for v in variants:
            if not isinstance(v,dict) or not _safe_id(v.get("model_id")) or not _safe_id(v.get("revision")) or not _safe_text(v.get("text")):
                raise ValueError("Each suggestion requires explicit model/revision and text.")
            key=v["model_id"],v["revision"]
            if key in provenance:
                raise ValueError("Duplicate model/revision within item.")
            provenance.add(key)
    return doc["items"]


def _exact(left,right):
    return _word(left.group()) and _word(right.group()) and _normalize(left.group())==_normalize(right.group())


def _compare(written,suggestion):
    aw,aa=_groups(written);bw,bb=_groups(suggestion);stats=Counter();matches=[]
    for compact in sorted(aa.keys() & bb.keys()):
        for i,n,x,bx,asp in aa[compact]:
            for j,m,y,by,bsp in bb[compact]:
                # Shared internal boundary means a larger redundant group. Only the
                # minimal changed boundary is eligible here. No letter edits.
                if x==y or bx&by:
                    continue
                stats["raw_observations"]+=1
                if len(aa[compact])!=1 or len(bb[compact])!=1:
                    stats["ambiguous_observations"]+=1;continue
                left=i>0 and j>0 and _exact(aw[i-1],bw[j-1])
                right=i+n<len(aw) and j+m<len(bw) and _exact(aw[i+n],bw[j+m])
                full=i==j==0 and n==len(aw) and m==len(bw)
                if not(left or right or full):
                    stats["unanchored_observations"]+=1;continue
                start,end=asp[0].start(),asp[-1].end()
                display=written[start:end]
                letters="".join(a.group() for a in asp)
                cuts=[0]+sorted(by)+[len(letters)]
                acoustic=" ".join(letters[a:b] for a,b in zip(cuts,cuts[1:]))
                # The candidate is a spacing-only variation of the written text,
                # not an ASR replacement letter sequence; preserve original case.
                if "".join(display.split())!="".join(acoustic.split()):
                    raise RuntimeError("Lexical preservation assertion failed.")
                kind="join" if len(y)<len(x) else "split" if len(y)>len(x) else "boundary_shift"
                matches.append({"written_span":[start,end],"display_text":display,"acoustic_input_candidate":acoustic,
                                "asr_span":[bsp[0].start(),bsp[-1].end()],"kind":kind,
                                "anchors":{"left":left,"right":right,"whole_utterance":full},
                                "before_display_context":written[max(0,start-80):start],
                                "after_display_context":written[end:end+80]})
                stats["accepted_observations"]+=1
    return matches,stats


def discover(doc):
    items=validate(doc); records={};summary=Counter();by_kind=Counter();observations_by_model=Counter()
    for item in items:
        for v in item["suggestions"]:
            candidates,counts=_compare(item["written_text"],v["text"])
            summary.update(counts)
            observations_by_model[(v["model_id"],v["revision"])]+=len(candidates)
            for c in candidates:
                key=(item["id"],tuple(c["written_span"]),c["acoustic_input_candidate"])
                if key not in records:
                    basis={k:value for k,value in c.items() if k not in ("asr_span","anchors")}
                    records[key]={**basis,"id":item["id"],"source_group":item["source_group"],
                                  "written_text":item["written_text"],"observations":[],
                                  "status":"candidate_to_review_not_label","production_approved":False}
                records[key]["observations"].append({"model_id":v["model_id"],"revision":v["revision"],
                                                        "asr_span":c["asr_span"],"anchors":c["anchors"]})
    frequency=defaultdict(lambda:{"items":set(),"groups":set()})
    for r in records.values():
        key=(_normalize(" ".join(r["display_text"].split())),_normalize(r["acoustic_input_candidate"]))
        frequency[key]["items"].add(r["id"]);frequency[key]["groups"].add(r["source_group"])
    for r in records.values():
        key=(_normalize(" ".join(r["display_text"].split())),_normalize(r["acoustic_input_candidate"]))
        f=frequency[key];r["exact_variant_item_count"]=len(f["items"]);r["exact_variant_source_group_count"]=len(f["groups"])
        r["both_anchored_observation_count"]=sum(o["anchors"]["left"] and o["anchors"]["right"] for o in r["observations"])
        by_kind[r["kind"]]+=1
    ordered=sorted(records.values(),key=lambda r:(-r["exact_variant_source_group_count"],-r["exact_variant_item_count"],
        -r["both_anchored_observation_count"],-len(r["observations"]),r["source_group"],r["id"],r["written_span"],r["acoustic_input_candidate"]))
    return {"schema_version":1,"kind":"private-boundary-candidate-report","summary":{
              "items":len(items),"source_groups":len({x["source_group"] for x in items}),
              **{name:summary[name] for name in ("raw_observations","accepted_observations","ambiguous_observations","unanchored_observations")},
              "unique_item_span_variant":len(ordered),"kind_counts":dict(by_kind),
              "observations_by_model":[{"model_id":k[0],"revision":k[1],"observations":v} for k,v in sorted(observations_by_model.items())]},
            "candidates":ordered,"note":"Exact spacing discrepancies only. Printed text and ASR hypotheses may be wrong. Repeated model variants are not independent human votes. Preserve original display text. A/B and human verification are required; no production rules or model updates."}


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--input",type=Path,required=True);p.add_argument("--out",type=Path,required=True);args=p.parse_args(argv)
    try:
        if not args.input.is_file() or args.input.stat().st_size>MAX_BYTES:
            raise ValueError("Missing or oversized local input.")
        out=args.out.resolve()
        if out.is_relative_to(ROOT) or out.suffix.lower()!=".json":
            raise ValueError("Output must be a new private JSON outside the application repository.")
        result=discover(json.loads(args.input.read_text(encoding="utf-8-sig")))
        with out.open("x",encoding="utf-8",newline="\n") as f:
            json.dump(result,f,ensure_ascii=False,indent=2);f.write("\n")
        print(json.dumps(result["summary"],ensure_ascii=False));return 0
    except (OSError,ValueError,TypeError,KeyError,UnicodeError,RuntimeError) as e:
        print(f"Boundary discovery refused: {type(e).__name__}. Check private paths, permissions and schema.",file=sys.stderr);return 2


if __name__=="__main__":raise SystemExit(main())
