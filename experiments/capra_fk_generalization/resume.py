"""Preserve completed cells and resume a stage after its host session is interrupted."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from time import time

from harness import HERE, PRIOR, csv_file, digest, launch, measure, output, read
from pipeline import verify


def completed(source,spec):
    result=source/spec["id"]/"result.json"
    if not result.is_file():
        return None
    record=read(result)
    assert all(record[k]==v for k,v in spec.items()),spec["id"]
    assert record["status"]=="ALL_COMPLETE" and record["completed"]==80,record
    raw=result.parent/"raw"
    repeat=measure(raw,spec)
    assert all(repeat[k]==record[k] for k in repeat),(spec["id"],"measurement order")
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
        target=later/stage
        target.mkdir(exist_ok=True)
        cases=[s for s in frozen["cells"] if s["stage"]==stage]
        archived_root=first/stage
        resumed=[]
        def one(s):
            from shutil import copytree
            name=s["id"]
            if (target/name/"result.json").is_file():
                return completed(target,s)
            if (target/name).exists():
                # Move only this abandoned experiment cell within the writable study root.
                abandoned=target/"interrupted"/(name+"-"+str(time()).replace(".","-"))
                abandoned.parent.mkdir(exist_ok=True)
                assert abandoned.resolve().is_relative_to(later.resolve())
                assert (target/name).resolve().is_relative_to(later.resolve())
                (target/name).rename(abandoned)
            record=completed(archived_root,s)
            if record is not None:
                copytree(archived_root/name,target/name)
                resumed.append(name)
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
    output(later/"completed.json",report)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("runtime",type=Path)
    p.add_argument("--workers",type=int,default=8)
    a=p.parse_args()
    run(a.runtime.resolve(),HERE/"formal_manifest_v2.json",HERE/"verified_runs",HERE/"resumed_runs",a.workers)
