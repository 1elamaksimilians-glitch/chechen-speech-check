#!/usr/bin/env python3
"""Private local quality gate for a frozen, explicitly assigned, paired human review.

Reuses the existing Speech Check analyzer and study digest. No training, network,
automatic pronunciation verdicts, public release, or raw-data logging.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import importlib
import json
import os
from pathlib import Path
import re
import stat
import sys
import tempfile
sys.dont_write_bytecode=True
import paired_manifest_bridge as bridge

VERSION=1
POLICY_KIND="private-speech-regression-policy"
PROVENANCE_KIND="private-paired-comparison-provenance"
EVIDENCE_KINDS={"sealed-human-adjudicated","synthetic-mechanics"}
POLICY_FIELDS={"schema_version","kind","expected_study_sha256","comparison_provenance_sha256",
               "predeclared_policy","assignment","protected_item_ids","thresholds"}
PROVENANCE_FIELDS={"schema_version","kind","study_sha256","evidence_kind","operator_attestation",
                   "versions","intended_change","source_scope","target_scope"}
THRESHOLD_FIELDS={"min_recorded_fraction_bps","min_evaluable_pairs","min_paired_coverage_bps",
                  "max_any_skip_fraction_bps","max_a_skip_fraction_bps","max_b_skip_fraction_bps",
                  "min_paired_net_delta_bps","max_regressed_pairs","max_regressed_fraction_bps",
                  "min_protected_controls","permitted_protected_regressions","protected_must_be_evaluable"}
RATING_REQUIRED={"reviewer","id","timestamp","study","revision","a","b"}
RATING_OPTIONAL={"note","note_a","note_b"}
LABELS={"correct","incorrect","skip"}
HEX=re.compile(r"[0-9a-f]{64}\Z")
REVIEWER=re.compile(r"[A-Za-z0-9_-]{1,96}\Z")
MAX_RATINGS=32*1024*1024
MAX_CONTROL_FILE=2*1024*1024
STATUS_EXIT={"PASS":0,"REGRESSION_FAIL":1,"INVALID_INPUT":2,"INSUFFICIENT":3}

class GateError(ValueError):
    def __init__(self,code):
        super().__init__(code);self.code=code

def _require(ok,code):
    if not ok:raise GateError(code)

def _sha(data):return hashlib.sha256(data).hexdigest()
def _hex(v):return type(v) is str and HEX.fullmatch(v) is not None
def _int(v,a,b):return type(v) is int and a<=v<=b
def _bounded_printable(v,maxlen):
    return type(v) is str and 0<len(v)<=maxlen and bool(v.strip()) and all(c.isprintable() for c in v)
def _exact(value,required,optional=frozenset()):
    return type(value) is dict and required<=set(value)<=required|optional

def _read(path,limit,code,*,allow_empty=False):
    """Snapshot explicitly supplied ordinary local input; no path echoed."""
    try:
        p=bridge._ordinary(path)
        with p.open("rb") as f:
            before=os.fstat(f.fileno())
            _require(stat.S_ISREG(before.st_mode) and not bridge._reparse(before) and
                     (0 if allow_empty else 1)<=before.st_size<=limit,code)
            raw=f.read(limit+1)
            _require(len(raw)==before.st_size and bridge._identity(os.fstat(f.fileno()))==bridge._identity(before),"INPUT_CHANGED")
        _require(bridge._identity(p.lstat())==bridge._identity(before),"INPUT_CHANGED")
        return p,raw,(bridge._identity(before),_sha(raw))
    except GateError:raise
    except Exception:raise GateError(code) from None

def _json(raw,code):
    try:
        if isinstance(raw,bytes):raw=raw.decode("utf-8-sig",errors="strict")
        return json.loads(raw,object_pairs_hook=bridge._strict_pairs,parse_constant=bridge._bad_constant)
    except Exception:raise GateError(code) from None

def _policy(raw,validation):
    p=_json(raw,"INVALID_POLICY");code="INVALID_POLICY"
    _require(_exact(p,POLICY_FIELDS) and p["schema_version"]==VERSION and type(p["schema_version"]) is int and
             p["kind"]==POLICY_KIND and p["predeclared_policy"] is True and _hex(p["expected_study_sha256"]) and
             _hex(p["comparison_provenance_sha256"]),code)
    a=p["assignment"];_require(_exact(a,{"reviewer","item_ids","sealed_canonical"}) and a["sealed_canonical"] is True and
                              isinstance(a["reviewer"],str) and REVIEWER.fullmatch(a["reviewer"]),code)
    ids=a["item_ids"];protected=p["protected_item_ids"];th=p["thresholds"]
    _require(type(ids) is list and 1<=len(ids)<=validation.MAX_ITEMS and type(protected) is list and len(protected)<=len(ids),code)
    try:
        for i in [*ids,*protected]:validation.validate_id(i)
    except Exception:raise GateError(code) from None
    K=len(ids)
    _require(len(set(ids))==K and len(set(protected))==len(protected) and set(protected)<=set(ids),code)
    _require(_exact(th,THRESHOLD_FIELDS,{"min_relative_error_reduction_bps"}),code)
    for k in ("min_recorded_fraction_bps","min_paired_coverage_bps","max_any_skip_fraction_bps","max_a_skip_fraction_bps",
              "max_b_skip_fraction_bps","max_regressed_fraction_bps"):
        _require(_int(th[k],0,10000),code)
    _require(_int(th["min_paired_net_delta_bps"],-10000,10000) and
             _int(th["min_evaluable_pairs"],1,K) and _int(th["max_regressed_pairs"],0,K) and
             _int(th["min_protected_controls"],0,len(protected)) and
             _int(th["permitted_protected_regressions"],0,0) and th["protected_must_be_evaluable"] is True,code)
    if "min_relative_error_reduction_bps" in th:_require(_int(th["min_relative_error_reduction_bps"],-10000,10000),code)
    return p

def _provenance(raw,expected_study,expected_sha):
    code="INVALID_PROVENANCE";v=_json(raw,code)
    _require(_sha(raw)==expected_sha,"PROVENANCE_BINDING_MISMATCH")
    _require(_exact(v,PROVENANCE_FIELDS,{"heldout_description"}) and type(v["schema_version"]) is int and
             v["schema_version"]==VERSION and v["kind"]==PROVENANCE_KIND and
             _hex(v["study_sha256"]) and type(v["evidence_kind"]) is str and v["evidence_kind"] in EVIDENCE_KINDS and
             v["operator_attestation"] is True,code)
    _require(v["study_sha256"]==expected_study,"PROVENANCE_BINDING_MISMATCH")
    for f in ("intended_change","source_scope","target_scope"):
        _require(_bounded_printable(v[f],1000),code)
    if "heldout_description" in v:_require(_bounded_printable(v["heldout_description"],1000),code)
    versions=v["versions"]
    _require(_exact(versions,{"a","b"}),code)
    for name,role in (("a","baseline"),("b","candidate")):
        x=versions[name]
        _require(_exact(x,{"role","model_revision","synthesis_config_sha256","seed_schedule_sha256"}) and x["role"]==role
                 and _bounded_printable(x["model_revision"],256) and _hex(x["synthesis_config_sha256"])
                 and _hex(x["seed_schedule_sha256"]),code)
    return v

def _ratings(raw,policy,actual_study):
    """Exactly one final canonical row per recorded predeclared assignment."""
    try:data=raw.decode("utf-8-sig",errors="strict")
    except UnicodeError:raise GateError("INVALID_RATINGS") from None
    if not data.strip():return []
    lines=data.split("\n")
    if lines[-1]=="":lines.pop()
    assigned=set(policy["assignment"]["item_ids"]);seen=set();rows=[]
    for line in lines:
        if line.endswith("\r"):line=line[:-1]
        _require(bool(line.strip()),"INVALID_RATINGS")
        r=_json(line,"INVALID_RATINGS")
        _require(_exact(r,RATING_REQUIRED,RATING_OPTIONAL),"INVALID_RATINGS")
        _require(_hex(r["study"]) and r["study"]==actual_study,"RATING_BINDING_MISMATCH")
        _require(type(r["reviewer"]) is str and type(r["id"]) is str and r["reviewer"]==policy["assignment"]["reviewer"]
                 and r["id"] in assigned,"UNEXPECTED_ASSIGNMENT")
        key=(r["reviewer"],r["id"])
        _require(key not in seen,"DUPLICATE_ASSIGNMENT");seen.add(key)
        _require(_int(r["revision"],1,2**53-1) and type(r["a"]) is str and type(r["b"]) is str and
                 r["a"] in LABELS and r["b"] in LABELS and _bounded_printable(r["timestamp"],128),"INVALID_RATINGS")
        try:
            stamp=dt.datetime.fromisoformat(r["timestamp"].replace("Z","+00:00"))
            _require(stamp.tzinfo is not None and stamp.utcoffset() is not None,"INVALID_RATINGS")
            for f in RATING_OPTIONAL:
                if f in r:
                    _require(type(r[f]) is str and len(r[f])<=1000,"INVALID_RATINGS");r[f].encode("utf-8")
        except GateError:raise
        except Exception:raise GateError("INVALID_RATINGS") from None
        rows.append(r);_require(len(rows)<=len(assigned),"UNEXPECTED_ASSIGNMENT")
    return rows

def _modules():
    importer,validation=bridge.existing_importer()
    core=Path(importer.__file__).resolve().parent
    modules=[]
    for name in ("analyze","server"):
        expected=bridge._ordinary(core/(name+".py"))
        m=importlib.import_module(name)
        _require(Path(m.__file__).resolve()==expected,"LOCAL_VALIDATION_ERROR");modules.append(m)
    return validation,modules[0],modules[1],core

def _output(path,core):
    if path is None:return None
    try:
        p=Path(path).expanduser().absolute();bridge._ordinary(p.parent,directory=True)
        _require(p.suffix.lower()==".json" and p.name.rstrip(" .")==p.name and
                 not bridge.DEVICE.fullmatch(p.name) and not any(ord(c)<32 or c in '<>:"|?*' for c in p.name) and
                 not p.is_relative_to(bridge.HERE) and not p.is_relative_to(core) and
                 not p.exists() and not p.is_symlink(),"OUTPUT_UNAVAILABLE")
        return p
    except GateError:raise
    except Exception:raise GateError("OUTPUT_UNAVAILABLE") from None

def _write_exclusive(output,raw):
    """Stage complete bytes, then atomically create the final name without overwrite."""
    temp=None;identity=None
    try:
        fd,name=tempfile.mkstemp(prefix=".csc-gate-",suffix=".tmp",dir=output.parent)
        temp=Path(name)
        with os.fdopen(fd,"wb") as f:
            before=os.fstat(f.fileno());identity=(before.st_dev,before.st_ino)
            f.write(raw);f.flush();os.fsync(f.fileno())
        checked=bridge._ordinary(temp);st=checked.lstat()
        _require((st.st_dev,st.st_ino)==identity and st.st_size==len(raw),"OUTPUT_UNAVAILABLE")
        # Same-directory hardlink creation is exclusive: an existing final
        # path fails, and only fully fsynced bytes acquire the final name.
        os.link(checked,output)
    except GateError:raise
    except Exception:raise GateError("OUTPUT_UNAVAILABLE") from None
    finally:
        if temp is not None and identity is not None:
            try:
                st=temp.lstat()
                if temp.is_relative_to(output.parent) and temp.resolve(strict=True)==temp and not bridge._reparse(st) and stat.S_ISREG(st.st_mode) and (st.st_dev,st.st_ino)==identity:temp.unlink()
            except (OSError,ValueError,RuntimeError):pass

def _fraction(n,d):return n/d if d else None

def _decision(policy,provenance,summary,rows):
    """Gate policy over the existing analyzer's matched-pair counts."""
    th=policy["thresholds"];K=len(policy["assignment"]["item_ids"])
    p=summary["paired"];models=summary["models"];L=summary["reviewed_pairs_including_skips"]
    E=p["evaluable"];G=p["b_improved"];R=p["b_regressed"];CC=p["both_correct"];II=p["both_incorrect"];S=p["excluded_with_skip"]
    a_skip=models["a"]["skip"];b_skip=models["b"]["skip"]
    _require(all(type(v) is int and v>=0 for v in (K,L,E,G,R,CC,II,S,a_skip,b_skip)) and 0<=L<=K and
             E==G+R+CC+II and E+S==L and a_skip+b_skip==p["a_only_skip"]+p["b_only_skip"]+2*p["both_skip"],
             "LOCAL_VALIDATION_ERROR")
    by_id={r["id"]:(r["a"],r["b"]) for r in rows}
    protected=policy["protected_item_ids"];pc=len(protected)
    pe=sum(i in by_id and by_id[i][0]=="correct" and by_id[i][1] in ("correct","incorrect") for i in protected)
    pr=sum(by_id.get(i)==("correct","incorrect") for i in protected)
    checks={
        "recorded_coverage":L*10000>=th["min_recorded_fraction_bps"]*K,
        "evaluable_pairs":E>=th["min_evaluable_pairs"],
        "paired_coverage":E*10000>=th["min_paired_coverage_bps"]*K,
        "any_skip_limit":S*10000<=th["max_any_skip_fraction_bps"]*K,
        "a_skip_limit":a_skip*10000<=th["max_a_skip_fraction_bps"]*K,
        "b_skip_limit":b_skip*10000<=th["max_b_skip_fraction_bps"]*K,
        "protected_evaluable":pe==pc,
        "protected_minimum":pe>=th["min_protected_controls"],
        "protected_regression_limit":pr<=th["permitted_protected_regressions"],
        "paired_net_delta":None,"regression_count":None,"regression_fraction":None,
        "relative_error_reduction":None
    }
    insuff_codes={
        "recorded_coverage":"INSUFFICIENT_RECORDED_COVERAGE","evaluable_pairs":"INSUFFICIENT_EVALUABLE_PAIRS",
        "paired_coverage":"INSUFFICIENT_PAIRED_COVERAGE","any_skip_limit":"ANY_SKIP_LIMIT_EXCEEDED",
        "a_skip_limit":"A_SKIP_LIMIT_EXCEEDED","b_skip_limit":"B_SKIP_LIMIT_EXCEEDED",
        "protected_evaluable":"PROTECTED_CONTROL_UNRESOLVED","protected_minimum":"PROTECTED_MINIMUM_NOT_MET"}
    inadequate=[code for name,code in insuff_codes.items() if not checks[name]]
    if E==0:inadequate.append("NO_EVALUABLE_PAIRS")
    if "min_relative_error_reduction_bps" in th and G+II==0:inadequate.append("RELATIVE_BASELINE_UNDEFINED")
    reasons=list(inadequate)
    hard=not checks["protected_regression_limit"]
    if hard:reasons.append("PROTECTED_REGRESSION_LIMIT_EXCEEDED")
    quality_fail=[]
    if not inadequate:
        checks["paired_net_delta"]=(G-R)*10000>=th["min_paired_net_delta_bps"]*E
        checks["regression_count"]=R<=th["max_regressed_pairs"]
        checks["regression_fraction"]=R*10000<=th["max_regressed_fraction_bps"]*E
        if "min_relative_error_reduction_bps" in th:
            checks["relative_error_reduction"]=(G-R)*10000>=th["min_relative_error_reduction_bps"]*(G+II)
        for k,code in (("paired_net_delta","NET_DELTA_BELOW_THRESHOLD"),("regression_count","REGRESSION_COUNT_EXCEEDED"),
                       ("regression_fraction","REGRESSION_FRACTION_EXCEEDED"),("relative_error_reduction","RELATIVE_REDUCTION_BELOW_THRESHOLD")):
            if checks[k] is False:quality_fail.append(code)
        reasons.extend(quality_fail)
    status="REGRESSION_FAIL" if hard or quality_fail else "INSUFFICIENT" if inadequate else "PASS"
    if status=="PASS":reasons.append("POLICY_SATISFIED")
    return {
        "schema_version":VERSION,"kind":"private-speech-regression-gate-result","status":status,
        "exit_code":STATUS_EXIT[status],"reason_codes":sorted(set(reasons)),
        "evidence":{"kind":provenance["evidence_kind"],"exact_study_binding_verified":True,
                    "operator_attested_provenance_not_independently_certified":True,
                    "all_language_quality_certified":False},
        "coverage":{"expected_pairs":K,"recorded_pairs":L,"missing_pairs":K-L,"evaluable_pairs":E,
                    "excluded_with_skip":S,"a_only_skip":p["a_only_skip"],"b_only_skip":p["b_only_skip"],
                    "both_skip":p["both_skip"],"a_skips":a_skip,"b_skips":b_skip,
                    "recorded_fraction":_fraction(L,K),"evaluable_fraction":_fraction(E,K),
                    "any_skip_fraction_of_expected":_fraction(S,K),"a_skip_fraction_of_expected":_fraction(a_skip,K),
                    "b_skip_fraction_of_expected":_fraction(b_skip,K)},
        "paired":{"b_improved":G,"b_regressed":R,"both_correct":CC,"both_incorrect":II,
                  "a_errors":G+II,"b_errors":R+II,
                  "a_error_fraction":_fraction(G+II,E),"b_error_fraction":_fraction(R+II,E),
                  "net_delta":_fraction(G-R,E),"relative_error_reduction":_fraction(G-R,G+II)},
        "protected":{"expected":pc,"evaluable_confirmed_baseline":pe,"unresolved":pc-pe,"regressions":pr},
        "threshold_checks":checks,
        "privacy":"PRIVATE AGGREGATE ONLY. No publication consent. Small-cohort counts may still be sensitive.",
        "interpretation":"Pass means the frozen, operator-assigned paired benchmark met its declared policy; no native, population, or production-release guarantee."
    }

def gate(dataset,ratings,policy_path,provenance_path,out=None):
    """Return sanitized aggregate; invalid input raises GateError, no output."""
    try:
        validation,analyzer,server,core=_modules()
        output=_output(out,core)
        mpath,mraw,mf=_read(dataset,validation.MAX_MANIFEST,"INVALID_MANIFEST")
        rpath,rraw,rf=_read(ratings,MAX_RATINGS,"INVALID_RATINGS",allow_empty=True)
        ppath,praw,pf=_read(policy_path,MAX_CONTROL_FILE,"INVALID_POLICY")
        vpath,vraw,vf=_read(provenance_path,MAX_CONTROL_FILE,"INVALID_PROVENANCE")
        _require(len({mpath,rpath,ppath,vpath})==4 and output not in {mpath,rpath,ppath,vpath},"INVALID_INPUT_FILES")
        policy=_policy(praw,validation)
        provenance=_provenance(vraw,policy["expected_study_sha256"],policy["comparison_provenance_sha256"])
        try:
            items=analyzer.load_manifest(mpath,mraw)
            actual=server.compute_study_digest(mpath)
        except Exception:raise GateError("INVALID_MANIFEST") from None
        _require(actual==policy["expected_study_sha256"],"STUDY_BINDING_MISMATCH")
        _require(set(items)==set(policy["assignment"]["item_ids"]),"ASSIGNMENT_MANIFEST_MISMATCH")
        rows=_ratings(rraw,policy,actual)
        # Reuse the exact analyzer parser and matched outcome summary. All
        # records were independently constrained to sealed unique assignments.
        try:
            latest,count,binding=analyzer._parse_rows((("sealed rating",r) for r in rows),items)
            _require(count==len(rows)==len(latest) and (binding==actual if rows else binding is None),"INVALID_RATINGS")
            summary=analyzer._summary([(reviewer,item,a,b) for (reviewer,item),(a,b) in sorted(latest.items())])
        except GateError:raise
        except Exception:raise GateError("INVALID_RATINGS") from None
        result=_decision(policy,provenance,summary,rows)
        # Recompute actual audio binding after the calculation, plus all
        # explicitly selected file snapshots. A changed input is invalid, not
        # a threshold failure or a partial pass.
        try:_require(server.compute_study_digest(mpath)==actual,"INPUT_CHANGED")
        except GateError:raise
        except Exception:raise GateError("INPUT_CHANGED") from None
        for path,fp,bound,code,empty in ((mpath,mf,validation.MAX_MANIFEST,"INVALID_MANIFEST",False),
                                        (rpath,rf,MAX_RATINGS,"INVALID_RATINGS",True),
                                        (ppath,pf,MAX_CONTROL_FILE,"INVALID_POLICY",False),
                                        (vpath,vf,MAX_CONTROL_FILE,"INVALID_PROVENANCE",False)):
            _,_,now=_read(path,bound,code,allow_empty=empty);_require(now==fp,"INPUT_CHANGED")
        if output is not None:
            _require(_output(output,core)==output,"OUTPUT_UNAVAILABLE")
            raw=json.dumps(result,ensure_ascii=True,allow_nan=False,indent=2).encode("utf-8")+b"\n"
            _write_exclusive(output,raw)
        return result
    except GateError:raise
    except Exception:raise GateError("LOCAL_VALIDATION_ERROR") from None

class _SafeParser(argparse.ArgumentParser):
    def error(self,_):raise GateError("INVALID_ARGUMENTS")

def main(argv=None):
    parser=_SafeParser(description=__doc__)
    parser.add_argument("--dataset",required=True)
    parser.add_argument("--ratings",required=True,help="Explicit sealed canonical bound JSONL, not append journal")
    parser.add_argument("--policy",required=True,help="Predeclared private gate policy JSON")
    parser.add_argument("--provenance",required=True,help="Exact operator-attested A/B comparison provenance JSON")
    parser.add_argument("--out",help="Optional fresh PRIVATE aggregate JSON (never stdout data)")
    parser.add_argument("--quiet",action="store_true",help="Default: emit only fixed status/reason codes; no sensitive counts")
    try:
        args=parser.parse_args(argv)
        result=gate(args.dataset,args.ratings,args.policy,args.provenance,args.out)
        status=result["status"];reasons=result["reason_codes"]
    except GateError as e:status="INVALID_INPUT";reasons=[e.code]
    except KeyboardInterrupt:status="INVALID_INPUT";reasons=["INTERRUPTED"]
    except Exception:status="INVALID_INPUT";reasons=["LOCAL_VALIDATION_ERROR"]
    # Fixed machine-readable lines only. No raw exception or path on stderr.
    print(json.dumps({"status":status,"reason_codes":reasons},ensure_ascii=True,separators=(",",":")))
    return STATUS_EXIT[status]

if __name__=="__main__":sys.exit(main())
