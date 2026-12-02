"""Enumerate placements and solve a finite CPU/RAM multiple-choice problem."""
import argparse
from dataclasses import asdict, replace
from itertools import product
from math import ceil, isclose
from pathlib import Path
import sys

from harness import PRIOR, output, read


def fixtures():
    old=read(PRIOR/"static/fixtures.json")
    for row in old:
        if row["state"]=="running_on_F":
            yield row["scenario"],row,"cn" if row["scenario"]=="S1" else "cm"
    six=next(r for r in old if r["scenario"]=="S3" and r["state"]=="running_on_F")
    names=list(six["contract"])
    opt_old=six["previous"]
    # One 1-GPU slot in each newer layout replaces 2 GPU of the original contract.
    # These are independently constructed single-node contracts, not changed workloads.
    for n in (5,7,8):
        template={**six,"contract":dict(six["contract"]),"previous":dict(opt_old),"workload_witness":dict(six["workload_witness"])}
        if n==5:
            del template["contract"][names[1]]
            del template["previous"][names[1]]
        else:
            for i,j in enumerate([name for name in names if six["contract"][name]["gpus"]>2]):
                p=template["contract"][j]
                template["contract"][j]=dict(p,gpus=2)
                del template["previous"][j]
            c=next(p for p in template["contract"].values() if p["name"].startswith("cifar10"))
            for i in range(n-6):
                host=f"dgx-ext:{i}"
                j=f"cifar10-fixture-{i}"
                template["contract"][j]=dict(c,name=j,gpus=1,node=host)
        yield f"constructed_{n}",template,"cm"


def run(runtime,out,family):
    import numpy as np
    from scipy.optimize import Bounds, LinearConstraint, milp
    sys.path.insert(0,str(runtime/"src"))
    from capra.contracts import Allocation, JobGpuPlan, Node, validate
    from capra.costs import evaluate,transition
    from capra.identity import reference
    from capra.placement import Placement
    from capra.response_v2 import V2Responses

    results=[]
    app_cost=read(PRIOR/"formal/S4/saturn-2-supported80/SIA-P/start.json")["costs"]
    for name,fixture,profile in fixtures():
        if family=="public":
            profile="public"
        nodes=[Node(**n) for n in fixture["capacity"]]
        host={n.id:n for n in nodes}
        plan={j:JobGpuPlan(**p) for j,p in fixture["contract"].items()}
        apps={j:j.split("-")[0] for j in plan}
        resp=V2Responses(runtime/"data"/(profile+".json"))
        previous={j:Allocation(**dict(a,rho=resp.rho(apps[j],a["gpus"],a["cpu"],a["ram"])))
                  for j,a in fixture["previous"].items() if j in plan}
        states=[("unlocked",{})]
        held=next(iter(previous),None)
        if held:
            states.append(("one_lock",{held:previous[held]}))
        for state,locks in states:
            remaining={j:20. for j in locks}
            started=set(previous)
            fixed_plan,_=reference(plan,nodes,previous,locks,remaining,apps,app_cost,started,resp)
            placer=lambda:Placement(fixed_plan,nodes,apps,resp,previous,locks,remaining,app_cost,started)
            _,fk=placer().select("CAPRA-FK")
            _,full=placer().select("CAPRA")
            extra={j:set() for j in plan}
            for c in full["candidates"]:
                if c["feasible"]:
                    for j,a in c["allocations"].items():
                        extra[j].add((a["cpu"],a["ram"]))
            names=sorted(plan)
            def options(j,n):
                g=plan[j].gpus
                if j in locks:
                    return [locks[j]]
                cpu=set(range(ceil(resp.ca[0]*g),int(n.cpu)+1))|{float(x)*g for x in resp.ca}|{n.cpu*g/n.gpus}
                ram={float(x)*g for x in resp.ma}|{n.ram*g/n.gpus}
                pairs=set(product(cpu,ram))|extra[j]
                pairs=sorted((c,m) for c,m in pairs if resp.legal(g,c,m,n))
                floor=resp.rho(apps[j],g,n.cpu*g/n.gpus,n.ram*g/n.gpus)
                return [Allocation(n.id,n.gpu_type,g,c,m,rho) for (c,m),rho in zip(pairs,resp.rhos(apps[j],g,pairs))
                        if rho>=floor-1e-9]
            menu={(j,n.id):options(j,n) for j in names for n in nodes}
            best_score=-1.
            best=None
            legal=optimal=infeasible=0
            cache={}

            def node_opt(n,jobs):
                key=n.id,jobs
                if key in cache:
                    return cache[key]
                if not jobs:
                    return {},0.
                choices=[(j,a) for j in jobs for a in menu[j,n.id]]
                matrix=np.array([[int(k==j) for k,a in choices] for j in jobs]+
                                [[a.cpu for j,a in choices],[a.ram for j,a in choices]])
                coeff=np.asarray([a.rho*max(0,1-transition(j,a,previous,locks,remaining,apps,app_cost,started)["delay"]/180)
                                  for j,a in choices])
                solver=milp(-coeff,integrality=np.ones(len(choices)),bounds=Bounds(0,1),
                            constraints=LinearConstraint(matrix,[1]*len(jobs)+[0,0],[1]*len(jobs)+[n.cpu,n.ram]),
                            options={"mip_rel_gap":0.0})
                assert solver.status in (0,2),(name,state,solver.message)
                if solver.status==2:
                    result=None
                else:
                    result={j:a for (j,a),x in zip(choices,solver.x) if x>0.5},-float(solver.fun)
                cache[key]=result
                return result

            for layout in product(host,repeat=len(names)):
                assigned=dict(zip(names,layout))
                if any(assigned[j]!=a.node for j,a in locks.items()):
                    continue
                groups={nid:tuple(j for j in names if assigned[j]==nid) for nid in host}
                if any(sum(plan[j].gpus for j in js)>host[nid].gpus for nid,js in groups.items()):
                    continue
                legal+=1
                solutions=[node_opt(host[nid],js) for nid,js in groups.items()]
                if any(x is None for x in solutions):
                    infeasible+=1
                    continue
                optimal+=1
                combined={j:a for allocations,s in solutions for j,a in allocations.items()}
                validate(fixed_plan,combined,nodes,locks)
                score=evaluate(combined,previous,locks,remaining,apps,app_cost,started,180)["phi"]
                assert isclose(score,sum(s for _,s in solutions),abs_tol=1e-7)
                if score>best_score:
                    best_score=score
                    best=combined
            assert best_score>0 and best_score+1e-7>=max(fk["phi"],full["phi"])
            results.append(dict(case=name,state=state,profile=profile,jobs=len(names),gpu_legal=legal,
                                quota_feasible=optimal,quota_infeasible=infeasible,oracle_phi=best_score,
                                phi_fk=fk["phi"],phi_fkr=full["phi"],fk=fk["selected"],fkr=full["selected"],
                                gap_fk=max(0.,1-fk["phi"]/best_score),gap_fkr=max(0.,1-full["phi"]/best_score),
                                allocations={j:asdict(a) for j,a in best.items()},
                                locks={j:asdict(a) for j,a in locks.items()},
                                previous={j:asdict(a) for j,a in previous.items()},
                                contract={j:asdict(p) for j,p in fixed_plan.items()},candidates=full["candidates"]))
            print(name,state,best_score,fk["phi"],full["phi"],flush=True)
    output(out,results)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("runtime",type=Path)
    p.add_argument("output",type=Path)
    p.add_argument("--family",choices=("synthetic","public"),default="synthetic")
    a=p.parse_args()
    run(a.runtime.resolve(),a.output,a.family)
