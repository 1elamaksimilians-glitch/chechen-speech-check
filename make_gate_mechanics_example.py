#!/usr/bin/env python3
"""Create fabricated mechanics-only gate inputs. No speech or human judgments."""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path
import sys
import paired_manifest_bridge as bridge
import make_synthetic_example as example
import speech_gate as gate

def put(p,value):
    raw=json.dumps(value,ensure_ascii=True,indent=2).encode("utf-8")+b"\n"
    with p.open("xb") as f:f.write(raw)
    return hashlib.sha256(raw).hexdigest()

def make(out,case="pass"):
    importer,_=bridge.existing_importer()
    out=bridge._new_output(out,importer);out.mkdir(exist_ok=False)
    src=example.make(out/"inputs");dataset=out/"study"
    bridge.bridge(src/"engine_a/a.jsonl",src/"engine_b/b.csv",src/"targets.tsv",src/"engine_a",src/"engine_b",dataset)
    _,_,server,_=gate._modules()
    identity=server.compute_study_digest(dataset/"manifest.json")
    ids=["demo-1","demo-2","demo-3"];reviewer="fabricated-mechanics"
    sha=lambda s:hashlib.sha256(s.encode()).hexdigest()
    provenance={"schema_version":1,"kind":gate.PROVENANCE_KIND,"study_sha256":identity,
       "evidence_kind":"synthetic-mechanics","operator_attestation":True,
       "versions":{"a":{"role":"baseline","model_revision":"fabricated-baseline-not-a-model",
       "synthesis_config_sha256":sha("fabricated a"),"seed_schedule_sha256":sha("fabricated seed a")},
       "b":{"role":"candidate","model_revision":"fabricated-candidate-not-a-model",
       "synthesis_config_sha256":sha("fabricated b"),"seed_schedule_sha256":sha("fabricated seed b")}},
       "intended_change":"Fabricated non-speech waveform mechanics only",
       "source_scope":"Synthetic fixture; no speech or real source recordings",
       "target_scope":"Fabricated literal spans; no human judgments"}
    prov_sha=put(out/"comparison-provenance.json",provenance)
    policy={"schema_version":1,"kind":gate.POLICY_KIND,"expected_study_sha256":identity,
       "comparison_provenance_sha256":prov_sha,"predeclared_policy":True,
       "assignment":{"reviewer":reviewer,"item_ids":ids,"sealed_canonical":True},
       "protected_item_ids":[ids[0],ids[2]],"thresholds":{
          "min_recorded_fraction_bps":10000,"min_evaluable_pairs":3,"min_paired_coverage_bps":10000,
          "max_any_skip_fraction_bps":0,"max_a_skip_fraction_bps":0,"max_b_skip_fraction_bps":0,
          "min_paired_net_delta_bps":0,"max_regressed_pairs":1,"max_regressed_fraction_bps":3334,
          "min_protected_controls":2,"permitted_protected_regressions":0,"protected_must_be_evaluable":True}}
    put(out/"gate-policy.json",policy)
    pairs=[("correct","correct"),("incorrect","correct"),("correct","correct")]
    if case=="protected-regression":pairs[0]=("correct","incorrect")
    if case=="all-skip":pairs=[("skip","skip")]*3
    with (out/"fabricated-ratings.jsonl").open("x",encoding="utf-8",newline="\n") as f:
        for uid,(a,b) in zip(ids,pairs):
            row=dict(reviewer=reviewer,id=uid,timestamp="2027-01-01T00:00:00+00:00",study=identity,revision=1,a=a,b=b)
            f.write(json.dumps(row,separators=(",",":"))+"\n")
    with (out/"FABRICATED_NOT_HUMAN_EVIDENCE.txt").open("x",encoding="utf-8") as f:
        f.write("Fabricated non-speech waveforms and mechanically assigned labels. Never treat as language evaluation or training data.\n")
    return out

class _SafeParser(argparse.ArgumentParser):
    def error(self, _):
        self.exit(2, "Refused: Invalid arguments. Use --help.\n")


if __name__=="__main__":
    p=_SafeParser(description=__doc__);p.add_argument("--out",required=True)
    p.add_argument("--case",choices=("pass","protected-regression","all-skip"),default="pass")
    a=p.parse_args()
    try:make(a.out,a.case)
    except Exception:p.exit(2,"Could not create fresh synthetic fixture.\n")
    print("Created fabricated gate mechanics-only fixture; no human or model evidence.")
