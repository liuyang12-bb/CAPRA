"""Isolated factor/selector controls for the frozen CAPRA v2 experiment."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import csv
from hashlib import sha256
from itertools import product
import json
import os
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
PRIOR = HERE.parent/"capra_v2_fkr_opportunity"
BASE = "18dc1173d88fe74e43125e67a3cccb7b0d7afbf7"
sys.path.insert(0, str(PRIOR))
from runtime import digest, edit, environment, materialize, TRACES
from metrics import csv_file, events, output, read

METHOD = {"P":"SIA-P", "F":"CAPRA-Fixed", "K":"CAPRA-K", "FK":"CAPRA-FK", "FKR":"CAPRA"}
PANELS = {"public":"S4", "cn":"S1", "cm":"S2"}
FACTORS = (0., .5, 1., 1.5, 2.)
HORIZONS = (60, 120, 180, 300, 600)
SEED = 0
WALL_LIMIT = {"E1":900, "E2":1200, "E3":3600, "E4":1800}


def prepare(root):
    materialize(root)
    capra = root/"src/capra"
    edit(capra/"placement.py", [
        ("import time\n","import time\nimport os\n"),
        ("HORIZON=180.0","HORIZON=float(os.environ.get('CAPRA_EVAL_WINDOW','180'))"),
        ("        else:\n            f=self.fixed();candidates=[f];selected=f",
         "        elif method=='CAPRA-K':\n            try:\n                selected=self.retained()\n                candidates=[selected]\n            except CandidateInfeasible as error:\n                selected=self.fixed()\n                candidates=[dict(label='K',feasible=False,reason=str(error)),selected]\n        else:\n            f=self.fixed();candidates=[f];selected=f"),
    ])
    edit(capra/"runner_v2.py", [
        ("    nodes=[Node(**n) for n in json.loads((ROOT/'configs/cluster.json').read_text())]",
         "    cluster=Path(os.environ.get('CAPRA_STUDY_CLUSTER', ROOT/'configs/cluster.json'))\n    scale=float(os.environ.get('CAPRA_COST_FACTOR','1'))\n    horizon=float(os.environ.get('CAPRA_EVAL_WINDOW','180'))\n    nodes=[Node(**n) for n in json.loads(cluster.read_text())]"),
        ("    costs=application_costs(jobs)", "    costs={app:{t:scale*v for t,v in costs.items()} for app,costs in application_costs(jobs).items()}"),
        ("costs=costs,horizon=180,","costs=costs,cost_factor=scale,horizon=horizon,cluster=str(cluster),"),
        ("cluster_sha256=sha(ROOT/'configs/cluster.json')","cluster_sha256=sha(cluster)"),
        ("'CAPRA-FK','CAPRA'],required=True","'CAPRA-FK','CAPRA-K','CAPRA'],required=True"),
    ])
    edit(capra/"execution.py", [
        ("            if job.current_cluster!=a.gpu_type:job.migrate(a.gpu_type,(a.gpus,))\n            elif tuple(job.placement)!=(a.gpus,):job.reallocate((a.gpus,))",
         "            if job.current_cluster!=a.gpu_type:\n                job.migrate(a.gpu_type,(a.gpus,));job.rescale_time=t['new_cost']\n            elif tuple(job.placement)!=(a.gpus,):\n                job.reallocate((a.gpus,));job.rescale_time=t['new_cost']"),
    ])
    edit(capra/"audit.py", [
        ("    assert sha(ROOT/'configs/cluster.json')==start['cluster_sha256']",
         "    cluster=Path(start.get('cluster', ROOT/'configs/cluster.json'))\n    assert sha(cluster)==start['cluster_sha256']"),
        ("json.loads((ROOT/'configs/cluster.json').read_text())","json.loads(cluster.read_text())"),
        ("e['old']['node']!=e['new']['node'] and e['cost']>0",
         "e['old']['node']!=e['new']['node'] and e['cost']>=0"),
        ("expected_rho=response.rho(s['application'],a['gpus'],a['cpu'],a['ram'])",
         "expected_rho=response.rho(s['application'],a['gpus'],round(a['cpu'],8),round(a['ram'],8))"),
    ])
    edit(capra/"audit_v2.py", [
        ("def score(alloc,current,locks,rem,apps,costs,seen):", "def score(alloc,current,locks,rem,apps,costs,seen,horizon=180):"),
        ("max(0,180-t['delay']),contribution=a['rho']*max(0,1-t['delay']/180)", "max(0,horizon-t['delay']),contribution=a['rho']*max(0,1-t['delay']/horizon)"),
        ("and start['horizon']==180","and start['horizon'] in (60,120,180,300,600)"),
        ("costs=app_costs();nodes={n['id']:n for n in json.loads((ROOT/'configs/cluster.json').read_text())}",
         "costs={k:v*start.get('cost_factor',1) for k,v in app_costs().items()};nodes={n['id']:n for n in json.loads(Path(start.get('cluster', ROOT/'configs/cluster.json')).read_text())}"),
        ("            assert labels=={'SIA-P':['P'],'CAPRA-Fixed':['F'],'CAPRA-FK':['F','K'],'CAPRA':['F','K','R']}[start['method']]",
         "            if start['method']=='CAPRA-K':\n                assert labels==(['K'] if candidates[0]['feasible'] else ['K','F'])\n            else:\n                assert labels=={'SIA-P':['P'],'CAPRA-Fixed':['F'],'CAPRA-FK':['F','K'],'CAPRA':['F','K','R']}[start['method']]"),
        ("s=score(a,current,locks,r['lock_remaining'],apps,costs,seen)", "s=score(a,current,locks,r['lock_remaining'],apps,costs,seen,start['horizon'])"),
        ("if start['method']!='SIA-P':","if start['method'] not in ('SIA-P','CAPRA-K'):"),
    ])


def cell(name, stage, trace, method, profile="public", factor=1., horizon=180, cluster="configs/cluster.json"):
    return dict(id=name, stage=stage, trace=trace, method=method, profile=profile,
                factor=factor,horizon=horizon,cluster=cluster,seed=SEED)


def attribution_plan():
    for (profile,panel),trace,(method,factor) in product(PANELS.items(),TRACES,
            (("P",1.),("F",1.),("K",1.),("FK",1.),("K",0.),("FK",0.))):
        key=f"{profile}.{trace}.{method}.m{factor:g}"
        spec=cell(key,"E1",f"data/{trace}.csv",method,profile,factor)
        if factor==1 and method in ("P","F","FK"):
            spec["archive"]=f"formal/{panel}/{trace}/{METHOD[method]}"
        yield spec


def sensitivity_plan():
    variants=[*(("cost",m,180) for m in FACTORS),*(("window",1.,h) for h in HORIZONS if h!=180)]
    for (sweep,factor,h),trace,method in product(variants,TRACES,("F","K","FK","FKR")):
        key=f"{trace}.{method}.m{factor:g}.h{h}"
        spec=cell(key,"E2",f"data/{trace}.csv",method,factor=factor,horizon=h)
        spec["sweep"]=sweep
        if factor==1 and h==180:
            if method=="K":
                spec["prior"]=f"public.{trace}.K.m1"
            else:
                spec["archive"]=f"formal/S4/{trace}/{METHOD[method]}"
        if factor==0 and method in ("K","FK"):
            spec["prior"]=f"public.{trace}.{method}.m0"
        if h!=180 and method in ("F","K"):
            spec["rescore_horizon"]=180
            if method=="F":
                spec["archive"]=f"formal/S4/{trace}/{METHOD[method]}"
            else:
                spec["prior"]=f"public.{trace}.K.m1"
        yield spec


def launch(runtime,root,spec):
    target=root/spec["id"]
    target.mkdir(parents=True,exist_ok=False)
    output(target/"spec.json",spec)
    path=target/"raw"
    if spec.get("archive"):
        finish=PRIOR/spec["archive"]
        result=measure(finish,spec)
        result["source"]="archived"
    elif spec.get("prior"):
        finish=root.parent/"E1"/spec["prior"]/"raw"
        result=measure(finish,spec)
        result["source"]="E1"
    else:
        print("START",spec["stage"],spec["id"],flush=True)
        env=dict(environment(runtime),CAPRA_COST_FACTOR=str(spec["factor"]),
                 CAPRA_EVAL_WINDOW=str(spec["horizon"]),
                 CAPRA_STUDY_CLUSTER=str(runtime/spec["cluster"]))
        command=[sys.executable,"-X","utf8","-B","-m","capra.runner_v2",
                 "--input",str(runtime/spec["trace"]),"--method",METHOD[spec["method"]],
                 "--responses",str(runtime/"data"/(spec["profile"]+".json")),
                 "--output",str(path),"--wall-limit",str(WALL_LIMIT[spec["stage"]])]
        with (target/"simulation.log").open("xb") as log:
            try:
                p=subprocess.run(command,cwd=runtime,env=env,stdout=log,stderr=subprocess.STDOUT,
                                 timeout=WALL_LIMIT[spec["stage"]]+60)
                code=p.returncode
            except subprocess.TimeoutExpired:
                code=None
        if code==0:
            result=measure(path,spec)
        else:
            result=dict(status="TIMEOUT" if code is None else "FAILED",
                        error=read(path/"failure.json")["error"] if (path/"failure.json").is_file() else None)
        result["source"]="fresh"
    if "rescore_horizon" in spec:
        rescore(finish,target/"round_phi.csv",spec["horizon"])
        result["source"]+="_exact_rescore"
    output(target/"result.json",dict(spec,**result))
    print("END",spec["stage"],spec["id"],result["status"],flush=True)
    return dict(spec,**result)


def measure(path,spec):
    from math import isclose
    summary=read(path/"summary.json")
    assert read(path/"v2_audit.json")["status"]=="PASS",path
    start=read(path/"start.json")
    assert start["method"]==METHOD[spec["method"]] and start["horizon"]==spec.get("rescore_horizon",spec["horizon"])
    assert start.get("cost_factor",1)==spec["factor"]
    for filename,sha in read(path/"output_hashes.json").items():
        assert digest(path/filename)==sha,(path,filename)
    totals=Counter()
    selected=Counter()
    variants=Counter()
    r_gains=[]
    for r in events(path):
        if r["plan"]:
            selected[r["selection"]["selected"]]+=1
        for c in r["selection"]["candidates"]:
            variants[c["label"]+("_ok" if c["feasible"] else "_fail")]+=1
        candidates={c["label"]:c for c in r["selection"]["candidates"] if c["feasible"]}
        if "F" in candidates and "R" in candidates:
            a,b=candidates["F"],candidates["R"]
            r_gains.append((sum(v["rho"] for v in b["allocations"].values())-sum(v["rho"] for v in a["allocations"].values()),
                            b["score"]["phi"]-a["score"]["phi"]))
        for e in r["executions"]:
            g=e["allocation"]["gpus"] if e["allocation"] else 0
            v=sum(s["seconds"]*g for s in e["segments"])
            rec=e["recovery"]*g
            reserved=(r["time"]+r["interval"]-e["start"])*g
            for key,val in (("used_gpu_seconds",v),("recovery_gpu_seconds",rec),("allocated_gpu_seconds",reserved)):
                assert isclose(e[key],val,abs_tol=1e-7),(path,r["round"],key)
            totals.update(training_gpu_seconds=v,recovery_gpu_seconds=rec,allocated_gpu_seconds=reserved)
    if spec["factor"]==0:
        assert totals["recovery_gpu_seconds"]==0
    fields=("status","completed","total","mean_jct","p50_jct","p95_jct","p99_jct","makespan",
            "mean_waiting","mean_training","mean_recovery","decision_median","decision_p95","decision_max")
    result={k:summary[k] for k in fields}
    result.update(totals,selected=selected,feasibility=variants,migrations=summary["transitions"].get("migration",0),
                  aux_updates=summary["transitions"].get("aux_update",0),lock_job_rounds=summary["independent_checks"].get("lock_checks",0),
                  r_raw_gain_rounds=sum(u>1e-8 for u,v in r_gains),r_positive_phi_rounds=sum(v>1e-8 for u,v in r_gains),
                  aggregate_job_equivalents_per_second=summary["completed"]/read(path/"termination.json")["simulated_seconds"],
                  events_sha256=digest(path/"events.jsonl.gz"))
    return result


def rescore(path,destination,horizon):
    """F-only and K-only have identical decisions at any H; evaluate their saved costs."""
    rows=[]
    for r in events(path):
        c=next(x for x in r["selection"]["candidates"] if x["label"]==r["selection"]["selected"])
        phi=lambda h:sum(j["rho"]*max(0,1-j["delay"]/h) for j in c["score"]["jobs"].values())
        assert abs(phi(r["selection"]["horizon"])-c["score"]["phi"])<1e-8
        rows.append(dict(round=r["round"],time=r["time"],chosen=c["label"],horizon=horizon,phi=phi(horizon)))
    csv_file(destination,rows)


def run_phase(runtime, results, manifest, stage, workers):
    specs=[s for s in read(manifest)["cells"] if s["stage"]==stage]
    folder=results/stage
    folder.mkdir(parents=True,exist_ok=False)
    with ThreadPoolExecutor(max_workers=workers) as pool:
        records=list(pool.map(lambda s:launch(runtime,folder,s),specs))
    output(folder/"summary.json",records)
    flat=[{k:v for k,v in r.items() if not isinstance(v,dict)} for r in records]
    keys=list(dict.fromkeys(k for r in flat for k in r))
    csv_file(folder/"summary.csv",[{k:r.get(k) for k in keys} for r in flat])
    failed=[r["id"] for r in records if r["status"]!="ALL_COMPLETE" or r["completed"]!=80]
    output(folder/"audit.json",dict(expected=len(specs),complete=len(specs)-len(failed),failed=failed))
    return int(bool(failed))


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("mode",choices=("prepare","run"))
    parser.add_argument("runtime",type=Path)
    parser.add_argument("--results",type=Path)
    parser.add_argument("--manifest",type=Path)
    parser.add_argument("--stage",choices=("E1","E2","E3","E4"))
    parser.add_argument("--workers",type=int,default=8)
    a=parser.parse_args()
    if a.mode=="prepare":
        prepare(a.runtime.resolve())
    else:
        sys.exit(run_phase(a.runtime.resolve(),a.results.resolve(),a.manifest,a.stage,a.workers))
