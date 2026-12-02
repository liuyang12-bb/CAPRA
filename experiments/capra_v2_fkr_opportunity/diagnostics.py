"""Static single-node quota checks and retrospective S4 diagnostics on sealed FKR runs."""
import argparse
from collections import Counter
import csv
import gzip
import io
import json
import sys
import tempfile
from pathlib import Path
from zipfile import ZipFile
from run_static import BASE, ROOT, TYPE, git, save


def node_examples(folder, static):
    from capra.contracts import JobGpuPlan, Node, serialized
    from capra.node_allocator import NodeAllocator
    from capra.response_v2 import V2Responses
    source = next(r for r in json.loads((static/"fixtures.json").read_bytes())
                  if r["scenario"]=="S3" and r["state"]=="running_on_F")
    specs = {}
    for key,val in source["contract"].items():
        specs.setdefault(key.split("-")[0], dict(val,node=TYPE+":0"))
    response = V2Responses(static/"cm.json")
    host = Node(TYPE+":0", TYPE, 8, 24, 500)
    rows = {}
    for label,apps in (("C+N",["cifar10","bert"]),("M+N",["deepspeech2","bert"]),
                       ("C+M+N",["cifar10","deepspeech2","bert"])):
        jobs = {specs[a]["name"]:a for a in apps}
        plan = {k:JobGpuPlan(**specs[a]) for k,a in jobs.items()}
        allocator = NodeAllocator(plan,[host],jobs,response,{}, {})
        before = allocator.baseline(host,list(jobs))
        after,_ = allocator.solve(host.id,list(jobs))
        rows[label] = dict(capacity=vars(host),proportional=serialized(before),optimized=serialized(after),
                           sum_rho=sum(a.rho for a in after.values()),
                           proportional_sum_rho=sum(a.rho for a in before.values()))
    save(folder/"S3_node_examples.json",rows)


def retrospective(folder):
    counts = Counter()
    examples = {}
    with (folder/"S4_old_trajectory.csv").open("x",newline="",encoding="utf8") as dest:
        writer = None
        for path in sorted((ROOT/"runs/capra_v2/CAPRA_V2_R1").glob("saturn-*/CAPRA/events.jsonl.gz")):
            terminal = {}
            with gzip.open(path,"rt",encoding="utf8") as stream:
                for line in stream:
                    for e in json.loads(line)["executions"]:
                        if e["completion_time"] is not None:
                            terminal[e["job"]] = e["end"],e["progress_after"]
            with gzip.open(path,"rt",encoding="utf8") as stream:
                for line in stream:
                    r = json.loads(line)
                    candidate = {c["label"]:c for c in r["selection"]["candidates"] if c["feasible"]}
                    if not r["plan"] or "R" not in candidate:
                        continue
                    f, alt = candidate["F"], candidate["R"]
                    gain = sum(a["rho"] for a in alt["allocations"].values())-sum(a["rho"] for a in f["allocations"].values())
                    net = alt["score"]["phi"]-f["score"]["phi"]
                    for c in candidate.values():
                        assert all(c["allocations"][k]==v for k,v in r["locks"].items())
                    for e in r["executions"]:
                        j = e["job"]
                        if j not in r["plan"]:
                            continue
                        end,final_progress = terminal[j]
                        left = end-r["time"]
                        stage = "near" if left<=60 else "middle" if left<=180 else "long"
                        own_f,own_r = f["score"]["jobs"][j],alt["score"]["jobs"][j]
                        category = "locked" if j in r["locks"] else "additional_move" if own_r["kind"]=="migration" and own_r["delay"]>own_f["delay"] else "other"
                        row = dict(trace=path.parts[-3],round=r["round"],job=j,state=stage,
                                   realized_seconds_to_finish=left,progress=e["progress_before"],
                                   realized_remaining_work=final_progress-e["progress_before"],role=category,
                                   round_lock_count=len(r["locks"]),F_delay=own_f["delay"],R_delay=own_r["delay"],
                                   F_node=f["allocations"][j]["node"],R_node=alt["allocations"][j]["node"],
                                   F_rho=own_f["rho"],R_rho=own_r["rho"],R_minus_F_sum_rho=gain,
                                   R_minus_F_phi=net,winner=r["selection"]["selected"])
                        if writer is None:
                            writer=csv.DictWriter(dest,fieldnames=row)
                            writer.writeheader()
                        writer.writerow(row)
                        counts[stage+"/"+category] += 1
                        if gain>1e-8 and category=="additional_move":
                            examples.setdefault("R_net_positive" if net>1e-8 else "R_net_nonpositive",row)
                        if category=="locked" and r["selection"]["selected"]=="R":
                            examples.setdefault("R_wins_with_lock",row)
    save(folder/"S4_summary.json",dict(scope="Archived original FKR only; offline realized remaining life",
                                     job_round_counts=counts,examples=examples))


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--static",type=Path,required=True)
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args()
    args.output.mkdir(parents=True,exist_ok=False)
    with tempfile.TemporaryDirectory() as tmp:
        with ZipFile(io.BytesIO(git("archive","--format=zip",BASE,"src/capra"))) as archive:
            archive.extractall(tmp)
        sys.path.insert(0,str(Path(tmp)/"src"))
        node_examples(args.output,args.static)
    retrospective(args.output)
