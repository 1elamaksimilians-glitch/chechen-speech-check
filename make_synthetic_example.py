#!/usr/bin/env python3
"""Create 3 tiny fabricated non-speech PCM pairs to test bridge mechanics only."""
from __future__ import annotations
import argparse
import csv
import json
from pathlib import Path
import struct
import wave
from paired_manifest_bridge import _ordinary, _new_output, existing_importer

def make(out):
    importer,_=existing_importer()
    out=_new_output(out,importer)
    out.mkdir(exist_ok=False)
    a=out/"engine_a";b=out/"engine_b";a.mkdir();b.mkdir()
    ar=[];br=[];targets=[]
    samples=[("🔬 Demo: Ӏа.","Ӏа"),("Fabricated a\u0301, example.","a\u0301"),("Synthetic fixture only","fixture")]
    def make_wav(path,seed):
        # Fabricated waveform, deliberately no human speech or model testing.
        values=[(i*seed%1000)-500 for i in range(4000)]
        with wave.open(str(path),"wb") as w:
            w.setparams((1,2,16000,0,"NONE","not compressed"))
            w.writeframes(struct.pack("<"+"h"*len(values),*values))
    for i,(text,target) in enumerate(samples,1):
        uid=f"demo-{i}";an=f"a-render-{i}.wav";bn=f"b-render-{i}.wav"
        make_wav(a/an,11+i)
        if i==3:
            with (b/bn).open("xb") as f:f.write((a/an).read_bytes())
        else:make_wav(b/bn,19+i)
        ar.append({"id":uid,"text":text,"audio_path":an})
        br.append({"id":uid,"text":text,"audio_path":bn})
        start=text.index(target);targets.append({"id":uid,"target_start":start,"target_end":start+len(target)})
    with (a/"a.jsonl").open("x",encoding="utf-8",newline="\n") as f:
        for row in ar:f.write(json.dumps(row,ensure_ascii=False)+"\n")
    with (b/"b.csv").open("x",encoding="utf-8",newline="") as f:
        w=csv.DictWriter(f,fieldnames=("id","text","audio_path"));w.writeheader();w.writerows(reversed(br))
    with (out/"targets.tsv").open("x",encoding="utf-8",newline="") as f:
        w=csv.DictWriter(f,fieldnames=("id","target_start","target_end"),delimiter="\t");w.writeheader();w.writerows(targets)
    with (out/"SYNTHETIC_MECHANICS_ONLY.txt").open("x",encoding="utf-8") as f:
        f.write("Fabricated non-speech PCM. Never use as pronunciation evidence or training data.\n")
    return out

class _SafeParser(argparse.ArgumentParser):
    def error(self, _):
        self.exit(2, "Refused: Invalid arguments. Use --help.\n")


if __name__=="__main__":
    p=_SafeParser(description=__doc__);p.add_argument("--out",required=True)
    args=p.parse_args()
    try:make(args.out)
    except (OSError,ValueError,RuntimeError):
        p.exit(2,"Refused: Could not create fresh synthetic fixture.\n")
    # Do not echo an absolute path, and do not fail following valid creation
    # merely because a legacy console cannot encode a Unicode directory name.
    print("Created synthetic mechanics-only fixtures; no speech or model evidence.")
