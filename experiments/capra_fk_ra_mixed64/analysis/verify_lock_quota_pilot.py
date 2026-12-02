"""Compare all five revised preflight trajectories with their first versions."""
import gzip
import json
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]


def main():
    old = HERE/"runs"
    new = old/"lock-quota-r1"
    plan_v1 = json.loads((old/"study_freeze.json").read_bytes())
    plan_v2 = json.loads((new/"study_freeze.json").read_bytes())
    assert plan_v1["formal"] == plan_v2["formal"] and len(plan_v2["formal"]) == 100
    report = {}
    for row in json.loads((new/"pilot.json").read_bytes())["cases"]:
        folder = f'{row["level"]}-{row["seed"]}-{row["method"]}'
        pair = [base/"pilot"/folder/"raw/events.jsonl.gz" for base in (old, new)]
        keys = ("round", "time", "plan", "raw_sia_plan", "current", "locks", "lock_remaining",
                "allocations", "transitions", "executions")
        count = 0
        with (gzip.open(pair[0], "rt", encoding="utf8") as first,
              gzip.open(pair[1], "rt", encoding="utf8") as second):
            for a, b in zip(map(json.loads, first), map(json.loads, second), strict=True):
                assert all(a[k] == b[k] for k in keys), (folder, count)
                for key in ("selected", "phi", "relative_to_F"):
                    assert a["selection"][key] == b["selection"][key], (folder, count, key)
                count += 1
        assert count == row["rounds"] == 2000 and row["audit"] == "PASS"
        report[row["method"]] = dict(identical_rounds=count, completed=row["completed"])
    assert len(report) == 5
    (new/"pilot_regression.json").write_text(json.dumps(report, indent=2)+"\n", encoding="utf8")
    print("Exact revised preflight rounds:", sum(r["identical_rounds"] for r in report.values()))


if __name__=="__main__":
    main()
