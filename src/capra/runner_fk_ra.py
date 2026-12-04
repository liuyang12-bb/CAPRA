"""Run the v2.2 placement modes with the frozen Sia and v2 execution models."""
import argparse
import csv
from contextlib import redirect_stdout
from dataclasses import asdict
import gzip
import json
from pathlib import Path
import random
import sys
from time import perf_counter
import traceback

import numpy as np

from .contracts import Node, serialized
from .costs import application_costs
from .execution import commit_v2
from .gpu_stage import GpuStage
from .identity_multi import reference_multi
from .placement_fk_ra import MODES, PlacementFKRA
from .resource_aware_placement_r2 import placement_raw_rates
from .resource_reference import ReferenceResponses, ResourceReferences
from .runner_v2 import convert, dump, sha
from .upstream import APPLICATIONS, Job, ROOT

VERSION = "CAPRA_V2_2_FK_RA_LOCK_QUOTA_R1"
INTERVAL = 60


def load_cluster(path):
    data = json.loads(Path(path).read_bytes())
    nodes, reservations = [], {}
    for row in data["nodes"] if isinstance(data, dict) else data:
        node = dict(row)
        stored = node.pop("reserved_cpu", 0.), node.pop("reserved_ram", 0.)
        assert all(reserve >= 0 for reserve in stored)
        for field, reserve in zip(("cpu", "ram"), stored):
            node[field] -= reserve
            assert node[field] > 0.
        nodes.append(Node(**node))
        reservations[node["id"]] = stored
    assert len(reservations) == len(nodes)
    return nodes, reservations


def make_job(row, gpu_types):
    return Job(row["name"], {t: APPLICATIONS[t][row["application"]] for t in gpu_types},
               float(row["time"]), target_num_replicas=int(row["num_replicas"]),
               target_batch_size=int(row["batch_size"]))


class SolverOutput:
    """Suppress repeated vendor diagnostics whose round totals are in the ledger."""
    def __init__(self, stream):
        self.stream = stream
        self.buffer = ""

    def write(self, value):
        self.buffer += value
        while "\n" in self.buffer:
            line, self.buffer = self.buffer.split("\n", 1)
            if not line.startswith(("Realloc factor:", "Solver took:", "Optimization metrics:",
                                    "Preserving allocations for jobs blocked on checkpoint-restore:")):
                self.stream.write(line + "\n")
        return len(value)

    def flush(self):
        self.stream.flush()


def peak_rss_bytes():
    if sys.platform != "win32":
        import resource
        rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        return int(rss * (1 if sys.platform == "darwin" else 1024))
    import ctypes
    from ctypes import wintypes

    class Counters(ctypes.Structure):
        _fields_ = [("cb", wintypes.DWORD), ("PageFaultCount", wintypes.DWORD)] + [
            (name, ctypes.c_size_t) for name in ("PeakWorkingSetSize", "WorkingSetSize",
                "QuotaPeakPagedPoolUsage", "QuotaPagedPoolUsage", "QuotaPeakNonPagedPoolUsage",
                "QuotaNonPagedPoolUsage", "PagefileUsage", "PeakPagefileUsage")]
    process = ctypes.windll.kernel32.GetCurrentProcess
    process.restype = wintypes.HANDLE
    counters = Counters()
    counters.cb = ctypes.sizeof(counters)
    read = ctypes.windll.psapi.GetProcessMemoryInfo
    read.argtypes = (wintypes.HANDLE, ctypes.POINTER(Counters), wintypes.DWORD)
    return int(counters.PeakWorkingSetSize) if read(process(), ctypes.byref(counters), counters.cb) else None


def import_receipt():
    project, venv = ROOT.resolve(), Path(sys.prefix).resolve()
    paths = {}
    for name in ("capra", "capra.gpu_stage", "capra.execution", "capra.placement_fk_ra",
                 "capra.response_v2", "sia", "applications", "job"):
        p = Path(sys.modules[name].__file__).resolve()
        assert p.is_relative_to(project), ("FOREIGN_SIMULATOR_IMPORT", name, str(p))
        paths[name] = p.relative_to(project).as_posix()
    return dict(python=sys.version, executable=sys.executable, prefix=str(venv), module_files=paths)


def _path(path):
    path = Path(path).resolve()
    assert path.is_relative_to(ROOT), ("INPUT_OUTSIDE_WORKTREE", str(path))
    return path.relative_to(ROOT).as_posix()


def simulate(input_path, cluster_path, method, destination, *, max_rounds, wall_limit, seed=0,
             capture_placement_rates=False):
    began = perf_counter()
    output = Path(destination)
    output.mkdir(parents=True, exist_ok=False)
    random.seed(seed)
    np.random.seed(seed)
    config = _path(cluster_path)
    trace = _path(input_path)
    response_path = ROOT / "data/responses.json"
    nodes, reservations = load_cluster(ROOT / config)
    response = ReferenceResponses(response_path)
    references = ResourceReferences(response, nodes)
    rows = list(csv.DictReader((ROOT / trace).open(encoding="utf8", newline="")))
    assert rows and len({r["name"] for r in rows}) == len(rows)
    gpu_types = tuple(dict.fromkeys(n.gpu_type for n in nodes))
    jobs = {r["name"]: make_job(r, gpu_types) for r in rows}
    apps = {k: j.app_name for k, j in jobs.items()}
    costs = application_costs(jobs.values())
    stage = GpuStage(nodes, INTERVAL, uniform_costs=True)
    record_rates = capture_placement_rates or method == "CAPRA-RA-R2"
    version = "CAPRA_RA_E3_W4_R2" if record_rates else VERSION
    dump(output / "start.json", dict(version=version, method=method, costs=costs, horizon=180,
         input=trace, cluster=config, responses=_path(response_path), input_sha256=sha(ROOT / trace),
         cluster_sha256=sha(ROOT / config), responses_sha256=sha(response_path), seed=seed,
         interval=INTERVAL, max_rounds=max_rounds, wall_limit=wall_limit, neutral=False,
         jobs=len(jobs), imports=import_receipt()))

    now, completed, rounds = 0., 0, 0
    current, started = {}, set()
    status, slow_streak, stagnant = "ROUND_LIMIT", 0, 0
    last_arrival = max(j.submission_time for j in jobs.values())
    solver_log = SolverOutput(sys.stdout)
    try:
        with gzip.open(output / "events.jsonl.gz", "wt", encoding="utf8", compresslevel=4) as log:
            for round_id in range(max_rounds):
                if perf_counter() - began > wall_limit:
                    status = "WALL_LIMIT"
                    break
                if any((parent / "STOP_REQUEST.json").exists() for parent in (output.parent, output.parent.parent)):
                    status = "USER_STOP"
                    break
                t0 = perf_counter()
                locks = {k: a for k, a in current.items() if jobs[k].rescale_time > 1e-9}
                remaining = {k: float(jobs[k].rescale_time) for k in locks}
                with redirect_stdout(solver_log):
                    gpu, gpu_log = stage.choose(jobs.values(), now, current, locks, response)
                t1 = perf_counter()
                relevant = current.keys() | gpu.keys()
                seen = started & relevant
                plan, mapping = reference_multi(gpu, nodes, current, locks, remaining, apps, costs, seen, response)
                t2 = perf_counter()
                rates = placement_raw_rates(plan, jobs) if method == "CAPRA-RA-R2" else None
                placer = PlacementFKRA(plan, nodes, apps, response, current, locks, remaining, costs, seen,
                                       references, reservations, rates)
                try:
                    allocation, choice = placer.select(method)
                except Exception:
                    dump(output / "uncommitted_decision.json", dict(
                        round=round_id, time=now, plan=serialized(plan), current=serialized(current),
                        locks=serialized(locks), lock_remaining=remaining, gpu_stage=gpu_log,
                        reference=mapping, **({"placement_raw_rates": rates} if record_rates else {})))
                    raise
                t3 = perf_counter()
                transitions, usage, predictions = commit_v2(
                    [jobs[k] for k in sorted(relevant)], plan, allocation, nodes,
                    current, locks, now, remaining, apps, costs, seen)
                decision = perf_counter() - t0
                if record_rates and rates is None:
                    rates = placement_raw_rates(plan, jobs)
                started.update(plan)
                end, executions, progressed = now + INTERVAL, [], False
                for k, a in allocation.items():
                    j = jobs[k]
                    j.current_time, j.capra_segments = now, []
                    before = float(j.progress)
                    trained, recovered = j.used_gpu_seconds, j.wasted_gpu_seconds
                    delay = float(j.rescale_time)
                    execution_time = j.execution_time
                    j.step(INTERVAL)
                    completed += j.completion_time is not None
                    progressed |= float(j.progress) > before + 1e-10
                    executions.append(dict(job=k, start=now, end=j.completion_time or end,
                        allocation=asdict(a), progress_before=before, progress_after=float(j.progress),
                        training=j.execution_time - execution_time, recovery=min(delay, INTERVAL),
                        used_gpu_seconds=j.used_gpu_seconds - trained,
                        recovery_gpu_seconds=j.wasted_gpu_seconds - recovered,
                        allocated_gpu_seconds=INTERVAL * a.gpus, segments=j.capra_segments,
                        completion_time=j.completion_time, rescale_remaining=float(j.rescale_time)))
                record = dict(round=round_id, time=now, interval=INTERVAL, method=method,
                    plan=serialized(plan), raw_sia_plan=gpu_log.get("original_sia_plan", {}),
                    lock_repaired_gpu_plan=serialized(gpu), reference=mapping, gpu_stage=gpu_log,
                    current=serialized(current), locks=serialized(locks), lock_remaining=remaining,
                    started=sorted(seen), allocations=serialized(allocation), node_usage=usage,
                    transitions=transitions, commit_predictions=predictions, selection=choice,
                    decision_seconds=decision, gpu_stage_seconds=t1-t0, reference_seconds=t2-t1,
                    commit_seconds=decision-(t3-t0), executions=executions, completed=completed)
                if record_rates:
                    record["placement_raw_rates"] = rates
                log.write(json.dumps(record, ensure_ascii=False, separators=(",", ":"), default=convert) + "\n")
                log.flush()
                current = {k: a for k, a in allocation.items() if jobs[k].completion_time is None}
                now, rounds = end, rounds + 1
                if round_id % 20 == 0 or completed == len(jobs):
                    print(json.dumps(dict(round=round_id, completed=completed, total=len(jobs), sim=now,
                                          decision=decision, wall=perf_counter()-began)), flush=True)
                slow_streak = (slow_streak + 1 if decision > 30 else 0) if plan else slow_streak
                stagnant = stagnant + 1 if now >= last_arrival and not progressed else 0
                if completed == len(jobs):
                    status = "ALL_COMPLETE"
                    break
                if stagnant >= 30:
                    status = "NO_PROGRESS_30_ROUNDS"
                    break
                if slow_streak >= 3:
                    status = "CONTROL_OVERHEAD_3X30S"
                    break
    except Exception as error:
        failure = dict(error=repr(error), traceback=traceback.format_exc(), rounds=rounds,
                       completed=completed, total=len(jobs), wall=perf_counter() - began)
        if hasattr(error, "diagnostics"):
            failure["diagnostics"] = error.diagnostics
        dump(output / "failure.json", failure)
        raise
    dump(output / "termination.json", dict(status=status, rounds=rounds, wall_seconds=perf_counter()-began,
         completed=completed, total=len(jobs), simulated_seconds=now, peak_rss_bytes=peak_rss_bytes()))
    dump(output / "output_hashes.json", {name: sha(output / name)
         for name in ("start.json", "events.jsonl.gz", "termination.json")})
    from .audit_fk_ra import audit
    return audit(output)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--cluster", type=Path, required=True)
    parser.add_argument("--method", choices=MODES, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--max-rounds", type=int, required=True)
    parser.add_argument("--wall-limit", type=float, required=True)
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--capture-placement-rates", action="store_true")
    args = parser.parse_args()
    result = simulate(args.input, args.cluster, args.method, args.output, max_rounds=args.max_rounds,
                      wall_limit=args.wall_limit, seed=args.seed, capture_placement_rates=args.capture_placement_rates)
    print(json.dumps(result, ensure_ascii=False))
