"""Replay and independently audit the original failure boundary under revision R1."""
import gzip
import json
from pathlib import Path

from capra.runner_fk_ra import ROOT, simulate
from capra.runner_v2 import dump, sha

HERE = Path(__file__).resolve().parents[1]


def main():
    original = HERE/"runs/formal/85-6401-CAPRA-RA/raw"
    proof_dir = HERE/"runs/diagnostic/85-6401-CAPRA-RA"
    recorded = json.loads((proof_dir/"replay_receipt.json").read_bytes())
    for path, key in (("failure.json", "original_failure_sha256"),
                      ("events.jsonl.gz", "original_trace_sha256")):
        assert sha(original/path) == recorded[key]
    start = json.loads((original/"start.json").read_bytes())
    proof = json.loads((proof_dir/"uncommitted_contract.json").read_bytes())
    prefix = recorded["identical_rounds"]
    output = HERE/"checks/lock-quota-r1-replay"
    result = simulate(ROOT/start["input"], ROOT/start["cluster"], start["method"], output,
                      max_rounds=prefix + 1, wall_limit=3600, seed=start["seed"])
    assert result["audit"] == "PASS" and result["rounds"] == prefix + 1
    keys = ("round", "raw_sia_plan", "plan", "current", "locks", "lock_remaining",
            "allocations", "transitions", "executions")
    with (gzip.open(original/"events.jsonl.gz", "rt", encoding="utf8") as old,
          gzip.open(output/"events.jsonl.gz", "rt", encoding="utf8") as new):
        for previous in map(json.loads, old):
            revised = json.loads(next(new))
            assert all(previous[k] == revised[k] for k in keys), revised["round"]
            assert previous["selection"]["phi"] == revised["selection"]["phi"]
        event = json.loads(next(new))
        assert next(new, None) is None
    assert event["round"] == prefix and event["plan"] == proof["plan"] and event["locks"] == proof["locks"]
    quota_exception = event["selection"]["candidates"][0]["ra"]["retained_quota_fallback"]
    bert = "bert-6401-0012"
    assert quota_exception["allocations"] == {bert: proof["current"][bert]}
    assert event["allocations"][bert] == proof["current"][bert]
    assert event["commit_predictions"][bert]["kind"] == "unchanged"
    assert result["counters"]["retained_quota_fallback_rounds"] == 1
    dump(output/"regression_receipt.json", dict(audit="PASS", identical_prefix_rounds=prefix,
         first_previously_failing_round=event["round"], original=recorded,
         retained=quota_exception["allocations"], recovery_locks=event["locks"],
         recovery_remaining=event["lock_remaining"], host_usage=event["node_usage"]))
    print("Exact old prefix:", prefix, "first conflict repaired and independently audited")


if __name__=="__main__":
    main()
