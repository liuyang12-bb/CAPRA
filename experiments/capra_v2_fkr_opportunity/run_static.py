"""Run fixed-contract examples against the original CAPRA v2 source from Git."""
import argparse
import csv
from dataclasses import asdict, replace
import gzip
from hashlib import sha256
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[2]
BASE = "0b87934ae558960921889b01d14502155fb0c41c"
PROFILE_REV = "81b1109ab1124feeac4e846003f4383b39143fc4"
TYPE = "dgx-ext"
SCENARIOS = {
    "S1": ("cn", [("cifar10",2),("cifar10",2),("bert",4),("deepspeech2",4)], [0,0,1,1], [0,1,0,1]),
    "S2": ("cm", [("deepspeech2",2),("deepspeech2",2),("cifar10",4),("bert",4)], [0,0,1,1], [0,1,0,1]),
    "S3": ("cm", [("cifar10",2),("cifar10",2),("deepspeech2",2),("deepspeech2",2),
                  ("bert",4),("bert",4)], [0,0,1,1,0,1], [0,1,0,1,0,1]),
}


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT)


def save(path, value):
    with path.open("x", encoding="utf8") as stream:
        json.dump(value, stream, indent=2, ensure_ascii=False, allow_nan=False)


def observed_contracts():
    options = {}
    for path in sorted((ROOT/"runs/capra_v2/CAPRA_V2_R1").glob("saturn-*/CAPRA/events.jsonl.gz")):
        with gzip.open(path, "rt", encoding="utf8") as stream:
            for line in stream:
                row = json.loads(line)
                for job,p in row["plan"].items():
                    if p["gpu_type"] == TYPE:
                        key = job.split("-")[0],p["gpus"]
                        options.setdefault(key, {}).setdefault(job, (p, str(path.relative_to(ROOT)), row["round"]))
    return options


def prepare(out):
    files = {"public": (BASE, "data/responses.json"),
             "cn": (PROFILE_REV, "data/scenarios_r1/responses_cn.json"),
             "cm": (PROFILE_REV, "data/scenarios_r1/responses_cm.json")}
    profiles = {}
    for name,(revision,path) in files.items():
        raw = git("show", revision+":"+path)
        (out/(name+".json")).write_bytes(raw)
        profiles[name] = dict(source=path, revision=revision, sha256=sha256(raw).hexdigest(),
                              kind="public_mapped_template" if name=="public" else "synthetic_sensitivity")
    save(out/"provenance.json", profiles)
    for case in ("S1","S2","S3","S4"):
        key = SCENARIOS[case][0] if case in SCENARIOS else "public"
        save(out/(case+".json"),dict(scenario=case, profile=key, provenance=profiles[key],
             workloads=["data/saturn-2-supported80.csv","data/saturn-6-supported80.csv"],
             cluster="configs/cluster.json", methods=["SIA-P","F","FK","FKR"], round_seconds=60,
             horizon_seconds=180, seed=0, static=SCENARIOS.get(case)))


def run(out):
    from capra.contracts import JobGpuPlan, Node, serialized
    from capra.identity import reference
    from capra.placement import Placement
    from capra.response_v2 import V2Responses
    from capra.tune import proportional
    prepare(out)
    options = observed_contracts()
    nodes = [Node(TYPE+":"+str(i),TYPE,8,24,500) for i in range(2)]
    node_map = {n.id:n for n in nodes}
    costs = json.loads(git("show",BASE+":runs/capra_v2/CAPRA_V2_R1/saturn-2-supported80/CAPRA/start.json"))["costs"]
    records, flat = [], []
    for case,(kind,roles,ref_hosts,alt_hosts) in SCENARIOS.items():
        response = V2Responses(out/(kind+".json"))
        contract, apps, source, alternative = {}, {}, {}, {}
        for role,i,k in zip(roles,ref_hosts,alt_hosts):
            job = min(options[role].keys()-contract.keys())
            value,path,r = options[role][job]
            contract[job] = replace(JobGpuPlan(**value), node=nodes[i].id)
            source[job] = dict(archive=path, round=r, contract=value)
            apps[job] = role[0]
            alternative[job] = nodes[k].id
        prop = {j:proportional(p,node_map[p.node],response,apps[j]) for j,p in contract.items()}
        for state,current in (("cold",{}),("running_on_F",prop)):
            plan,_ = reference(contract,nodes,current,{},{},apps,costs,set(current),response)
            placer = Placement(plan,nodes,apps,response,current,{},{},costs,set(current))
            _,selection = placer.select("CAPRA")
            witness_alloc,meta = placer.allocator.layout(alternative)
            witness = placer.finish("specified_layout",witness_alloc,meta)
            witness["allocations"] = serialized(witness_alloc)
            candidates = selection["candidates"]+[witness]
            record = dict(scenario=case,state=state, selected=selection["selected"],contract=serialized(plan),
                          previous=serialized(current),proportional=serialized(prop),workload_witness=source,
                          capacity=[asdict(n) for n in nodes], candidates=candidates)
            records.append(record)
            for c in candidates:
                if not c["feasible"]:
                    continue
                for job,a in c["allocations"].items():
                    node = a["node"]
                    on_node = [v for v in c["allocations"].values() if v["node"]==node]
                    flat.append(dict(scenario=case,state=state,candidate=c["label"],job=job,app=apps[job],
                        **a,delta_cpu=a["cpu"]-prop[job].cpu,delta_ram=a["ram"]-prop[job].ram,
                        delta_rho=a["rho"]-prop[job].rho,node_sum_rho=sum(v["rho"] for v in on_node),
                        delay=c["score"]["jobs"][job]["delay"],phi=c["score"]["phi"]))
    save(out/"fixtures.json",records)
    with (out/"node_quotas.csv").open("x",encoding="utf8",newline="") as stream:
        writer=csv.DictWriter(stream,fieldnames=flat[0])
        writer.writeheader()
        writer.writerows(flat)
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig,axes=plt.subplots(1,3,figsize=(9,3.3),sharey=True)
    for ax,record in zip(axes,[r for r in records if r["state"]=="running_on_F"]):
        feasible=[c for c in record["candidates"] if c["feasible"]]
        x=list(range(len(feasible)))
        ax.bar([v-.18 for v in x],[sum(a["rho"] for a in c["allocations"].values()) for c in feasible],width=.36,label="Sum of rates")
        ax.bar([v+.18 for v in x],[c["score"]["phi"] for c in feasible],width=.36,label="Recovery-adjusted")
        ax.set_xticks(x,["Witness" if c["label"]=="specified_layout" else c["label"] for c in feasible])
        ax.set_title(record["scenario"])
    axes[0].set_ylabel("Normalized progress score")
    axes[-1].legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(out/"static_scores.png",dpi=180)
    plt.close(fig)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--output",type=Path,required=True)
    out=parser.parse_args().output
    out.mkdir(parents=True,exist_ok=False)
    with tempfile.TemporaryDirectory() as tmp:
        with ZipFile(io.BytesIO(git("archive","--format=zip",BASE,"src/capra"))) as archive:
            archive.extractall(tmp)
        sys.path.insert(0,str(Path(tmp)/"src"))
        run(out)
