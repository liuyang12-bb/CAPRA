"""Post-experiment compare designs using raw events and matched job IDs."""
import argparse
from collections import Counter, defaultdict
import csv
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from metrics import csv_file, events, output, read, signed_r_gain
from runtime import METHODS, TRACES


def job_stats(cell):
    with (cell/"measured/jobs.csv").open(encoding="utf8",newline="") as f:
        return {r["job"]:r for r in csv.DictReader(f)}


def compare(folder,case,trace):
    cells={m:folder/case/trace/m for m in METHODS}
    records={m:read(p/"measured/metrics.json") for m,p in cells.items()
             if (p/"measured/metrics.json").is_file()}
    if records.keys()!=cells.keys() or any(c["status"]!="ALL_COMPLETE" for c in records.values()):
        return dict(case=case,trace=trace,complete=False), []
    stats={m:job_stats(p) for m,p in cells.items()}
    pairs, by_method = [], []
    for m,q in (("CAPRA-Fixed","SIA-P"),("CAPRA-FK","CAPRA-Fixed"),("CAPRA","CAPRA-FK")):
        a,b=stats[m],stats[q]
        assert set(a)==set(b)
        avg=Counter()
        for j,x in a.items():
            y=b[j]
            stats_fields=("jct","waiting","training","recovery")
            diff={k:float(x[k])-float(y[k]) for k in stats_fields}
            assert abs(diff["jct"]-sum(diff[k] for k in stats_fields[1:]))<1e-6
            avg.update(diff)
            avg["faster"]+=diff["jct"] < -1e-7
            avg["slower"]+=diff["jct"] > 1e-7
            avg["tie"]+=abs(diff["jct"])<=1e-7
            pairs.append(dict(scenario=case,trace=trace,method=m,reference=q,job=j,app=x["app"],**diff))
        for k in stats_fields:
            avg[k]/=len(a)
        by_method.append(dict(method=m,reference=q,average_delta=dict(avg)))
    seen, retained_seconds, differences = Counter(), Counter(), {}
    by_t={}
    for method,path in cells.items():
        by_t[method]={r["time"]:{j:(a["gpu_type"],a["gpus"],a["atomic_bsz"],a["accum_steps"]) for j,a in r["plan"].items()}
                      for r in events(path)}
    for other in ("CAPRA-Fixed","CAPRA-FK","SIA-P"):
        common=by_t["CAPRA"].keys()&by_t[other].keys()
        differences[other]=min((t for t in common if by_t["CAPRA"][t]!=by_t[other][t]),default=None)
    for row in events(cells["CAPRA"]):
        if not row["allocations"]:
            continue
        cand={c["label"]:c for c in row["selection"]["candidates"]}
        raw,net,matched=signed_r_gain(cand)
        winner=row["selection"]["selected"]
        seen["chosen_"+winner]+=1
        if not matched:
            continue
        seen["raw_gain_positive"]+=raw>1e-9
        seen["net_gain_positive"]+=net>1e-9
        if raw>1e-9 and net < -1e-9:
            seen["raw_gain_reversed_after_cost"]+=1
        if winner=="R":
            f,r=(cand[k] for k in ("F","R"))
            k=cand["K"]
            incremental=r["score"]["phi"]-max(f["score"]["phi"],
                                                  k["score"]["phi"] if k["feasible"] else -1.)
            seen["R_strictly_beats_FK"]+=incremental>1e-9
            retained_seconds["incremental_phi_when_R_chosen"]+=incremental
            retained_seconds["R_minus_F_extra_delay_when_R_chosen"]+=r["score"]["total_delay"]-f["score"]["total_delay"]
    return dict(case=case,trace=trace,complete=True,by_method=by_method,first_gpu_batch_divergence=differences,
                FKR_same_state_counts=seen,FKR_same_state_sums=retained_seconds),pairs


def application_goodput(cell,identity):
    work=defaultdict(Counter)
    horizon=read(cell/"termination.json")["simulated_seconds"]
    for job in job_stats(cell).values():
        app=work[job["app"]]
        app.update(progress=float(job["progress"]), training=float(job["training"]),
                   jobs=1, completed=bool(job["completion"]))
    return [dict(**identity,app=name,**c,simulated_seconds=horizon,
                 cluster_progress_per_second=c["progress"]/horizon if horizon else None,
                 training_progress_per_second=c["progress"]/c["training"] if c["training"] else None)
            for name,c in sorted(work.items())]


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("matrix",type=Path)
    p.add_argument("output",type=Path)
    a=p.parse_args()
    a.output.mkdir(parents=True,exist_ok=False)
    cohorts,pairs,applications=[],[],[]
    for case in ("S1","S2","S3","S4"):
        for trace in TRACES:
            r,j=compare(a.matrix,case,trace)
            cohorts.append(r)
            pairs.extend(j)
            for method in METHODS:
                cell=a.matrix/case/trace/method
                if (cell/"measured/jobs.csv").is_file():
                    applications.extend(application_goodput(
                        cell,dict(scenario=case,trace=trace,method=method)))
    output(a.output/"comparison_details.json",cohorts)
    csv_file(a.output/"paired_jobs.csv",pairs)
    csv_file(a.output/"application_goodput.csv",applications)
