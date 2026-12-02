"""Build fixed Mixed-64 topology and trace inputs without observing CAPRA runs."""
import argparse
from collections import Counter, defaultdict
from contextlib import redirect_stdout
import csv
from itertools import pairwise
import json
from pathlib import Path

import numpy as np

from capra.costs import application_costs
from capra.gpu_stage import GpuStage
from capra.identity_multi import reference_multi
from capra.resource_reference import ReferenceResponses
from capra.runner_fk_ra import load_cluster, make_job
from capra.runner_v2 import sha
from capra.tune import proportional
from capra.upstream import ROOT

HERE = Path(__file__).resolve().parent
INPUTS = HERE / "inputs"
APPS = ("cifar10", "deepspeech2", "imagenet", "bert")
PILOT = 6400
SEEDS = tuple(range(6401, 6411))
LEVELS = (85, 70, 100)
PROFILE_REVISION = "1bb2bed6edc9c5f953d0b7f0a40e4fdad053489c"


def write(path, payload):
    with path.open("x", encoding="utf8") as dest:
        json.dump(payload, dest, ensure_ascii=False, indent=2, allow_nan=False)
        dest.write("\n")


def table(path, rows):
    with path.open("x", encoding="utf8", newline="") as dest:
        out = csv.DictWriter(dest, fieldnames=list(rows[0]))
        out.writeheader()
        out.writerows(rows)


def read_csv(path):
    with path.open(encoding="utf8", newline="") as src:
        return list(csv.DictReader(src))


def topology():
    INPUTS.mkdir(parents=True, exist_ok=True)
    old = json.loads((ROOT / "configs/cluster.json").read_bytes())
    basis = {node["gpu_type"]: node for node in old}
    population = {"aws": 4, "dgx-ext": 3, "rtx": 3}
    ref = ReferenceResponses(ROOT / "data/responses.json")
    for level in LEVELS:
        classes, nodes = {}, []
        for typ, count in population.items():
            base = basis[typ]
            group = []
            for i, (c, m) in enumerate(zip((1.25, .75, 1., 1.), (.75, 1.25, 1., 1.))):
                if i == count:
                    break
                nid = f"{typ}:{i}"
                row = dict(id=nid, gpu_type=typ, gpus=base["gpus"],
                           cpu=round(base["cpu"] * c * level / 100, 8),
                           ram=round(base["ram"] * m * level / 100, 8))
                group.append(row)
                classes[nid] = ("CPU-rich", "RAM-rich", "Balanced", "Balanced")[i]
            for f in ("cpu", "ram"):
                assert abs(sum(n[f] for n in group) - base[f] * count * level / 100) < 1e-8
            nodes.extend(group)
        assert len(nodes) == 10 and sum(n["gpus"] for n in nodes) == 64
        write(INPUTS / f"cluster-{level}.json", dict(kind="synthetic_cluster_topology",
              percentage=level, classes=classes, nodes=nodes))
        loaded, _ = load_cluster(INPUTS / f"cluster-{level}.json")
        for node in loaded:
            for g in (1, 2, 4, 8):
                if g <= node.gpus:
                    assert ref.legal(g, node.cpu * g / node.gpus, node.ram * g / node.gpus, node)


def source_pool():
    origins = sorted((ROOT / "third_party/sia/sia-simulator/workloads/saturn").glob("workload-*.csv"))
    prior = HERE.parent / "capra_fk_generalization/inputs"
    donors = read_csv(prior / "W4_donors.csv")
    provenance = json.loads((ROOT / "data/provenance.json").read_bytes())["workloads"]
    supported = {Path(w["input"].replace("\\", "/")).stem: Path(w["source"].replace("\\", "/")).name
                 for w in provenance}
    used_in_w4 = {(supported.get(row["source"], row["source"]), row["source_job"]) for row in donors}
    groups, gaps = defaultdict(list), []
    for source in origins:
        rows = read_csv(source)
        times = sorted(float(r["time"]) for r in rows)
        gaps.extend(b - a for a,b in pairwise(times))
        for index,row in enumerate(rows, 2):
            if row["application"] not in APPS:
                continue
            assert int(row["num_replicas"]) > 0 and int(row["batch_size"]) > 0
            groups[row["application"]].append(dict(row, origin=source.name, origin_line=index,
                w4_donor=(source.name, row["name"]) in used_in_w4))
    assert all(groups[a] for a in APPS) and gaps and min(gaps) >= 0
    return groups, np.array(gaps), {p.name: sha(p) for p in origins}


def draw(rng, groups, gaps):
    choices = []
    for app in APPS:
        pool = groups[app]
        preferred = [r for r in pool if r["w4_donor"]]
        remaining = [r for r in pool if not r["w4_donor"]]
        indices = rng.choice(len(remaining), min(250-len(preferred), len(remaining)), replace=False)
        use = preferred + [remaining[i] for i in indices]
        missing = 250-len(use)
        choices.extend(use)
        if missing:
            choices.extend(pool[i] for i in rng.integers(len(pool), size=missing))
    rng.shuffle(choices)
    # Use one observed interval from each empirical quantile stratum, with
    # independent draws and arrival order in every seed.
    ordered = np.sort(gaps)
    edges = np.linspace(0, len(ordered), 1000, dtype=int)
    intervals = np.array([rng.choice(ordered[a:b]) for a,b in pairwise(edges)])
    rng.shuffle(intervals)
    return choices, intervals


def service_probe(row, nodes, response):
    """Native Sia solo GPU choice followed by proportional-profile execution."""
    types = tuple(dict.fromkeys(n.gpu_type for n in nodes))
    job = make_job(dict(row, name="calibration", time=0.), types)
    stage = GpuStage(nodes, 60, uniform_costs=True)
    apps = {job.name: job.app_name}
    costs = application_costs([job])
    raw, log = stage.choose([job], 0., {}, {}, response)
    plan, _ = reference_multi(raw, nodes, {}, {}, {}, apps, costs, set(), response)
    chosen = plan[job.name]
    node = next(n for n in nodes if n.id == chosen.node)
    a = proportional(chosen, node, response, job.app_name)
    job.migrate(chosen.gpu_type, (chosen.gpus,))
    assert (job.atomic_bsz, job.accum_steps) == (chosen.atomic_bsz, chosen.accum_steps)
    job.capra_rho, job.capra_segments = a.rho, []
    initial_recovery = float(job.rescale_time)
    job.step(10**9)
    assert job.completion_time is not None
    assert abs(job.used_gpu_seconds - job.execution_time * chosen.gpus) < 1e-5
    return dict(gpu_type=chosen.gpu_type, gpus=chosen.gpus, atomic_bsz=chosen.atomic_bsz,
                accum_steps=chosen.accum_steps, rho=a.rho, training=job.execution_time,
                initial_recovery=initial_recovery, progress=float(job.progress),
                gpu_seconds=(job.execution_time+initial_recovery)*chosen.gpus,
                solver_status=log["solver_status"])


def workloads():
    groups, gaps, hashes = source_pool()
    nodes,_ = load_cluster(INPUTS / "cluster-85.json")
    response = ReferenceResponses(ROOT / "data/responses.json")
    samples = {seed: draw(np.random.default_rng(seed), groups, gaps) for seed in (PILOT, *SEEDS)}
    key = lambda row: (row["application"], row["num_replicas"], row["batch_size"])
    probes = {}
    for selected, _ in samples.values():
        for row in selected:
            probes.setdefault(key(row), row)
    measured = {}
    with (INPUTS / "calibration_solver.log").open("x", encoding="utf8") as log, redirect_stdout(log):
        for signature,row in sorted(probes.items()):
            measured[signature] = service_probe(row, nodes, response)
    raw_load = {seed: sum(measured[key(r)]["gpu_seconds"] for r in rows) / (64 * sum(gaps))
                for seed,(rows,gaps) in samples.items()}
    low = max(raw_load.values())/.85
    high = min(raw_load.values())/.75
    assert low <= high, ("ONE_SCALE_CANNOT_MEET_ALL_SEEDS", raw_load)
    scale = min(high, max(low, raw_load[PILOT]/.80))
    summary = {}
    for seed, (sample, raw_gaps) in samples.items():
        times = np.r_[0., np.cumsum(raw_gaps*scale)] + 60
        assert times[-1] > times[0] and len(times) == len(sample) == 1000
        rows, lineage = [], []
        distinct = Counter()
        for i,(row,arrival) in enumerate(zip(sample,times)):
            app = row["application"]
            name = f"{app}-{seed}-{i:04}"
            rows.append(dict(name=name, time=f"{arrival:.6f}", application=app,
                             num_replicas=row["num_replicas"], batch_size=row["batch_size"]))
            lineage.append(dict(job=name, file=row["origin"], line=row["origin_line"],
                 source_job=row["name"], source_time=row["time"], w4_donor=row["w4_donor"],
                 raw_arrival_gap=float(raw_gaps[i-1]) if i else None))
            distinct[(app,row["origin"],row["origin_line"])] += 1
        duplicates = {app: 250-sum(k[0] == app for k in distinct) for app in APPS}
        assert Counter(r["application"] for r in rows) == Counter(dict.fromkeys(APPS, 250))
        table(INPUTS / f"mixed-{seed}.csv", rows)
        table(INPUTS / f"mixed-{seed}-source.csv", lineage)
        summary[str(seed)] = dict(demand_gpu_seconds=sum(measured[key(r)]["gpu_seconds"] for r in sample),
            offered_gpu_load=raw_load[seed]/scale, arrival_span=float(times[-1]-times[0]),
            duplicate_by_app=duplicates, duplicate_fraction=sum(duplicates.values())/1000)
    payload = dict(synergy_revision=PROFILE_REVISION, responses_sha256=sha(ROOT/"data/responses.json"),
        source_sha256=hashes, donor_counts={a:len(groups[a]) for a in APPS}, pilot_seed=PILOT,
        seeds=SEEDS, arrival_gap_count=len(gaps), common_arrival_scale=scale, estimates=summary,
        arrival_sampling="one native gap per 999 equally spaced empirical ranks, shuffled independently",
        service_probe=[dict(application=s[0], gpu_request=int(s[1]), batch_size=int(s[2]), **r)
                       for s,r in sorted(measured.items())])
    write(INPUTS / "workload_manifest.json", payload)
    print(json.dumps({"arrival_scale": scale, "offered_load": {k:v["offered_gpu_load"]
          for k,v in summary.items()}, "donor_counts": payload["donor_counts"]}, ensure_ascii=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("stage", choices=("topology", "workload"))
    (topology if parser.parse_args().stage == "topology" else workloads)()
