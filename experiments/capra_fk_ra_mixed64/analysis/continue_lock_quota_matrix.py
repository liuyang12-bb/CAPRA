"""Finish the frozen R1 matrix, retaining independently certified terminal cells."""
import argparse
from collections import defaultdict
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from functools import lru_cache
import gzip
import json
from pathlib import Path
import shutil
import sys

from capra.audit_fk_ra import audit
from capra.contracts import Allocation, JobGpuPlan, validate
from capra.runner_fk_ra import load_cluster
from capra.runner_v2 import sha

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
from run_matrix import LEVELS, ROOT, case, freeze, read, write

FIRST = HERE/"runs/lock-quota-r1"
INFEASIBLE = "RA_INFEASIBLE_FIXED_GPU"
TERMINAL = {"ALL_COMPLETE", INFEASIBLE, "WALL_LIMIT", "ROUND_LIMIT", "CONTROL_OVERHEAD_3X30S"}


def fixed_gpu_proof(decision, nodes):
    """Ignore auxiliary capacities, then exhaustively test all pending GPU assignments."""
    protected = {k: old["node"] for k, old in decision["current"].items()
                 if k in decision["plan"] and (old["gpu_type"], old["gpus"]) ==
                 (decision["plan"][k]["gpu_type"], decision["plan"][k]["gpus"])}
    assert all(k in protected and protected[k] == x["node"] for k,x in decision["locks"].items())
    free = {n.id: n.gpus for n in nodes}
    gpu_type = {n.id: n.gpu_type for n in nodes}
    for job, nid in protected.items():
        p = decision["plan"][job]
        assert p["nodes"] == 1 and gpu_type[nid] == p["gpu_type"]
        free[nid] -= p["gpus"]
        assert free[nid] >= 0
    pending = defaultdict(dict)
    for job, p in decision["plan"].items():
        if job not in protected:
            assert p["nodes"] == 1
            pending[p["gpu_type"]][job] = p["gpus"]

    @lru_cache(maxsize=None)
    def feasible(slots, demand):
        if not demand:
            return True
        for i in range(len(slots)):
            if slots[i] >= demand[0]:
                remainder = slots[:i] + (slots[i]-demand[0],) + slots[i+1:]
                if feasible(remainder, demand[1:]):
                    return True
        return False

    impossible = {}
    for typ, jobs in pending.items():
        lanes = {n.id: free[n.id] for n in nodes if n.gpu_type == typ}
        if not feasible(tuple(lanes.values()), tuple(sorted(jobs.values(), reverse=True))):
            impossible[typ] = dict(free_gpu_by_node=lanes, pending_job_gpu=jobs)
    return dict(protected=protected, infeasible_gpu_types=impossible)


def certify(source, evidence):
    raw = source/"raw"
    failure_path = raw/"failure.json"
    decision_path = raw/"uncommitted_decision.json"
    if not failure_path.exists() or not decision_path.exists():
        return None
    failure = read(failure_path)
    start = read(raw/"start.json")
    if start["method"] != "CAPRA-RA" or not failure["error"].startswith("RAInfeasible("):
        return None
    decision = read(decision_path)
    nodes, _ = load_cluster(ROOT/start["cluster"])
    proof = fixed_gpu_proof(decision, nodes)
    if not proof["infeasible_gpu_types"]:
        return None
    plan = {k: JobGpuPlan(**a) for k,a in decision["plan"].items()}
    locks = {k: Allocation(**a) for k,a in decision["locks"].items()}
    witness = {k: Allocation(**a) for k,a in decision["reference"]["after"].items()}
    validate(plan, witness, nodes, locks)
    assert all(witness[k].node == p.node for k,p in plan.items())
    assert decision["round"] == failure["rounds"]
    last = None
    with gzip.open(raw/"events.jsonl.gz", "rt", encoding="utf8") as events:
        for line in events:
            last = json.loads(line)
    if last is not None:
        assert last["round"] + 1 == failure["rounds"]
        executions = {e["job"]: e for e in last["executions"]}
        old = {k: a for k,a in last["allocations"].items() if executions[k]["completion_time"] is None}
        assert old == decision["current"]
        expected = {k: e["rescale_remaining"] for k,e in executions.items()
                    if k in old and e["rescale_remaining"] > 1e-9}
        assert expected == decision["lock_remaining"]
        assert decision["locks"] == {k: old[k] for k in expected}
    else:
        assert failure["rounds"] == 0 and not decision["current"] and not decision["locks"]

    evidence.mkdir(parents=True, exist_ok=False)
    for name in ("start.json","events.jsonl.gz"):
        shutil.copyfile(raw/name, evidence/name)
        assert sha(raw/name) == sha(evidence/name)
    write(evidence/"termination.json", dict(status=INFEASIBLE, rounds=failure["rounds"],
          wall_seconds=failure["wall"], completed=failure["completed"], total=failure["total"],
          simulated_seconds=decision["time"], peak_rss_bytes=None))
    write(evidence/"output_hashes.json", {name: sha(evidence/name) for name in
          ("start.json","events.jsonl.gz","termination.json")})
    audited = audit(evidence)
    result = dict(verified_fixed_gpu_infeasible=True, round=decision["round"], **proof,
                  source=source.relative_to(HERE).as_posix(),
                  sealed={k: sha(raw/k) for k in ("start.json","failure.json",
                          "uncommitted_decision.json","events.jsonl.gz")})
    write(evidence/"certificate.json", result)
    return {**audited, "certificate": result}


def observe(output, spec):
    cell = output/"formal"/f'{spec["level"]}-{spec["seed"]}-{spec["method"]}'
    result_path = cell/"verified_result.json"
    if result_path.exists():
        saved = read(result_path)
        assert all(saved[k] == v for k,v in spec.items())
        return saved
    first_cell = FIRST/"formal/85-6401-CAPRA-RA"
    if cell.name == first_cell.name:
        # This exact frozen R1 cell already terminated. Preserve its original files.
        extra = certify(first_cell, cell/"audited_prefix")
        assert extra is not None
        result = {**spec, **extra, "execution": "original_failed_R1_attempt"}
    else:
        result = case(output/"formal",spec,"formal")
        if result["status"] == "FAILED":
            extra = certify(cell,cell/"audited_prefix")
            if extra is not None:
                result = {**result, **extra}
    write(result_path,result)
    print("VERIFIED", cell.name, result["status"], result.get("completed"),flush=True)
    return result


def run_level(output, cells, workers):
    queue = iter(cells)
    pending = {}
    results = []
    halt = output/"formal/STOP_REQUEST.json"
    assert not halt.exists()
    with ThreadPoolExecutor(max_workers=workers) as pool:
        def launch():
            spec = next(queue,None)
            if spec is not None:
                pending[pool.submit(observe,output,spec)] = spec
        for _ in range(workers):
            launch()
        while pending:
            ready,_ = wait(pending,return_when=FIRST_COMPLETED)
            for future in ready:
                spec = pending.pop(future)
                try:
                    result = future.result()
                except Exception as exc:
                    result = {**spec, "status": "VERIFICATION_FAILED", "detail": repr(exc)}
                results.append(result)
                if result["status"] not in TERMINAL and not halt.exists():
                    write(halt,dict(reason="unexpected or unauditable terminal status", first=result))
            if not halt.exists():
                for _ in ready:
                    launch()
    return results


def main(output, workers):
    approved = FIRST/"study_freeze.json"
    frozen = read(approved)
    assert frozen == json.loads(json.dumps(freeze())) and len(frozen["formal"]) == 100
    assert read(FIRST/"pilot.json")["passed"] and read(FIRST/"pilot_regression.json")
    output.mkdir(parents=True, exist_ok=True)
    record = output/"execution_manifest.json"
    protocol = dict(study_freeze_sha256=sha(approved), supervisor_sha256=sha(Path(__file__)),
                    allowed_terminal_statuses=sorted(TERMINAL))
    if record.exists():
        assert read(record) == protocol, "UNFROZEN_SUPERVISOR"
    else:
        write(record,protocol)
    for level in LEVELS:
        stage = output/f"formal-{level}.json"
        specs = [s for s in frozen["formal"] if s["level"] == level]
        if stage.exists():
            assert read(stage)["fully_observed"]
            continue
        rows = run_level(output,specs,workers)
        complete = sum(r["status"] == "ALL_COMPLETE" and r["completed"] == 1000 for r in rows)
        verified = sum(r["status"] in TERMINAL and r.get("audit") == "PASS" for r in rows)
        write(stage,dict(expected=len(specs), attempted=len(rows), audited=verified,
                         completed=complete, fully_observed=verified==len(specs), results=rows))
        if verified != len(specs):
            raise RuntimeError(f"Level {level} has an unresolved failure")


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output",type=Path,default=HERE/"runs/lock-quota-r1-matrix")
    parser.add_argument("--workers",type=int,default=8)
    args = parser.parse_args()
    main(args.output.resolve(),args.workers)
