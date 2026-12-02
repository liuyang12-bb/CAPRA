"""Build fixed public-profile workload and pressure designs before seeing outcomes."""
import argparse
from collections import Counter, defaultdict
import csv
from itertools import product
from pathlib import Path
import random

from harness import BASE, HERE, TRACES, cell, csv_file, digest, output, read

METHODS=("P","F","FK","FKR")
COHORT_SEEDS=(3101,3102,3103,3104,3105,3106,3107,3108,3109,3110)


def rows(path):
    with path.open(encoding="utf8",newline="") as stream:
        return list(csv.DictReader(stream))


def build(runtime, dest):
    import sys
    sys.path.insert(0,str(runtime/"src"))
    from capra.response_v2 import V2Responses

    public=runtime/"data/public.json"
    response=V2Responses(public)
    apps=sorted(response.tables)
    sensitivity={}
    targets={}
    for app in apps:
        base=response.rho(app,1,3,62.5)
        cplus=max(response.rho(app,1,c,62.5) for c in response.ca)-base
        mminus=base-response.rho(app,1,3,0.7*62.5)
        dimension="N" if max(cplus,mminus)<.05 else "C" if cplus>2*mminus else "M" if cplus<.05 else "D"
        c,m,rho=min(((float(c),float(m),response.rho(app,1,c,m))
                     for c,m in product(response.ca,response.ma)),key=lambda v:(-v[2],v[0]/3+v[1]/62.5,v[0],v[1]))
        targets[app]=c,m
        sensitivity[app]=dict(baseline=base,cpu_headroom=cplus,ram_loss_70=mminus,role=dimension,
                              role_definition="CPU dominant C, RAM oriented M, dual D, low N",
                              optimum_cpu=c,optimum_ram=m,optimum_rho=rho)
    by_role={x:tuple(a for a in apps if sensitivity[a]["role"]==x) for x in ("C","M","D","N")}
    assert all(len(a)==1 for a in by_role.values()),by_role
    natural=rows(runtime/"data"/(TRACES[0]+".csv"))
    pool=defaultdict(list)
    for trace in TRACES:
        for r in rows(runtime/"data"/(trace+".csv")):
            pool[r["application"]].append((trace,r))
    # ImageNet is absent from both supported80 cohorts. Copy actual upstream Saturn
    # requests and batches and let the frozen single-node Sia catalog choose legal GPU sizes.
    saturn=runtime/"third_party/sia/sia-simulator/workloads/saturn"
    for path in sorted(saturn.glob("workload-*.csv")):
        for r in rows(path):
            if r["application"]=="imagenet":
                pool["imagenet"].append((path.name,r))
    dest.mkdir(parents=True,exist_ok=False)
    tables={"W1":natural}
    selections={}
    for i,(name,counts) in enumerate((
            ("W2",{"C":76,"N":4}),("W3",{"M":64,"C":8,"N":8}),("W4",{"C":20,"M":20,"D":20,"N":20})),1):
        rng=random.Random(3010+i)
        roles=[role for role,n in counts.items() for _ in range(n)]
        rng.shuffle(roles)
        sources=[]
        chosen=[]
        for order,(template,role) in enumerate(zip(natural,roles)):
            app,=by_role[role]
            source,row=rng.choice(pool[app])
            j=f"{app}-{name}-{order:02}"
            chosen.append(dict(row,name=j,time=template["time"]))
            sources.append(dict(job=j,source=source,source_job=row["name"],role=role))
        tables[name]=chosen
        csv_file(dest/(name+"_donors.csv"),sources)
        selections[name]=dict(seed=3010+i,role_counts=counts,application_counts=Counter(r["application"] for r in chosen))
    for name,table in tables.items():
        assert len(table)==80
        csv_file(dest/(name+".csv"),table)
    originals=read(runtime/"configs/cluster.json")
    concerns={}
    e3=[]
    cases=[("P1",1.,1.),("P2-85",.85,1.),("P2-70",.7,1.),
           ("P3-85",1.,.85),("P3-70",1.,.7),("P4-85",.85,.85),("P4-70",.7,.7)]
    for name,table in tables.items():
        weights=Counter()
        for r in table:
            weights[r["application"]]+=min(8,int(r["num_replicas"]))
        c,m=[sum(weights[a]*targets[a][i] for a in weights)/sum(weights.values()) for i in range(2)]
        concerns[name]=dict(target_cpu_per_gpu=c,target_ram_per_gpu=m,weights=weights)
        for pressure,cf,mf in cases:
            cluster=[dict(n,cpu=round(c*cf*n["gpus"],8),ram=round(m*mf*n["gpus"],8)) for n in originals]
            assert all(response.legal(1,n["cpu"]/n["gpus"],n["ram"]/n["gpus"],
                type("Capacity",(),n)) for n in cluster),pressure
            fname=f"{name}.{pressure}.json"
            output(dest/fname,cluster)
            for method in METHODS:
                key=f"{name}.{pressure}.{method}"
                spec=cell(key,"E3",f"data/study/{name}.csv",method,cluster=f"data/study/{fname}")
                e3.append(dict(spec,workload=name,pressure=pressure,cpu_fraction=cf,ram_fraction=mf))
    for idx,seed in enumerate(COHORT_SEEDS,1):
        rng=random.Random(seed)
        # Remove job-to-time correlations while preserving exact original request tuples.
        template=sorted(natural,key=lambda r:float(r["time"]))
        times=[float(r["time"]) for r in template]
        gaps=[b-a for a,b in zip(times,times[1:])]
        times=[times[0]]
        for i in range(len(gaps)):
            times.append(times[-1]+rng.choice(gaps))
        rng.shuffle(template)
        cohort=[dict(row,time=str(t)) for row,t in zip(template,times)]
        assert Counter(tuple((k,v) for k,v in row.items() if k!="time") for row in cohort)==Counter(
                tuple((k,v) for k,v in row.items() if k!="time") for row in natural)
        csv_file(dest/(f"holdout-{idx:02}.csv"),cohort)
    e4=[dict(cell(f"holdout-{i:02}.{m}","E4",f"data/study/holdout-{i:02}.csv",m),trace_seed=seed)
        for i,seed in enumerate(COHORT_SEEDS,1) for m in METHODS]
    meta=dict(base=BASE,public_sha256=digest(public),classification=sensitivity,workloads=selections,
              demand=concerns,holdout_seeds=COHORT_SEEDS,
              aliases_at_100_percent={"P2":"P1","P3":"P1","P4":"P1"},
              files={p.name:digest(p) for p in sorted(dest.iterdir())},cells=e3+e4)
    output(HERE/"e3_e4_manifest.json",meta)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("runtime",type=Path)
    a=p.parse_args()
    r=a.runtime.resolve()
    build(r,HERE/"inputs")
