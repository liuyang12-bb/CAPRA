"""Reproduce the formal RA-only failure while observing its uncommitted contract."""
import argparse
import gzip
import json
from pathlib import Path
import shutil

from capra import runner_fk_ra as runner
from capra.audit_fk_ra import audit
from capra.contracts import Allocation, JobGpuPlan, serialized, validate
from capra.placement_fk_ra import PlacementFKRA
from capra.resource_aware_placement import RAInfeasible
from capra.response_v2 import V2Responses
from capra.runner_v2 import dump, sha

HERE = Path(__file__).resolve().parents[1]


def load(path):
    return json.loads(path.read_bytes())


def capture_failure(output):
    class ObservedPlacement(PlacementFKRA):
        def select(self, method):
            try:
                return super().select(method)
            except RAInfeasible as error:
                protected = {k:a for k,a in self.current.items() if k in self.plan and
                    (a.gpu_type,a.gpus)==(self.plan[k].gpu_type,self.plan[k].gpus)}
                f = self.fixed()
                sums = {}
                for n in self.nodes:
                    held = {k:a for k,a in self.locks.items() if a.node==n.id}
                    retained = {k:a for k,a in protected.items() if a.node==n.id and k not in held}
                    entries = dict(locked=serialized(held), other_current=serialized(retained),
                        locked_totals=[sum(getattr(a,k) for a in held.values()) for k in ("gpus","cpu","ram")],
                        retained_actual=[sum(getattr(a,k) for a in retained.values()) for k in ("gpus","cpu","ram")],
                        retained_proportional=[sum(a.gpus for a in retained.values())*x/n.gpus
                                               for x in (n.gpus,n.cpu,n.ram)],
                        capacity=[n.gpus,n.cpu,n.ram])
                    conflict = [a+b-c for a,b,c in zip(entries["locked_totals"],
                                                       entries["retained_proportional"],entries["capacity"])]
                    if any(a>1e-7 for a in conflict):
                        sums[n.id] = {**entries, "excess_gpu_cpu_ram":conflict}
                assert sums, "Failure did not prove a physical fixed-reservation conflict"
                dump(output/"uncommitted_contract.json",dict(reason=str(error), plan=serialized(self.plan),
                     current=serialized(self.current), locks=serialized(self.locks), lock_remaining=self.remaining,
                     overfull_nodes=sums, fixed_witness=serialized(f["allocations"]),
                     fixed_witness_phi=f["score"]["phi"],
                     f_moves_protected={k:dict(before=a.node,after=f["allocations"][k].node)
                       for k,a in protected.items() if a.node!=f["allocations"][k].node}))
                raise
    return ObservedPlacement


def retained_quota_witness(out, start):
    proof = load(out/"uncommitted_contract.json")
    job, = proof["f_moves_protected"]
    actual = Allocation(**proof["current"][job])
    nodes, _ = runner.load_cluster(runner.ROOT/start["cluster"])
    plan = {k:JobGpuPlan(**p) for k,p in proof["plan"].items()}
    locks = {k:Allocation(**a) for k,a in proof["locks"].items()}
    alloc = {k:Allocation(**a) for k,a in proof["fixed_witness"].items()}
    alloc[job] = actual
    totals = validate(plan, alloc, nodes, locks)
    n = next(n for n in nodes if n.id==actual.node)
    proportional = n.cpu*actual.gpus/n.gpus, n.ram*actual.gpus/n.gpus
    response = V2Responses(runner.ROOT/start["responses"])
    rho = response.rho(job.split("-",1)[0],actual.gpus,*proportional)
    assert actual.rho >= rho
    dump(out/"retained_actual_quota_counterfactual.json",dict(
        role="same_state_counterfactual_not_formal",job=job,node=n.id,
        proportional_quota=proportional,proportional_rho=rho,actual_quota=(actual.cpu,actual.ram),
        actual_rho=actual.rho,all_candidate_nodes_usage=totals,
        proof="The shared GPU contract and precise recovery lock validate after replacing the F witness BERT with its old allocation."))


def main(base):
    prior = base/"formal/85-6401-CAPRA-RA/raw"
    out = base/"diagnostic/85-6401-CAPRA-RA"
    start, failure = load(prior/"start.json"),load(prior/"failure.json")
    out.mkdir(parents=True, exist_ok=False)
    runner.PlacementFKRA = capture_failure(out)
    try:
        runner.simulate(runner.ROOT/start["input"], runner.ROOT/start["cluster"],
                        start["method"], out/"replay", max_rounds=failure["rounds"]+1,
                        wall_limit=3600, seed=start["seed"])
    except RAInfeasible as exception:
        repeated = load(out/"replay/failure.json")
        assert failure["error"] == repeated["error"] == repr(exception)
        assert failure["rounds"] == repeated["rounds"]
    else:
        raise AssertionError("Expected failure did not recur")
    paths = [prior/"events.jsonl.gz",out/"replay/events.jsonl.gz"]
    keys = ("round","raw_sia_plan","plan","current","locks","allocations","transitions","executions")
    with gzip.open(paths[0],"rt",encoding="utf8") as first,gzip.open(paths[1],"rt",encoding="utf8") as second:
        count = 0
        for a,b in zip(map(json.loads,first),map(json.loads,second),strict=True):
            assert all(a[k]==b[k] for k in keys),count
            count += 1
    assert count == failure["rounds"]

    copy = out/"audited_original_prefix"
    copy.mkdir()
    for name in ("start.json","events.jsonl.gz"):
        shutil.copyfile(prior/name,copy/name)
        assert sha(prior/name)==sha(copy/name)
    dump(copy/"termination.json",dict(status="RA_INFEASIBLE", rounds=count,
         completed=failure["completed"], total=failure["total"], wall_seconds=failure["wall"],
         simulated_seconds=count*start["interval"], peak_rss_bytes=None))
    dump(copy/"output_hashes.json",{name:sha(copy/name) for name in
         ("start.json","events.jsonl.gz","termination.json")})
    stats = audit(copy)
    retained_quota_witness(out,start)
    dump(out/"replay_receipt.json",dict(identical_rounds=count, rerun_role="diagnostic",
         original_trace_sha256=sha(prior/"events.jsonl.gz"), original_failure_sha256=sha(prior/"failure.json"),
         replay_failure=repeated["error"], prefix_audit=stats["audit"]))
    print("identical prefix rounds",count,"audited",stats["audit"])


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--root",type=Path,default=HERE/"runs")
    main(parser.parse_args().root.resolve())
