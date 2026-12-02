"""Create CSV, mechanism diagnostics and scientific figures from the closed-loop matrix."""
import argparse
from collections import Counter
from pathlib import Path

from metrics import csv_file, events, output, read, signed_r_gain
from runtime import METHODS, TRACES, digest

LABELS=dict(zip(METHODS,("SIA-P","F","FK","FKR")))


def s4_examples(folder,matrix):
    """Use realized remaining work for diagnostics on the actual FKR trajectory."""
    rows=[]
    for trace in TRACES:
        cell=matrix/"S4"/trace/"CAPRA"
        if not (cell/"measured/jobs.csv").is_file():
            continue
        terminal={}
        for r in events(cell):
            for e in r["executions"]:
                if e["completion_time"] is not None:
                    terminal[e["job"]]=e["completion_time"],e["progress_after"]
        for r in events(cell):
            by_label={c["label"]:c for c in r["selection"]["candidates"]}
            raw,net,compared=signed_r_gain(by_label)
            if not compared:
                continue
            f,k,free=(by_label[s] for s in ("F","K","R"))
            for e in r["executions"]:
                j=e["job"]
                if j not in free["allocations"] or j not in terminal:
                    continue
                f_score,free_score=f["score"]["jobs"][j],free["score"]["jobs"][j]
                left=terminal[j][0]-r["time"]
                work=terminal[j][1]-e["progress_before"]
                if j in r["locks"]:
                    assert f["allocations"][j]==free["allocations"][j]==r["locks"][j]
                    assert f_score["delay"]==free_score["delay"]==r["lock_remaining"][j]
                segment=next((s for s in e["segments"] if s["seconds"]>0),None)
                rate=segment["raw_rate"] if segment and segment["atomic_bsz"]==r["plan"][j]["atomic_bsz"] and segment["accum_steps"]==r["plan"][j]["accum_steps"] else None
                rows.append(dict(trace=trace,round=r["round"],time=r["time"],job=j,
                                 stage="near" if left<=60 else "middle" if left<=180 else "long",
                                 observed_seconds_to_finish=left, observed_remaining_work=work,
                                 observed_raw_rate=rate,actual_choice=r["selection"]["selected"],
                                 lock=j in r["locks"],lock_jobs=len(r["locks"]),
                                 F_delay=f_score["delay"],K_delay=k["score"]["jobs"][j]["delay"] if k["feasible"] else None,
                                 R_delay=free_score["delay"],F_node=f["allocations"][j]["node"],R_node=free["allocations"][j]["node"],
                                 F_rho=f_score["rho"],R_rho=free_score["rho"],R_extra_node_migration=free_score["kind"]=="migration" and free_score["delay"]>f_score["delay"],
                                 R_minus_F_raw=raw,R_minus_F_phi=net,
                                 eta_delta_at_fixed_rate=free_score["delay"]-f_score["delay"]+work/rate*(1/free_score["rho"]-1/f_score["rho"]) if rate else None))
    csv_file(folder/"S4_cost_progress.csv",rows)
    counts=Counter()
    for r in rows:
        counts[r["stage"]+"/observations"]+=1
        if r["R_extra_node_migration"]:
            counts[r["stage"]+"/R_extra_node_migration"]+=1
        if r["lock"]:
            counts[r["stage"]+"/locked"]+=1
    output(folder/"S4_cost_progress_summary.json",dict(job_round_counts=counts))


def draw(folder,rows):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import numpy as np

    names=[(f"S{i}",t) for i in range(1,5) for t in TRACES]
    ticks=np.arange(len(names))
    fig,axes=plt.subplots(3,1,figsize=(12,9),sharex=True,layout="constrained")
    for i,method in enumerate(METHODS):
        entries={(r["scenario"],r["trace"]):r for r in rows if r["method"]==method}
        points=ticks+(i-1.5)*.2
        for ax,key in zip(axes,("mean_jct","p99_jct","gpu_utilization")):
            vals=[entries.get(e,{}).get(key) for e in names]
            ax.bar(points,[np.nan if v is None else (v*100 if key=="gpu_utilization" else v)
                           for v in vals],width=.19,label=LABELS[method])
    for ax,label in zip(axes,("Mean JCT (s)","P99 JCT (s)","Effective GPU utilization (%)")):
        ax.set_ylabel(label)
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)
    axes[0].legend(ncols=4,loc="upper right")
    axes[-1].set_xticks(ticks,[f"{s}\n{'W2' if t==TRACES[0] else 'W6'}" for s,t in names])
    fig.savefig(folder/"performance.png",dpi=180)
    fig.savefig(folder/"performance.pdf")
    plt.close(fig)


def summarize(matrix,folder):
    cells=read(matrix/"matrix.json")
    assert len(cells)==32
    folder.mkdir(parents=True,exist_ok=False)
    fields=("order","scenario","trace","profile","method","status","completed","jobs","mean_jct","p50_jct","p95_jct",
            "p99_jct","makespan","normalized_aggregate_goodput","training_gpu_seconds","recovery_gpu_seconds",
            "allocated_gpu_seconds","gpu_utilization","allocated_gpu_fraction","recovery_job_seconds",
            "decision_median","decision_p95","decision_max","nonempty_decisions")
    rows=[]
    for c in cells:
        v={k:c.get(k) for k in fields}
        v.update({f"selected_{k}":c.get("selected",{}).get(k,0) for k in ("P","F","K","R")})
        v.update({f"count_{k}":c.get("counts",{}).get(k) for k in ("migration","aux_update","lock_job_rounds",
                  "r_gain_raw_rounds","r_gain_net_rounds","r_blocked_by_cost","gpu_fragmentation_request_job_type_rounds",
                  "active_job_not_admitted")})
        rows.append(v)
    csv_file(folder/"results.csv",rows)
    paired=[]
    for scenario,trace in dict.fromkeys((c["scenario"],c["trace"]) for c in cells):
        x={LABELS[c["method"]]:c for c in cells if (c["scenario"],c["trace"])==(scenario,trace)}
        if any(c["status"]!="ALL_COMPLETE" for c in x.values()):
            continue
        for left,right in (("F","SIA-P"),("FK","F"),("FKR","FK"),("FKR","F"),("FKR","SIA-P")):
            a,b=x[left],x[right]
            d=dict(scenario=scenario,trace=trace,method=left,reference=right)
            for f in ("mean_jct","p50_jct","p95_jct","p99_jct","makespan","recovery_job_seconds"):
                d[f+"_delta"]=a[f]-b[f]
                d[f+"_pct"]=100*(a[f]/b[f]-1) if b[f] else None
            for f in ("training_gpu_seconds","recovery_gpu_seconds","allocated_gpu_seconds"):
                d[f+"_delta"]=a[f]-b[f]
            d["migration_delta"]=a["counts"].get("migration",0)-b["counts"].get("migration",0)
            paired.append(d)
    csv_file(folder/"comparisons.csv",paired)
    s4_examples(folder,matrix)
    draw(folder,cells)
    output(folder/"summary.json",dict(matrix_sha256=digest(matrix/"matrix.json"),common_seed=0,cells=cells,comparisons=paired))


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("matrix",type=Path)
    p.add_argument("output",type=Path)
    a=p.parse_args()
    summarize(a.matrix,a.output)
