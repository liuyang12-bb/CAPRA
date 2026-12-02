"""Summarize complete paired results and separately report censored conditions."""
import argparse
import csv
import gzip
import json
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parents[1]
METHODS = ("SIA-P", "CAPRA-F", "CAPRA-FK", "CAPRA-RA", "CAPRA-FK-RA")
PAIRINGS = (("CAPRA-RA", "CAPRA-FK"), ("CAPRA-FK-RA", "CAPRA-FK"),
            ("CAPRA-FK-RA", "SIA-P"), ("CAPRA-FK-RA", "CAPRA-F"))


def table(path, rows):
    if rows:
        with path.open("w", encoding="utf8", newline="") as out:
            writer = csv.DictWriter(out, fieldnames=rows[0].keys())
            writer.writeheader()
            writer.writerows(rows)


def records(path):
    result = []
    for cell in sorted(p for p in path.glob("*") if p.is_dir()):
        verified = cell/"verified_result.json"
        saved = verified if verified.exists() else cell/"result.json"
        if saved.is_file():
            result.append(json.loads(saved.read_bytes()))
    return result


def get_jct(row, field):
    return (row.get("jct") or {}).get(field)


def same_state(path):
    rows = []
    for event_path in sorted(path.glob(f"*-{METHODS[-1]}/raw/events.jsonl.gz")):
        with gzip.open(event_path,"rt",encoding="utf8") as stream:
            for r in map(json.loads,stream):
                if not r["plan"]:
                    continue
                candidates = {c["label"]:c for c in r["selection"]["candidates"] if c["feasible"]}
                if "RA" not in candidates:
                    continue
                # Match the established F-first selector's epsilon and tie breaks.
                fk = candidates["F"]
                if "K" in candidates:
                    a,b = candidates["K"]["score"],fk["score"]
                    delta = a["phi"]-b["phi"]
                    delay = a["total_delay"]-b["total_delay"]
                    if delta > 1e-9 or abs(delta)<=1e-9 and (delay < -1e-9 or
                          abs(delay)<=1e-9 and a["changes"] < b["changes"]):
                        fk = candidates["K"]
                ra = candidates["RA"]
                changed = sum(a["node"] != fk["allocations"][j]["node"] for j,a in ra["allocations"].items())
                rho = lambda c:sum(a["rho"] for a in c["allocations"].values())
                rows.append(dict(cell=event_path.parents[1].name, round=r["round"], best_fk=fk["label"],
                    selected=r["selection"]["selected"], changed_nodes=changed,
                    rho_diff=rho(ra)-rho(fk), phi_diff=ra["score"]["phi"]-fk["score"]["phi"],
                    recovery_diff=ra["score"]["total_delay"]-fk["score"]["total_delay"]))
    return rows


def pair(complete):
    groups = {(r["level"],r["seed"],r["method"]):r for r in complete}
    rows, summary = [], []
    rng = np.random.default_rng(6422)
    for level in (85,70,100):
        for method,control in PAIRINGS:
            matched = sorted({seed for l,seed,m in groups if l==level and m==method and
                              (l,seed,control) in groups})
            for key in ("avg_jct","p50_jct","p95_jct","p99_jct","makespan"):
                values = []
                for seed in matched:
                    a,b = (groups[level,seed,m][key] for m in (method,control))
                    diff = 100*(1-a/b)
                    rows.append(dict(level=level,seed=seed,method=method,control=control,metric=key,improvement=diff))
                    values.append(diff)
                if values:
                    ci = (np.quantile(np.mean(rng.choice(values,size=(10000,len(values)),replace=True),axis=1),
                                   [.025,.975]).tolist() if len(values)>=2 else None)
                    summary.append(dict(level=level,method=method,control=control,metric=key,
                           pairs=len(values),mean=float(np.mean(values)),wins=sum(v>0 for v in values),ci95=ci))
    return rows,summary


def plot(pilot, complete, output):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    observed = [r for r in pilot if r["decision_p95"] is not None]
    if observed:
        fig, ax = plt.subplots(figsize=(8,4),layout="constrained")
        ax.bar([r["method"] for r in observed], [1000*r["decision_p95"] for r in observed],color="#3977a5")
        ax.set_ylabel("Controller decision P95 (ms)")
        ax.set_title("Mixed-64 preflight, seed 6400, first 2,000 rounds")
        ax.tick_params(axis="x",rotation=20)
        fig.savefig(output/"pilot_decision_p95.png",dpi=180)
        plt.close(fig)
    if complete:
        fig, axes=plt.subplots(1,3,figsize=(13,4),sharey=False,layout="constrained")
        for ax,level in zip(axes,(85,70,100)):
            for index,method in enumerate(METHODS):
                vals=[r["avg_jct"] for r in complete if r["level"]==level and r["method"]==method]
                ax.scatter([index]*len(vals),vals)
            ax.set_xticks(range(len(METHODS)),METHODS,rotation=30)
            ax.set_title(f"{level}% resource capacity")
            ax.set_ylabel("Average JCT (s), complete cells")
        fig.savefig(output/"formal_jct.png",dpi=180)
        plt.close(fig)


def report(root, output, pilot_root=None):
    output.mkdir(parents=True,exist_ok=True)
    method_order = {m:i for i,m in enumerate(METHODS)}
    order = lambda r:(r["level"],r["seed"],method_order[r["method"]])
    pilot_root = pilot_root or root/"pilot"
    pilot = _format_rows(sorted(records(pilot_root),key=order),"pilot")
    formal = _format_rows(sorted(records(root/"formal"),key=order),"formal")
    complete = [r for r in formal if r["status"]=="ALL_COMPLETE" and r["audit"]=="PASS" and r["completed"]==1000]
    table(output/"conditions.csv",pilot+formal)
    table(output/"pilot_same_state.csv",same_state(pilot_root))
    pairs, summary = pair(complete)
    table(output/"formal_pairs.csv",pairs)
    (output/"formal_pair_intervals.json").write_text(json.dumps(summary,indent=2)+"\n",encoding="utf8")
    plot(pilot,complete,output)
    return dict(pilot=pilot,formal=formal,formal_completed=len(complete),attempted=len(formal))


def _format_rows(rows,label):
    result=[]
    for r in rows:
        failure=r.get("failure") or {}
        timing=r.get("timings",{}).get("decision_seconds",{})
        counts=r.get("counters",{})
        result.append(dict(phase=label,level=r["level"],seed=r["seed"],method=r["method"],
            status=r["status"],audit=r["audit"],completed=r.get("completed",failure.get("completed")),
            rounds=r.get("rounds",failure.get("rounds")),avg_jct=get_jct(r,"mean"),
            p50_jct=get_jct(r,"p50"),p95_jct=get_jct(r,"p95"),p99_jct=get_jct(r,"p99"),
            makespan=r.get("makespan"),goodput=r.get("aggregate_goodput"),
            gpu_training=r.get("accounting",{}).get("gpu_training"),
            gpu_recovery=r.get("accounting",{}).get("gpu_recovery"),
            gpu_allocated=r.get("accounting",{}).get("gpu_allocated"),
            active_gpu_util=r.get("gpu_utilization",{}).get("gpu_training"),
            migrations=counts.get("transition_migration",0) if counts else None,
            decision_p50=timing.get("p50"),decision_p95=timing.get("p95"),decision_p99=timing.get("p99"),
            unnecessary_ra_migrations=r.get("placement_counts",{}).get("unnecessary_migrations"),
            retained_quota_rounds=counts.get("retained_quota_fallback_rounds",0) if counts else None,
            retained_quota_jobs=counts.get("retained_quota_fallback_jobs",0) if counts else None,
            failure=failure.get("error")))
    return result


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--root",type=Path,default=HERE/"runs")
    parser.add_argument("--output",type=Path,default=HERE/"results")
    parser.add_argument("--pilot-root",type=Path)
    a=parser.parse_args()
    result=report(a.root,a.output,a.pilot_root)
    (a.output/"status.json").write_text(json.dumps(result,indent=2)+"\n",encoding="utf8")
    print("pilot",len(result["pilot"]),"formal attempted",result["attempted"],
          "formal complete",result["formal_completed"])
