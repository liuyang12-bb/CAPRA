"""Dispatch the ordered 32-cell study after the validated six-cell regression."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
from pathlib import Path
import subprocess
import sys
import time

from metrics import audit, output, read
from runtime import HERE, METHODS, TRACES, digest, environment, get_cell, make_receipt, verify

CASES=("S1","S2","S3","S4")
WALL=900
ROUNDS=6000


def plan():
    result=[]
    for case in CASES:
        path=HERE/"static"/(case+".json")
        spec=read(path)
        assert spec["scenario"]==case and spec["seed"]==0
        assert spec["round_seconds"]==60 and spec["horizon_seconds"]==180
        assert spec["methods"]==["SIA-P","F","FK","FKR"]
        assert spec["workloads"]==[f"data/{trace}.csv" for trace in TRACES]
        for trace in TRACES:
            for method in METHODS:
                result.append(dict(scenario=case,trace=trace,method=method,profile=spec["profile"],
                                   order=len(result)+1))
    return result


def freeze(root,regression,receipt):
    assert read(regression)["status"]=="PASS" and len(read(regression)["cells"])==6
    assert read(HERE/"corrected_probe.json")["corrected_used_gpu_seconds"]==54
    output(receipt,dict(receipt=make_receipt(root),regression_sha256=digest(regression),
                        cells=plan(),wall_per_cell=WALL,max_rounds=ROUNDS,
                        launch_schedule="S1–S4 in order; within each scenario W2 then W6; "
                        "for each workload P, F, FK, FKR launched in order with independent processes"))


def replay_original(root, folder):
    cells=[(trace,method) for trace in TRACES for method in ("SIA-P","CAPRA-Fixed","CAPRA")]
    def run_one(cell):
        trace,method=cell
        status=get_cell(root,trace,method,"public",folder/trace/method)
        print(trace,method,status,flush=True)
        return status["exit_code"]==0
    with ThreadPoolExecutor(max_workers=len(cells)) as workers:
        statuses=list(workers.map(run_one,cells))
    return int(not all(statuses))


def scenario(cells,root,folder):
    with ExitStack() as handles:
        running=[]
        for spec in cells:
            case,trace,method,profile=[spec[k] for k in ("scenario","trace","method","profile")]
            path=folder/case/trace/method
            path.parent.mkdir(parents=True,exist_ok=True)
            log=handles.enter_context(path.with_suffix(".log").open("xb"))
            command=[sys.executable,"-X","utf8","-B","-m","capra.runner_v2",
                     "--input",str(root/"data"/(trace+".csv")), "--method",method,
                     "--responses",str(root/"data"/(profile+".json")), "--output",str(path),
                     "--wall-limit",str(WALL),"--max-rounds",str(ROUNDS)]
            began=time.monotonic()
            proc=subprocess.Popen(command,cwd=root,env=environment(root),stdout=log,stderr=subprocess.STDOUT)
            running.append((spec,path,proc,began))
            print("START",spec["order"],case,trace,method,proc.pid,flush=True)
        results=[]
        for spec,path,proc,began in running:
            timed_out=False
            try:
                code=proc.wait(timeout=max(1,960-(time.monotonic()-began)))
            except subprocess.TimeoutExpired:
                proc.kill()
                code=proc.wait()
                timed_out=True
            status=dict(spec,exit_code=code,process_timeout=timed_out)
            output(path.with_suffix(".process.json"),status)
            if not code and (path/"termination.json").is_file():
                try:
                    cluster=read(root/"configs/cluster.json")
                    m=audit(path,path/"measured",cluster)
                    status.update(m)
                except (AssertionError,KeyError,ValueError,TypeError,OSError) as error:
                    status.update(status="AUDIT_ERROR",error=str(error))
            else:
                failure=path/"failure.json"
                status.update(status="TIMEOUT" if timed_out else "FAILED",
                              error=read(failure).get("error") if failure.is_file() else None)
            print("END",spec["order"],status["status"],status.get("completed"),flush=True)
            results.append(status)
    output(folder/cells[0]["scenario"]/"summary.json",results)
    return results


def run(root,regression,receipt,folder):
    frozen=read(receipt)
    verify(root,frozen["receipt"])
    assert frozen["regression_sha256"]==digest(regression) and read(regression)["status"]=="PASS"
    assert frozen["cells"]==plan() and frozen["wall_per_cell"]==WALL and frozen["max_rounds"]==ROUNDS
    folder.mkdir(parents=True,exist_ok=False)
    output(folder/"provenance.json",dict(frozen_receipt_sha256=digest(receipt),
                                       regression_sha256=digest(regression)))
    results=[]
    for case in CASES:
        results.extend(scenario([s for s in frozen["cells"] if s["scenario"]==case],root,folder))
        if any(r["status"]=="AUDIT_ERROR" or (r["status"]=="FAILED" and r.get("error"))
               for r in results):
            output(folder/"halt.json",dict(reason="Potential correctness failure",results=results))
            return 1
    verify(root,frozen["receipt"])
    output(folder/"matrix.json",results)
    return 0


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("mode",choices=("freeze","run","regress"))
    p.add_argument("root",type=Path)
    p.add_argument("regression",type=Path,nargs="?")
    p.add_argument("receipt",type=Path,nargs="?")
    p.add_argument("--output",type=Path)
    a=p.parse_args()
    if a.mode=="freeze":
        freeze(a.root.resolve(),a.regression,a.receipt)
    elif a.mode=="regress":
        sys.exit(replay_original(a.root.resolve(),a.output.resolve()))
    else:
        sys.exit(run(a.root.resolve(),a.regression,a.receipt,a.output.resolve()))
