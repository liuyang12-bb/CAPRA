"""Audit the original pressure matrix and verified extensions before releasing E4."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from time import sleep, time

from extend import execute
from harness import HERE, output, read, run_phase
from pipeline import verify
from resume import combine
from summarize import generalization, pressure


def pressure_then_holdout(runtime,workers,recover_session=False):
    manifest=HERE/"formal_manifest_v3.json"
    frozen=read(manifest)
    first=HERE/"verified_runs"
    resume=HERE/"resumed_runs"
    additions=HERE/"extended_pressure"
    additions.mkdir(exist_ok=True)
    if recover_session:
        for path in additions.iterdir():
            if path.name.startswith(("W3.","W4.")) and path.is_dir() and not (path/"result.json").is_file():
                archive=additions/"interrupted"/(path.name+"-"+str(time()).replace(".","-"))
                archive.parent.mkdir(exist_ok=True)
                assert path.resolve().is_relative_to(additions.resolve())
                assert archive.resolve().is_relative_to(additions.resolve())
                path.rename(archive)
    stage=resume/"E3"
    original_release=stage/"audit.json"
    verify(runtime,frozen)
    for key,n in (("E1",36),("E2",72)):
        a=read(first/key/"audit.json")
        assert a["complete"]==n and not a["failed"],key
    pending={}
    with ThreadPoolExecutor(max_workers=1) as pool:
        while not original_release.is_file() or any(not f.done() for f in pending.values()):
            for entry in sorted(stage.glob("*/result.json")):
                record=read(entry)
                name=record["id"]
                dest=additions/name
                if record["status"] in ("WALL_LIMIT","ROUND_LIMIT") and name not in pending and not dest.exists():
                    pending[name]=pool.submit(execute,runtime,entry.parent,dest)
            for name,task in pending.items():
                if task.done():
                    assert task.result()["status"]=="ALL_COMPLETE",name
            sleep(8)
        remaining=[r for r in read(stage/"summary.json") if r["status"] in ("WALL_LIMIT","ROUND_LIMIT")]
        for row in remaining:
            leaf=additions/row["id"]
            if not (leaf/"result.json").is_file() and not leaf.exists():
                execute(runtime,stage/row["id"],leaf)
    rows=read(stage/"summary.json")
    release=additions/"release"
    release.mkdir(exist_ok=True)
    paths,records={},[]
    for r in rows:
        cell=stage/r["id"] if r["status"]=="ALL_COMPLETE" else additions/r["id"]
        record=read(cell/"result.json") if (cell/"result.json").is_file() else r
        paths[r["id"]]=cell.relative_to(HERE).as_posix()
        assert {k:record[k] for k in read(stage/r["id"]/"spec.json")}==read(stage/r["id"]/"spec.json")
        records.append(record)
    output(release/"routing.json",paths)
    output(release/"first_attempt_statuses.json",Counter(r["status"] for r in rows))
    combine(release,records)
    assert len(records)==112
    pressure(release/"summary.json")
    verify(runtime,frozen)
    if not (resume/"E4").exists():
        assert not run_phase(runtime,resume,manifest,"E4",workers)
        generalization(resume/"E4/summary.json")


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("runtime",type=Path)
    p.add_argument("--workers",type=int,default=8)
    p.add_argument("--recover-session",action="store_true")
    a=p.parse_args()
    pressure_then_holdout(a.runtime.resolve(),a.workers,a.recover_session)
