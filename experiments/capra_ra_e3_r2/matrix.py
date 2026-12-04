"""Run the original W4 E3 pair first, then the five archived E4 arrival schedules."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import csv
import gzip
import json
from math import isclose
from pathlib import Path
import os
import subprocess
import sys

from capra.audit_fk_ra import _strict_extension_fits, audit
from capra.contracts import Allocation, JobGpuPlan, validate
from capra.runner_fk_ra import load_cluster
from capra.runner_v2 import dump, sha


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
ARCHIVE = "50e8da18b55be85b380b7fc6bbe07bb0b391dd48"
HISTORY = "experiments/capra_fk_generalization"
INPUT = ROOT / HISTORY / "inputs"
PRESSURES = ("P2-85", "P4-85")
METHODS = {"P": "SIA-P", "F": "CAPRA-F", "FK": "CAPRA-FK", "RA-R1": "CAPRA-RA",
           "RA-R2": "CAPRA-RA-R2"}
SEEDS = tuple(range(3101, 3106))
ROUND_LIMIT = 18000
WALL_LIMIT = 21600


def read(path):
    return json.loads(path.read_bytes())


def historical(relative):
    command = ["git", "-C", str(ROOT), "show", f"{ARCHIVE}:{HISTORY}/{relative}"]
    return subprocess.check_output(command)


def workload_rows(path):
    with path.open(encoding="utf8", newline="") as stream:
        return list(csv.DictReader(stream))


def freeze():
    traced = INPUT / "W4.csv"
    donors = INPUT / "W4_donors.csv"
    rows = workload_rows(traced)
    assert Counter(row["application"] for row in rows) == dict.fromkeys(
        ("cifar10", "deepspeech2", "imagenet", "bert"), 20)
    assert [row["name"] for row in rows] == [row["job"] for row in workload_rows(donors)]
    manifest = json.loads(historical("e3_e4_manifest.json"))
    assert tuple(manifest["holdout_seeds"][:5]) == SEEDS
    source = [traced, donors, *(INPUT / f"W4.{p}.json" for p in PRESSURES)]
    for path in source:
        assert path.read_bytes() == historical(f"inputs/{path.name}")
    out = HERE / "holdout_inputs"
    out.mkdir(exist_ok=True)
    for index, seed in enumerate(SEEDS, 1):
        old = INPUT / f"holdout-{index:02}.csv"
        assert old.read_bytes() == historical(f"inputs/{old.name}")
        times = sorted((row["time"] for row in workload_rows(old)), key=float)
        assert len(times) == len(rows)
        target = out / f"W4-{seed}.csv"
        with target.open("w", encoding="utf8", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=rows[0], lineterminator="\n")
            writer.writeheader()
            writer.writerows({**row, "time": time} for row, time in zip(rows, times))
        source.extend((old, target))
    source.append(ROOT / "data/responses.json")
    assert sha(source[-1]) == manifest["public_sha256"]
    for pressure in PRESSURES:
        nodes, reserved = load_cluster(INPUT / f"W4.{pressure}.json")
        assert len(nodes) == 6 and sum(n.gpus for n in nodes) == 40 and len(reserved) == 6
    vendor = ROOT / "third_party/sia/sia-simulator"
    code = [*sorted((ROOT / "src/capra").glob("*.py")), Path(__file__).resolve(),
            *(vendor / name for name in ("job.py", "sia.py", "applications.py"))]
    receipt = dict(base=ARCHIVE, pressures=PRESSURES, methods=METHODS, seed=0,
                   holdout_arrival_seeds=SEEDS, holdout_order="original W4 row order",
                   horizon=180, interval=60, round_limit=ROUND_LIMIT, wall_limit=WALL_LIMIT,
                   inputs={p.relative_to(ROOT).as_posix(): sha(p) for p in source},
                   code={p.relative_to(ROOT).as_posix(): sha(p) for p in code})
    stamp = HERE / "study_freeze.json"
    return stamp, json.loads(json.dumps(receipt))


def certify_prefix(raw):
    failure = read(raw / "failure.json")
    decision = read(raw / "uncommitted_decision.json")
    start = read(raw / "start.json")
    assert failure["error"].startswith("RAInfeasible(")
    assert start["method"] in ("CAPRA-RA", "CAPRA-RA-R2")
    plan, locks, current = (decision[field] for field in ("plan", "locks", "current"))
    nodes, _ = load_cluster(ROOT / start["cluster"])
    node_data = {n.id: dict(gpus=n.gpus, cpu=n.cpu, ram=n.ram, gpu_type=n.gpu_type) for n in nodes}
    validate({j: JobGpuPlan(**p) for j, p in plan.items()},
             {j: Allocation(**a) for j, a in decision["reference"]["after"].items()}, nodes,
             {j: Allocation(**a) for j, a in locks.items()})
    fixed = {j: a["node"] for j, a in current.items() if j in plan and
             (plan[j]["gpu_type"], plan[j]["gpus"]) == (a["gpu_type"], a["gpus"])}
    assert all(fixed[j] == a["node"] for j, a in locks.items())
    gpu_only = {j: dict(a, cpu=0., ram=0.) for j, a in locks.items()}
    feasible = _strict_extension_fits(plan, fixed, gpu_only, node_data, lambda nid, gpu: (0., 0.))
    free = {n.id: n.gpus - sum(plan[j]["gpus"] for j, nid in fixed.items() if nid == n.id) for n in nodes}
    pending = {j: dict(gpu_type=p["gpu_type"], gpus=p["gpus"]) for j, p in plan.items() if j not in fixed}
    with gzip.open(raw / "events.jsonl.gz", "rt", encoding="utf8") as stream:
        last = None
        for line in stream:
            last = json.loads(line)
    assert (last["round"]+1 if last else 0) == failure["rounds"] == decision["round"]
    if last:
        executions = {v["job"]: v for v in last["executions"]}
        assert current == {j: a for j, a in last["allocations"].items() if executions[j]["completion_time"] is None}
        assert decision["lock_remaining"] == {j: executions[j]["rescale_remaining"] for j in current
                                              if executions[j]["rescale_remaining"] > 1e-9}
    status = "RA_INFEASIBLE_FIXED_GPU" if not feasible else "RA_POLICY_INFEASIBLE_GPU_EXTENSIBLE"
    dump(raw / "certificate.json", dict(status=status, gpu_only_extensible=feasible, fixed=fixed,
         free_gpu_by_node=free, pending=pending, failure=failure["error"], round=decision["round"]))
    dump(raw / "termination.json", dict(status=status, rounds=failure["rounds"],
         wall_seconds=failure["wall"], completed=failure["completed"], total=failure["total"],
         simulated_seconds=decision["time"], peak_rss_bytes=None))
    files = ("events.jsonl.gz", "termination.json", "start.json", "failure.json",
             "uncommitted_decision.json", "certificate.json")
    dump(raw / "output_hashes.json", {name: sha(raw / name) for name in files})
    return audit(raw)


def case(pressure, seed, label, method):
    name = "original" if seed == 0 else f"holdout-{seed}"
    cell = HERE / "runs" / pressure / name / label
    raw = cell / "raw"
    receipt = cell / "result.json"
    if receipt.exists():
        return read(receipt)
    cell.mkdir(parents=True, exist_ok=False)
    trace = INPUT / "W4.csv" if seed == 0 else HERE / "holdout_inputs" / f"W4-{seed}.csv"
    cluster = INPUT / f"W4.{pressure}.json"
    env = dict(os.environ, PYTHONPATH=str(ROOT / "src"), PYTHONHASHSEED="0", PYTHONDONTWRITEBYTECODE="1",
               OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1", NUMEXPR_NUM_THREADS="1", MKL_NUM_THREADS="1")
    cmd = [sys.executable, "-X", "utf8", "-B", "-m", "capra.runner_fk_ra", "--input", str(trace),
           "--cluster", str(cluster), "--method", method, "--output", str(raw),
           "--max-rounds", str(ROUND_LIMIT), "--wall-limit", str(WALL_LIMIT), "--seed", "0"]
    if label == "FK" and seed == 0:
        cmd.append("--capture-placement-rates")
    print("START", pressure, name, label, flush=True)
    with (cell / "simulation.log").open("xb") as log:
        proc = subprocess.run(cmd, env=env, cwd=ROOT, stdout=log, stderr=subprocess.STDOUT)
    if proc.returncode == 0:
        result = read(raw / "summary.json")
    elif (raw / "failure.json").is_file() and read(raw / "failure.json")["error"].startswith("RAInfeasible("):
        result = certify_prefix(raw)
    else:
        raise RuntimeError(f"Unexpected runner failure at {cell}")
    result.update(pressure=pressure, trace_seed=seed, label=label)
    dump(receipt, result)
    print("END", pressure, name, label, result["status"], result["completed"], flush=True)
    return result


def regression(pressure, records):
    evidence = {}
    for row in records:
        label = row["label"]
        if label not in ("P", "F", "FK"):
            continue
        archived = f"resumed_runs/E3/W4.{pressure}.{label}/raw"
        start = json.loads(historical(f"{archived}/start.json"))
        expected = json.loads(historical(f"{archived}/summary.json"))
        observed = read(HERE / "runs" / pressure / "original" / label / "raw/start.json")
        for name in ("horizon", "interval", "input_sha256", "cluster_sha256", "responses_sha256", "costs"):
            assert observed[name] == start[name], (name, pressure, label)
        values = dict(mean_jct=row["jct"]["mean"], p95_jct=row["jct"]["p95"], p99_jct=row["jct"]["p99"],
                      makespan=row["makespan"], rounds=row["rounds"], completed=row["completed"],
                      migration=row["counters"].get("transition_migration", 0))
        historical_values = {**expected, "migration": expected["transitions"].get("migration", 0)}
        deviations = {key: actual-historical_values[key] for key, actual in values.items()}
        evidence[label] = dict(status=row["status"], observed=values, deviations=deviations, historical=expected)
    dump(HERE / "runs" / pressure / "historical_comparison.json", evidence)
    for label, record in evidence.items():
        assert record["status"] == "ALL_COMPLETE" and all(isclose(x, 0., abs_tol=1e-6)
               for x in record["deviations"].values()), (pressure, label, record["deviations"])


def main(workers, original_only):
    stamp, manifest = freeze()
    if stamp.exists():
        assert read(stamp) == manifest
    else:
        dump(stamp, manifest)
    for pressure in PRESSURES:
        with ThreadPoolExecutor(max_workers=workers) as pool:
            tasks = [pool.submit(case, pressure, 0, label, method) for label, method in METHODS.items()]
            regression(pressure, [task.result() for task in tasks])
    if not original_only:
        for seed in SEEDS:
            for pressure in PRESSURES:
                with ThreadPoolExecutor(max_workers=workers) as pool:
                    tasks = [pool.submit(case, pressure, seed, label, method) for label, method in METHODS.items()]
                    for task in tasks:
                        task.result()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--original-only", action="store_true")
    args = parser.parse_args()
    main(args.workers, args.original_only)
