"""Audit the original pressure matrix and verified extensions before releasing E4."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from json import JSONDecodeError
from pathlib import Path
from time import sleep, time

from extend import execute
from harness import HERE, output, read
from pipeline import verify
from resume import combine, run as resume_study
from summarize import pressure


CENSORED=("WALL_LIMIT","ROUND_LIMIT")


def available(path):
    if path.is_file():
        try:
            return read(path)
        except JSONDecodeError:
            return None
    return None


def pressure_then_holdout(runtime,workers,recover_session=False):
    manifest=HERE/"formal_manifest_v3.json"
    frozen=read(manifest)
    first=HERE/"verified_runs"
    resume=HERE/"resumed_runs"
    additions=HERE/"extended_pressure"
    additions.mkdir(exist_ok=True)
    release=additions/"release"
    if (release/"audit.json").is_file():
        audit=read(release/"audit.json")
        if audit["expected"]==audit["complete"]==112 and not audit["failed"]:
            if not (HERE/"CAPRA_RESOURCE_PRESSURE_REPORT.md").is_file():
                pressure(release/"summary.json")
            return resume_study(runtime,manifest,first,resume,workers)
        if not recover_session:
            raise RuntimeError("Existing unsuccessful E3 release; inspect it before recovering")
        archive=additions/"interrupted"/("release-"+str(time()).replace(".","-"))
        archive.parent.mkdir(exist_ok=True)
        release.rename(archive)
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
    with ThreadPoolExecutor(max_workers=min(workers,3)) as pool:
        while True:
            for name,task in list(pending.items()):
                if task.done():
                    result=task.result()
                    assert result["status"] in ("ALL_COMPLETE",*CENSORED),(name,result)
                    pending.pop(name)
            waiting=set()
            for entry in sorted(stage.glob("*/result.json")):
                record=available(entry)
                if not record or record["status"] not in CENSORED:
                    continue
                name=record["id"]
                dest=additions/name
                result=available(dest/"result.json")
                if result and result["status"] not in CENSORED:
                    continue
                waiting.add(name)
                if name in pending:
                    continue
                archive=additions/"censored"
                if result:
                    rounds=read(dest/"raw/termination.json")["rounds"]
                    saved=archive/f"{name}-{rounds:08d}"
                    archive.mkdir(exist_ok=True)
                    dest.rename(saved)
                if not dest.exists():
                    previous=sorted(archive.glob(f"{name}-*"))
                    pending[name]=pool.submit(execute,runtime,previous[-1] if previous else entry.parent,dest)
            if available(original_release):
                initial=read(stage/"summary.json")
                missing=[r["id"] for r in initial if r["status"] in CENSORED and
                         not (additions/r["id"]/"result.json").is_file()]
                if not waiting and not missing:
                    break
            sleep(8)
    rows=read(stage/"summary.json")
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
    resume_study(runtime,manifest,first,resume,workers)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("runtime",type=Path)
    p.add_argument("--workers",type=int,default=8)
    p.add_argument("--recover-session",action="store_true")
    a=p.parse_args()
    pressure_then_holdout(a.runtime.resolve(),a.workers,a.recover_session)
