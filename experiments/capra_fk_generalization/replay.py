"""Evaluate treatment placements on the same archived Sia contracts and physical state."""
import argparse
from collections import Counter
from dataclasses import asdict
import gzip
import json
from math import isclose
from pathlib import Path
import sys

from harness import METHOD, PANELS, PRIOR, TRACES, digest, environment, events, output, read


def run(runtime, destination):
    sys.path.insert(0,str(runtime/"src"))
    from capra.contracts import Allocation, JobGpuPlan, Node, validate
    from capra.identity import reference
    from capra.placement import Placement
    from capra.response_v2 import V2Responses
    cluster=[Node(**n) for n in read(runtime/"configs/cluster.json")]
    reports=[]
    destination.mkdir(parents=True,exist_ok=False)
    for profile,panel in PANELS.items():
        response=V2Responses(runtime/"data"/(profile+".json"))
        for trace in TRACES:
            old=PRIOR/"formal"/panel/trace/"SIA-P"
            for filename,expected in read(old/"output_hashes.json").items():
                assert digest(old/filename)==expected
            costs=read(old/"start.json")["costs"]
            total={}
            count=0
            with gzip.open(destination/(profile+"."+trace+".jsonl.gz"),"wt",encoding="utf8") as stream:
                for r in events(old):
                    if not r["plan"]:
                        continue
                    raw={j:JobGpuPlan(**a) for j,a in r["lock_repaired_gpu_plan"].items()}
                    key=lambda plan:{j:(p.gpu_type,p.gpus,p.nodes,p.atomic_bsz,p.accum_steps) for j,p in plan.items()}
                    prior={j:Allocation(**a) for j,a in r["current"].items()}
                    locks={j:Allocation(**a) for j,a in r["locks"].items()}
                    remaining=r["lock_remaining"]
                    apps={j:j.split("-")[0] for j in set(raw)|set(prior)}
                    started=set(r["started"])
                    candidates={}
                    count+=1
                    for scale,methods in ((1,("P","F","K","FK")),(0,("K","FK"))):
                        charged={a:{t:v*scale for t,v in row.items()} for a,row in costs.items()}
                        plan,_=reference(raw,cluster,prior,locks,remaining,apps,charged,started,response)
                        assert key(plan)==key(raw),r["round"]
                        for m in methods:
                            placer=Placement(plan,cluster,apps,response,prior,locks,remaining,charged,started)
                            allocations,decision=placer.select(METHOD[m])
                            validate(plan,allocations,cluster,locks)
                            winner=next(c for c in decision["candidates"] if c["label"]==decision["selected"])
                            if m=="P":
                                assert winner["allocations"]==r["allocations"]
                                assert isclose(decision["phi"],r["selection"]["phi"],abs_tol=1e-9)
                            method=f"{m}.m{scale}"
                            counts=total.setdefault(method,Counter())
                            scores=winner["score"]["jobs"]
                            measured=sum(a.rho*max(0,60-scores[j]["delay"]) for j,a in allocations.items())
                            counts.update(phi=decision["phi"], raw_rho=sum(a.rho for a in allocations.values()),
                                          productive_reference_seconds=measured,
                                          accounted_delay=winner["score"]["total_delay"],
                                          migration=sum(p["kind"]=="migration" for p in scores.values()),
                                          recovery_gpu_seconds=sum(allocations[j].gpus*min(60,p["delay"]) for j,p in scores.items()))
                            counts["selected_"+winner["label"]]+=1
                            candidates[method]=dict(allocations=winner["allocations"],chosen=winner["label"],phi=decision["phi"],
                                                   productive_reference_seconds=measured,transitions=scores)
                    line=dict(round=r["round"],time=r["time"],contract=r["lock_repaired_gpu_plan"],locks=r["locks"],
                              old=r["current"],remaining=remaining,candidates=candidates)
                    stream.write(json.dumps(line,ensure_ascii=False,allow_nan=False)+"\n")
            reports.append(dict(profile=profile,trace=trace,rounds=count,source=digest(old/"events.jsonl.gz"),totals=total))
            print(profile,trace,count,flush=True)
    output(destination/"summary.json",reports)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("runtime",type=Path)
    p.add_argument("output",type=Path)
    args=p.parse_args()
    run(args.runtime.resolve(),args.output)
