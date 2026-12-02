"""Preserve completed cells and resume a stage after its host session is interrupted."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import shutil
import subprocess
import sys
from time import time

from harness import HERE, csv_file, digest, environment, launch, measure, output, read
from pipeline import verify


def completed(source,spec,allow_censored=False):
    result=source/spec["id"]/"result.json"
    if not result.is_file():
        return None
    record=read(result)
    assert all(record[k]==v for k,v in spec.items()),spec["id"]
    complete=record["status"]=="ALL_COMPLETE"
    if not complete and not (allow_censored and record["status"] in ("WALL_LIMIT","ROUND_LIMIT")):
        return None
    assert (record["completed"]==80) if complete else (record["completed"]<80)
    raw=result.parent/"raw"
    repeat=measure(raw,spec)
    assert all(repeat[k]==record[k] for k in repeat),(spec["id"],"measurement order")
    return record


def repair_rho_audit(runtime,original,target,spec):
    raw=original/"raw"
    term=raw/"termination.json"
    log=original/"simulation.log"
    if not (term.is_file() and log.is_file()):
        return None
    t=read(term)
    if t["status"]!="ALL_COMPLETE" or t["completed"]!=80:
        return None
    if "assert abs(seg['rho']-expected_rho)<1e-9" not in log.read_text(encoding="utf8",errors="replace"):
        return None
    target.mkdir()
    output(target/"spec.json",spec)
    corrected=target/"raw"
    shutil.copytree(raw,corrected)
    sealed=read(raw/"output_hashes.json")
    assert {"start.json","events.jsonl.gz","termination.json"} <= sealed.keys()
    for name,h in sealed.items():
        assert digest(raw/name)==digest(corrected/name)==h
    entry="import sys; from capra.audit_v2 import audit; audit(sys.argv[1])"
    with (target/"audit_only.log").open("xb") as f:
        subprocess.run([sys.executable,"-X","utf8","-B","-c",entry,str(corrected)],
                       cwd=runtime,env=environment(runtime),stdout=f,stderr=subprocess.STDOUT,check=True)
    assert all(digest(corrected/name)==h for name,h in sealed.items())
    record=dict(spec,**measure(corrected,spec),source="rho_audit_only")
    output(target/"result.json",record)
    output(target/"audit_repair.json",dict(previous_relative_path=original.relative_to(HERE).as_posix(),
                                           protected=sealed))
    return record


def combine(target,records):
    output(target/"summary.json",records)
    flat=[{k:v for k,v in r.items() if not isinstance(v,dict)} for r in records]
    keys=list(dict.fromkeys(k for r in flat for k in r))
    csv_file(target/"summary.csv",[{k:r.get(k) for k in keys} for r in flat])
    failed=[r["id"] for r in records if r["status"]!="ALL_COMPLETE" or r.get("completed")!=80]
    output(target/"audit.json",dict(expected=len(records),complete=len(records)-len(failed),failed=failed))
    assert not failed,failed


def run(runtime, manifest, first, later, workers):
    from summarize import pressure, generalization
    frozen=read(manifest)
    verify(runtime,frozen)
    for stage,count in (("E1",36),("E2",72)):
        phase=read(first/stage/"audit.json")
        assert phase["expected"]==phase["complete"]==count and not phase["failed"]
    later.mkdir(parents=True,exist_ok=True)
    for stage in ("E3","E4"):
        verify(runtime,frozen)
        if stage=="E3":
            released=HERE/"extended_pressure/release/audit.json"
            if released.is_file():
                release=read(released)
                assert release["expected"]==release["complete"]==112 and not release["failed"]
                continue
        target=later/stage
        target.mkdir(exist_ok=True)
        cases=[s for s in frozen["cells"] if s["stage"]==stage]
        archived_root=first/stage
        resumed=[]
        def one(s):
            name=s["id"]
            record=completed(target,s,allow_censored=stage=="E3")
            if record is not None:
                return record
            abandoned=None
            if (target/name).exists():
                # Move only this abandoned experiment cell within the writable study root.
                abandoned=target/"interrupted"/(name+"-"+str(time()).replace(".","-"))
                abandoned.parent.mkdir(exist_ok=True)
                assert abandoned.resolve().is_relative_to(later.resolve())
                assert (target/name).resolve().is_relative_to(later.resolve())
                (target/name).rename(abandoned)
            record=completed(archived_root,s)
            if record is not None:
                shutil.copytree(archived_root/name,target/name)
                resumed.append(name)
                return record
            for previous in (abandoned,archived_root/name):
                if previous is not None:
                    record=repair_rho_audit(runtime,previous,target/name,s)
                    if record is not None:
                        return record
            return launch(runtime,target,s)
        if not (target/"audit.json").is_file():
            with ThreadPoolExecutor(max_workers=workers) as pool:
                records=list(pool.map(one,cases))
            combine(target,records)
            output(target/"recovery.json",dict(copied_complete_cells=sorted(resumed),
                   kept_previous_results=not not resumed,initial_attempt=str(archived_root)))
        gate=read(target/"audit.json")
        assert gate["complete"]==gate["expected"]==len(cases) and not gate["failed"]
        if stage=="E3" and not (HERE/"CAPRA_RESOURCE_PRESSURE_REPORT.md").is_file():
            pressure(target/"summary.json")
        if stage=="E4" and not (HERE/"CAPRA_TRACE_GENERALIZATION_REPORT.md").is_file():
            generalization(target/"summary.json")
    verify(runtime,frozen)
    report={s:read((first if s in ("E1","E2") else later)/s/"audit.json") for s in ("E1","E2","E3","E4")}
    release=HERE/"extended_pressure/release/audit.json"
    if release.is_file():
        report["E3"]=read(release)
    completion=later/"completed.json"
    if completion.is_file():
        assert read(completion)==report
    else:
        output(completion,report)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("runtime",type=Path)
    p.add_argument("--manifest",type=Path,default=HERE/"formal_manifest_v3.json")
    p.add_argument("--workers",type=int,default=8)
    a=p.parse_args()
    run(a.runtime.resolve(),a.manifest.resolve(),HERE/"verified_runs",HERE/"resumed_runs",a.workers)
