"""Compare policies on fixed original-W4 FK contracts and observed pre-decision states."""
import argparse
from collections import Counter, defaultdict
import csv
import gzip
import json

from capra.audit_fk_ra import _strict_extension_fits
from capra.contracts import Allocation, JobGpuPlan
from capra.placement_fk_ra import PlacementFKRA
from capra.resource_aware_placement import RAInfeasible
from capra.resource_reference import ReferenceResponses, ResourceReferences
from capra.runner_fk_ra import load_cluster
from capra.runner_v2 import dump

from matrix import HERE, INPUT, PRESSURES, ROOT, read, workload_rows


def metrics(alloc, score, rates):
    nodes = defaultdict(lambda: dict(rho=0., goodput=0., net_goodput=0.))
    for j, a in alloc.items():
        node = nodes[a["node"]]
        node["rho"] += a["rho"]
        node["goodput"] += rates[j] * a["rho"]
        node["net_goodput"] += rates[j] * score["jobs"][j]["contribution"]
    total = {key: sum(v[key] for v in nodes.values()) for key in ("rho", "goodput", "net_goodput")}
    return dict(**total, node_metrics=nodes, phi=score["phi"], delay=score["total_delay"],
                new_cost=score["total_new_cost"])


def evaluate_state(row, nodes, reservations, response, refs, apps, costs):
    raw_plan = row["plan"]
    plan = {k: JobGpuPlan(**p) for k, p in raw_plan.items()}
    current = {k: Allocation(**a) for k, a in row["current"].items()}
    locks = {k: Allocation(**a) for k, a in row["locks"].items()}
    seen = set(row["started"])
    raw_rates = row["placement_raw_rates"]

    def placer():
        return PlacementFKRA(plan, nodes, apps, response, current, locks, row["lock_remaining"],
                              costs, seen, refs, reservations, raw_rates)

    fk_selection = row.get("selection")
    if fk_selection is None:
        _, fk_selection = placer().select("CAPRA-FK")
    fk = next(x for x in fk_selection["candidates"] if x["label"] == fk_selection["selected"])
    result = {"FK": dict(status="FEASIBLE", candidate=fk, metrics=metrics(fk["allocations"], fk["score"], raw_rates))}
    for label, mode in (("RA-R1", "CAPRA-RA"), ("RA-R2", "CAPRA-RA-R2")):
        try:
            _, selection = placer().select(mode)
        except RAInfeasible as error:
            result[label] = dict(status=str(error), diagnostics=error.diagnostics)
        else:
            candidate, = selection["candidates"]
            result[label] = dict(status="FEASIBLE", candidate=candidate,
                                 metrics=metrics(candidate["allocations"], candidate["score"], raw_rates))
    return result, placer


def categories(row, pending, apps, arrivals, nodes, evaluated):
    selected = set()
    for j in pending:
        if j in row["current"]:
            selected.add("existing_gpu_change")
        elif j not in row["started"] and row["time"] - row["interval"] < arrivals[j] <= row["time"]:
            selected.add("new_" + apps[j])
    r1 = evaluated["RA-R1"].get("candidate", {}).get("ra", {})
    for decision in r1.get("jobs", []):
        options = [n for n in decision["candidates"] if n["legal"]]
        if len(options) > 1:
            selected.add("multiple_legal_nodes")
            for axis in range(2):
                before = [n["before"][axis] for n in options]
                if max(before) - min(before) >= .15:
                    selected.add("node_pressure_difference")
    fixed = {j: a["node"] for j, a in row["current"].items() if j in row["plan"] and j not in pending}
    gpu_locks = {j: dict(a, cpu=0., ram=0.) for j, a in row["locks"].items()}
    if not _strict_extension_fits(row["plan"], fixed, gpu_locks, nodes, lambda nid, gpus: (0., 0.)):
        selected.add("fixed_gpu_fragmentation")
    return selected


def terminal_fragmentation(pressure, nodes, reservations, response, refs, apps, costs):
    raw = HERE / "runs" / pressure / "original/RA-R2/raw"
    certificate = raw / "certificate.json"
    if not certificate.exists() or read(certificate)["gpu_only_extensible"]:
        return None
    row = read(raw / "uncommitted_decision.json")
    seen = set()
    with gzip.open(raw / "events.jsonl.gz", "rt", encoding="utf8") as stream:
        for event in map(json.loads, stream):
            seen.update(event["plan"])
    row["started"] = sorted(seen & (row["plan"].keys() | row["current"].keys()))
    evaluated, placer = evaluate_state(row, nodes, reservations, response, refs, apps, costs)
    _, fk_ra = placer().select("CAPRA-FK-RA")
    return dict(source="original RA-R2 uncommitted W4 decision", round=row["round"], time=row["time"],
                plan=row["plan"], current=row["current"], locks=row["locks"],
                lock_remaining=row["lock_remaining"], rates=row["placement_raw_rates"],
                certificate=read(certificate), results=evaluated, historical_fk_ra_mode=fk_ra)


def snapshot(row, pending, arrivals, evaluated):
    return dict(source="original FK W4 event", round=row["round"], time=row["time"], pending=pending,
                plan=row["plan"], current=row["current"], locks=row["locks"], lock_remaining=row["lock_remaining"],
                arrivals={j: arrivals[j] for j in pending}, rates=row["placement_raw_rates"], results=evaluated)


def run(pressure):
    raw = HERE / "runs" / pressure / "original/FK/raw"
    receipt = read(raw / "summary.json")
    assert receipt["audit"] == "PASS"
    start = read(raw / "start.json")
    trace = workload_rows(INPUT / "W4.csv")
    apps = {r["name"]: r["application"] for r in trace}
    arrivals = {r["name"]: float(r["time"]) for r in trace}
    nodes, reservations = load_cluster(ROOT / start["cluster"])
    nodes_by_id = {n.id: dict(gpu_type=n.gpu_type, gpus=n.gpus, cpu=n.cpu, ram=n.ram) for n in nodes}
    response = ReferenceResponses(ROOT / start["responses"])
    refs = ResourceReferences(response, nodes)
    raw_out = HERE / "same_state"
    raw_out.mkdir(exist_ok=True)
    records, examples, extremes, counts = [], {}, {}, Counter()
    with gzip.open(raw / "events.jsonl.gz", "rt", encoding="utf8") as stream:
        for row in map(json.loads, stream):
            pending = [j for j, p in row["plan"].items() if j not in row["current"] or
                       (p["gpu_type"], p["gpus"]) !=
                       (row["current"][j]["gpu_type"], row["current"][j]["gpus"])]
            if not pending:
                continue
            evaluated, placer = evaluate_state(row, nodes, reservations, response, refs, apps, start["costs"])
            flags = categories(row, pending, apps, arrivals, nodes_by_id, evaluated)
            counts.update(flags)
            flat = dict(round=row["round"], time=row["time"], pending=len(pending), tags="|".join(sorted(flags)))
            for name, item in evaluated.items():
                flat[name + "_status"] = item["status"]
                for key in ("rho", "goodput", "net_goodput", "phi", "delay", "new_cost"):
                    flat[f"{name}_{key}"] = item.get("metrics", {}).get(key)
            c1, c2 = (evaluated[name].get("candidate") for name in ("RA-R1", "RA-R2"))
            flat["changed_ra_nodes"] = (sum(c1["allocations"][j]["node"] != c2["allocations"][j]["node"]
                                            for j in row["plan"]) if c1 and c2 else None)
            records.append(flat)
            if c1 and c2:
                delta = flat["RA-R2_net_goodput"] - flat["RA-R1_net_goodput"]
                if delta > extremes.get("maximum_gain", {}).get("delta", 1e-9):
                    extremes["maximum_gain"] = dict(delta=delta, **snapshot(row, pending, arrivals, evaluated))
                if delta < extremes.get("maximum_loss", {}).get("delta", -1e-9):
                    extremes["maximum_loss"] = dict(delta=delta, **snapshot(row, pending, arrivals, evaluated))
            missing = flags - examples.keys()
            if missing:
                _, fk_ra = placer().select("CAPRA-FK-RA")
                example = dict(**snapshot(row, pending, arrivals, evaluated), historical_fk_ra_mode=fk_ra)
                for key in sorted(missing):
                    examples[key] = example
    with (raw_out / f"{pressure}.csv").open("w", encoding="utf8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=records[0])
        writer.writeheader()
        writer.writerows(records)
    expected = ("new_cifar10", "new_deepspeech2", "new_imagenet", "new_bert", "existing_gpu_change",
                "node_pressure_difference", "multiple_legal_nodes", "fixed_gpu_fragmentation")
    if "fixed_gpu_fragmentation" not in examples:
        extra = terminal_fragmentation(pressure, nodes, reservations, response, refs, apps, start["costs"])
        if extra is not None:
            examples["fixed_gpu_fragmentation"] = extra
    dump(raw_out / f"{pressure}.json", dict(source=f"runs/{pressure}/original/FK/raw/events.jsonl.gz",
         rounds=len(records), categories=counts, missing=[name for name in expected if name not in examples],
         representatives=examples, descriptive_net_goodput_extremes=extremes))
    print(pressure, len(records), dict(counts), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pressure", choices=PRESSURES)
    args = parser.parse_args()
    for case in (args.pressure,) if args.pressure else PRESSURES:
        run(case)
