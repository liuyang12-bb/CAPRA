"""Audit event ledgers and check archived vs corrected v2 trajectories."""
import argparse
from collections import Counter, defaultdict
import csv
import gzip
from hashlib import sha256
from itertools import zip_longest
import json
from math import isclose
from pathlib import Path

import numpy as np
from runtime import BASE, HERE, ROOT, TRACES, digest, git

ARCHIVED = ROOT/"runs/capra_v2/CAPRA_V2_R1"
COUNTERS = {"used_gpu_seconds","recovery_gpu_seconds","allocated_gpu_seconds"}
TIMING = {"gpu_stage_seconds","reference_seconds","candidate_seconds","mapping_scoring_seconds",
          "commit_seconds","decision_seconds","generation_seconds"}
TOL = 1e-7


def read(path):
    return json.loads(path.read_bytes())


def events(cell):
    with gzip.open(cell/"events.jsonl.gz","rt",encoding="utf8") as f:
        yield from map(json.loads,f)


def output(path,value):
    with path.open("x",encoding="utf8") as f:
        json.dump(value,f,indent=2,ensure_ascii=False,allow_nan=False)
        f.write("\n")


def csv_file(path,rows):
    if not rows:
        return
    with path.open("x",encoding="utf8",newline="") as f:
        writer=csv.DictWriter(f,fieldnames=rows[0])
        writer.writeheader()
        writer.writerows(rows)


def close(a,b):
    assert isclose(a,b,abs_tol=TOL,rel_tol=0), (a,b)


def first_change(a,b,path="",strict=True):
    if isinstance(a,dict) and isinstance(b,dict):
        for k in sorted((a.keys() | b.keys())-TIMING-COUNTERS):
            if k not in a or k not in b:
                return dict(path=f"{path}/{k}",before=a.get(k),after=b.get(k))
            diff=first_change(a[k],b[k],f"{path}/{k}",strict)
            if diff:
                return diff
    elif isinstance(a,list) and isinstance(b,list) and len(a)==len(b):
        for i,(left,right) in enumerate(zip(a,b)):
            diff=first_change(left,right,f"{path}/{i}",strict)
            if diff:
                return diff
    elif a!=b and (strict or not all(isinstance(x,(int,float)) for x in (a,b))
                   or not isclose(a,b,abs_tol=1e-9,rel_tol=0)):
        return dict(path=path,before=a,after=b)
    return None


def regression(old,new):
    count=0
    for left,right in zip_longest(events(old),events(new)):
        # Independently account for floating-point noise across the two runs.
        diff=first_change(left,right,strict=False)
        if diff:
            return dict(status="DIVERGENCE",round=count,first_difference=diff)
        count+=1
    fields=("status","completed","total","rounds","simulated_seconds")
    terms=[read(p/"termination.json") for p in (old,new)]
    assert all(terms[0][k]==terms[1][k] for k in fields) and terms[0]["completed"]==80
    with (old/"per_job.csv").open(encoding="utf8",newline="") as f, (new/"per_job.csv").open(encoding="utf8",newline="") as g:
        for a,b in zip_longest(csv.DictReader(f),csv.DictReader(g)):
            assert a is not None and b is not None
            for k in ("completion","jct","training","waiting","recovery","progress"):
                close(float(a[k]),float(b[k]))
    return dict(status="PASS",rounds=count,completed=80,source_events_sha256=digest(old/"events.jsonl.gz"),
                corrected_events_sha256=digest(new/"events.jsonl.gz"))


def signed_r_gain(candidates):
    f,r = (candidates.get(k) for k in ("F","R"))
    if f is None or r is None or not r["feasible"]:
        return 0.,0.,False
    raw = sum(a["rho"] for a in r["allocations"].values())-sum(a["rho"] for a in f["allocations"].values())
    return raw,r["score"]["phi"]-f["score"]["phi"],True


def audit(cell, destination, cluster, archived=False):
    start=read(cell/"start.json")
    term=read(cell/"termination.json")
    source=ROOT/"data"/Path(start["input"]).name
    assert digest(source)==start["input_sha256"]
    with source.open(encoding="utf8",newline="") as f:
        workload={r["name"]:r for r in csv.DictReader(f)}
    nodes={n["id"]:n for n in cluster}
    by_job={j:Counter() for j in workload}
    node_rows, round_rows, others, candidate_nodes = [],[],[],[]
    decisions, selected, feasible, rejected, totals, colocation = [],Counter(),Counter(),Counter(),Counter(),Counter()
    productive_colocation=Counter()
    classes={"cifar10":"C","deepspeech2":"N" if Path(start.get("responses","public")).stem=="cn" else "M",
             "bert":"N"}
    app=lambda j: workload[j]["application"]
    combo=lambda js: "+".join(sorted(classes.get(app(j),app(j)) for j in js))
    expected={"SIA-P":["P"],"CAPRA-Fixed":["F"],"CAPRA-FK":["F","K"],"CAPRA":["F","K","R"]}[start["method"]]
    for row in events(cell):
        t,period = row["time"],row["interval"]
        allocations=row["allocations"]
        selection=row["selection"]
        candidates={c["label"]:c for c in selection["candidates"]}
        assert list(candidates)==expected
        assert all(c["allocations"].get(j)==locked for c in candidates.values() if c["feasible"]
                   for j,locked in row["locks"].items())
        for label,c in candidates.items():
            if c["feasible"]:
                feasible[label]+=1
                if allocations:
                    for nid in nodes:
                        assigned={j:a for j,a in c["allocations"].items() if a["node"]==nid}
                        candidate_nodes.append(dict(round=row["round"],candidate=label,node=nid,
                            jobs="|".join(sorted(assigned)),composition=combo(assigned),
                            cpu=sum(a["cpu"] for a in assigned.values()),ram=sum(a["ram"] for a in assigned.values()),
                            gpus=sum(a["gpus"] for a in assigned.values()),sum_rho=sum(a["rho"] for a in assigned.values())))
            else:
                rejected[label+"/"+c["reason"]]+=1
        assert candidates[selection["selected"]]["allocations"]==allocations
        raw,net,compared=signed_r_gain(candidates)
        if allocations:
            decisions.append(row["decision_seconds"])
            selected[selection["selected"]]+=1
            totals.update(r_gain_raw_rounds=int(compared and raw>TOL), r_gain_net_rounds=int(compared and net>TOL),
                          r_blocked_by_cost=int(compared and raw>TOL and net < -TOL),
                          lock_job_rounds=len(row["locks"]))
        for node in nodes:
            members=[a for a in row["executions"] if a["allocation"] and a["allocation"]["node"]==node]
            changes=sorted({point for member in members for segment in member["segments"]
                            for point in (segment["start"],segment["start"]+segment["seconds"])})
            for begin,end in zip(changes,changes[1:]):
                middle=(begin+end)/2
                jointly_training=[m["job"] for m in members if any(
                    e["start"]<=middle<e["start"]+e["seconds"] for e in m["segments"])]
                productive_colocation[combo(jointly_training)]+=end-begin
        for tr in row["transitions"]:
            totals[tr["kind"]]+=1
        for a in row["executions"]:
            j=a["job"]; x=a["allocation"]; g=x["gpus"] if x else 0
            train=sum(z["seconds"]*g for z in a["segments"])
            recover=a["recovery"]*g
            lease=max(0.,t+period-a["start"])*g
            end_cut=(a["end"]-a["start"])*g
            close(train, a["training"]*g)
            close(end_cut,train+recover)
            if not archived:
                close(a["used_gpu_seconds"],train)
                close(a["recovery_gpu_seconds"],recover)
                close(a["allocated_gpu_seconds"],lease)
            by_job[j].update(training_gpu_seconds=train,recovery_gpu_seconds=recover,allocated_gpu_seconds=lease,
                             service_gpu_seconds=end_cut,training=a["training"],recovery=a["recovery"],waiting=a["waiting"],
                             active_progress=a["progress_after"]-a["progress_before"])
            if a["completion_time"] is not None:
                by_job[j]["completion"]=a["completion_time"]
            if a["start"]<=t and j not in allocations:
                totals["active_job_not_admitted"]+=1
        min_unadmitted={}
        for a in row["executions"]:
            if a["start"]<=t and a["job"] not in allocations:
                # Requests from the original trace are diagnostic only. Sia may legally run a smaller shape.
                g=int(workload[a["job"]]["num_replicas"])
                min_unadmitted[a["job"]]=g
        for node,n in nodes.items():
            jobs=[k for k,a in allocations.items() if a["node"]==node]
            size,cpu,ram=row["node_usage"][node]
            memberships=combo(jobs)
            colocation[memberships]+=period
            node_rows.append(dict(round=row["round"],node=node,jobs="|".join(sorted(jobs)),gpus=size,cpu=cpu,ram=ram,
                                  composition=memberships,sum_rho=sum(allocations[k]["rho"] for k in jobs)))
        for gpu_type in sorted({n["gpu_type"] for n in cluster}):
            free=[n["gpus"]-row["node_usage"][nid][0] for nid,n in nodes.items() if n["gpu_type"]==gpu_type]
            totals["gpu_fragmentation_request_job_type_rounds"]+=sum(max(free)<g<=sum(free) for g in min_unadmitted.values())
        if compared:
            f,r=(candidates[k]["allocations"] for k in ("F","R"))
            raw_rates={e["job"]:e["segments"][0]["raw_rate"] for e in row["executions"] if e["segments"]
                       and e["job"] in row["plan"] and
                       e["segments"][0]["atomic_bsz"]==row["plan"][e["job"]]["atomic_bsz"] and
                       e["segments"][0]["accum_steps"]==row["plan"][e["job"]]["accum_steps"]}
            for j,a in r.items():
                if f[j]["node"]==a["node"] and abs(a["rho"]-f[j]["rho"])>TOL:
                    rate=raw_rates.get(j)
                    others.append(dict(round=row["round"],job=j,app=app(j),node=a["node"],F_rho=f[j]["rho"],R_rho=a["rho"],
                                       F_goodput=rate*f[j]["rho"] if rate is not None else None,
                                       R_goodput=rate*a["rho"] if rate is not None else None,
                                       F_node_sum=sum(x["rho"] for x in f.values() if x["node"]==a["node"]),
                                       R_node_sum=sum(x["rho"] for x in r.values() if x["node"]==a["node"])))
        round_rows.append(dict(round=row["round"],time=t,selected=selection["selected"],phi=selection["phi"],
                               F_phi=candidates.get("F",{}).get("score",{}).get("phi"),
                               K_phi=candidates.get("K",{}).get("score",{}).get("phi"),
                               R_phi=candidates.get("R",{}).get("score",{}).get("phi"),
                               R_minus_F_raw=raw if compared else None,R_minus_F_phi=net if compared else None,
                               R_feasible=compared,locks=len(row["locks"]),not_admitted=len(min_unadmitted)))
    if not archived:
        assert read(cell/"v2_audit.json")["status"]=="PASS"
    jobs=[]
    for j,m in by_job.items():
        arrival=float(workload[j]["time"])
        jct=m["completion"]-arrival if "completion" in m else None
        if jct is not None:
            close(jct,m["training"]+m["waiting"]+m["recovery"])
        jobs.append(dict(job=j,app=app(j),arrival=arrival,completion=m.get("completion"),jct=jct,waiting=m["waiting"],
                         training=m["training"],recovery=m["recovery"],training_gpu_seconds=m["training_gpu_seconds"],
                         recovery_gpu_seconds=m["recovery_gpu_seconds"],allocated_gpu_seconds=m["allocated_gpu_seconds"],
                         progress=m["active_progress"],training_goodput=m["active_progress"]/m["training"] if m["training"] else None,
                         end_to_end_goodput=m["active_progress"]/jct if jct else None))
    done=[r for r in jobs if r["jct"] is not None]
    finished=len(done)==len(jobs)
    assert len(done)==term["completed"] and len(round_rows)==term["rounds"]
    jcts=[j["jct"] for j in done]
    capacity=sum(n["gpus"] for n in cluster)*term["simulated_seconds"]
    utilization={}
    for k in ("training_gpu_seconds","recovery_gpu_seconds","allocated_gpu_seconds"):
        utilization[k]=sum(j[k] for j in jobs)
    utilization.update(capacity_gpu_seconds=capacity,
                       gpu_utilization=utilization["training_gpu_seconds"]/capacity if capacity else None,
                       allocated_gpu_fraction=utilization["allocated_gpu_seconds"]/capacity if capacity else None)
    close(sum(r["gpus"]*start["interval"] for r in node_rows),utilization["allocated_gpu_seconds"])
    assert utilization["allocated_gpu_seconds"]+TOL>=utilization["training_gpu_seconds"]+utilization["recovery_gpu_seconds"]
    row=dict(method=start["method"],status=term["status"],completed=len(done),jobs=len(jobs),**utilization,
             mean_jct=float(np.mean(jcts)) if finished else None,
             **{f"p{x}_jct":float(np.percentile(jcts,x)) if finished else None for x in (50,95,99)},
             makespan=max(j["completion"] for j in done)-min(j["arrival"] for j in jobs) if finished else None,
             normalized_aggregate_goodput=len(done)/term["simulated_seconds"] if finished else None,
             selected=dict(selected),feasible=dict(feasible),infeasible=dict(rejected),counts=dict(totals),
             recovery_job_seconds=sum(x["recovery"] for x in jobs),
             node_colocation_seconds=dict(colocation),
             node_concurrent_training_seconds=dict(productive_colocation),nonempty_decisions=len(decisions),
             decision_median=float(np.median(decisions)) if decisions else None,
             decision_p95=float(np.percentile(decisions,95)) if decisions else None,
             decision_max=max(decisions,default=None))
    destination.mkdir(parents=True,exist_ok=False)
    csv_file(destination/"jobs.csv",jobs)
    csv_file(destination/"rounds.csv",round_rows)
    csv_file(destination/"nodes.csv",node_rows)
    csv_file(destination/"candidate_nodes.csv",candidate_nodes)
    csv_file(destination/"affected_peers.csv",others)
    output(destination/"metrics.json",row)
    return row


def run_regression(run, target):
    cluster=read(ROOT/"configs/cluster.json")
    checked=0
    checkout_differences=[]
    for rel,wanted in read(ARCHIVED/"evidence_hashes.json").items():
        if digest(ROOT/rel)!=wanted:
            assert not Path(rel).is_relative_to(ARCHIVED.relative_to(ROOT)),rel
            assert sha256(git("show",BASE+":"+Path(rel).as_posix())).hexdigest()==wanted,rel
            checkout_differences.append(rel)
        checked+=1
    report=[]
    blocked=False
    for trace in TRACES:
        for method in ("SIA-P","CAPRA-Fixed","CAPRA"):
            old=ARCHIVED/trace/method
            new=run/trace/method
            record=dict(trace=trace,method=method)
            report.append(record)
            try:
                record.update(regression(old,new))
                if record["status"]!="PASS":
                    blocked=True
                    continue
                a=audit(old,target/"archived"/trace/method,cluster,archived=True)
                b=audit(new,target/"corrected"/trace/method,cluster)
                for field in ("training_gpu_seconds","recovery_gpu_seconds","allocated_gpu_seconds","mean_jct","selected","makespan"):
                    assert a[field]==b[field],field
                record["gpu_seconds"]={k:b[k] for k in ("training_gpu_seconds","recovery_gpu_seconds","allocated_gpu_seconds")}
            except (AssertionError,KeyError,OSError,ValueError,TypeError) as e:
                record.update(status="ERROR",error=str(e))
                blocked=True
    target.mkdir(parents=True,exist_ok=True)
    output(target/"regression.json",dict(base=BASE,status="STOP" if blocked else "PASS",
                                        archived_files_verified=checked,
                                        verified_from_base_git=checkout_differences,cells=report))
    if blocked:
        raise SystemExit("Regression differs. Do not launch the formal matrix.")


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("regression_raw",type=Path)
    p.add_argument("output",type=Path)
    a=p.parse_args()
    run_regression(a.regression_raw,a.output)
