"""Verify the release records and every archived raw trajectory referenced by this study."""
import argparse
from collections import Counter
import gzip
import json
from math import isclose
from pathlib import Path

from extend import observed_rounds
from harness import BASE, HERE, PANELS, PRIOR, digest, events, output, read

EXPECTED={"E1":36,"E2":72,"E3":112,"E4":40}


def verify_inputs():
    archived=read(HERE/"e3_e4_manifest.json")
    for name,sha in archived["files"].items():
        assert digest(HERE/"inputs"/name)==sha,name
    assert digest(PRIOR/"static/public.json")==archived["public_sha256"]
    assert read(HERE/"formal_manifest_v3.json")["seeds"]==archived["holdout_seeds"]
    return len(archived["files"])


def fixed_evidence():
    replay = HERE / "E1_replay"
    cohorts = read(replay / "summary.json")
    assert len(cohorts) == 6
    replay_rounds = 0
    for group in cohorts:
        profile, trace = group["profile"], group["trace"]
        source = PRIOR / "formal" / PANELS[profile] / trace / "SIA-P"
        assert group["source"] == digest(source / "events.jsonl.gz")
        stock = [r for r in events(source) if r["plan"]]
        with gzip.open(replay / f"{profile}.{trace}.jsonl.gz", "rt", encoding="utf8") as stream:
            rows = list(map(json.loads, stream))
        assert len(rows) == group["rounds"] == len(stock)
        replay_rounds += len(rows)
        for row, original in zip(rows, stock):
            assert all(row[a] == original[b] for a, b in (("round", "round"), ("time", "time"),
                       ("contract", "lock_repaired_gpu_plan"), ("locks", "locks"), ("old", "current"),
                       ("remaining", "lock_remaining")))
            assert set(row["candidates"]) == {"P.m1", "F.m1", "K.m1", "FK.m1", "K.m0", "FK.m0"}
            assert row["candidates"]["P.m1"]["allocations"] == original["allocations"]
            for outcome in row["candidates"].values():
                assert all(outcome["allocations"][j] == lock for j, lock in row["locks"].items())
                assert all(outcome["allocations"][j][k] == p[k] for j, p in row["contract"].items()
                           for k in ("gpus", "gpu_type"))
    assert replay_rounds == 2052
    oracle = {}
    for name in ("E5_oracle.json", "E5_oracle_public.json"):
        rows = read(HERE / name)
        assert len(rows) == 12 and {r["jobs"] for r in rows} == set(range(4, 9))
        assert sum(r["quota_feasible"] for r in rows) == 342
        for row in rows:
            assert row["quota_feasible"] + row["quota_infeasible"] == row["gpu_legal"]
            assert row["oracle_phi"] + 1e-7 >= row["phi_fkr"] >= row["phi_fk"] - 1e-7
            for strategy in ("fk", "fkr"):
                assert isclose(row["gap_" + strategy], max(0, 1 - row["phi_" + strategy] / row["oracle_phi"]))
        oracle[name] = {"records": len(rows), "sha256": digest(HERE / name)}
    return dict(fixed_replay_rounds=replay_rounds, oracle=oracle)


def check_continuation(cell):
    checked=0
    while (cell/"continuation.json").is_file():
        proof=read(cell/"continuation.json")
        previous=(HERE/proof["censored_source"]).resolve()
        assert previous.is_relative_to(HERE) and previous!=cell.resolve()
        prefix=previous/"raw"
        assert read(prefix/"v2_audit.json")["status"]=="PASS"
        assert read(prefix/"termination.json")["status"] in ("WALL_LIMIT","ROUND_LIMIT")
        assert digest(prefix/"events.jsonl.gz")==proof["original_events_sha256"]
        original_rounds=observed_rounds(prefix)
        new_rounds=observed_rounds(cell/"raw")
        assert proof["identical_prefix_rounds"]==original_rounds<new_rounds
        assert new_rounds-original_rounds==proof["new_rounds"]
        count=0
        for original,preserved in zip(events(prefix),events(cell/"raw")):
            assert original==preserved,(cell,count)
            count+=1
        assert count==original_rounds
        checked+=1
        cell=previous
    return checked


def motions(root,resumed,pressure_release):
    checked=set()
    stages={}
    continuations=0
    for stage,count in EXPECTED.items():
        folder=(resumed if resumed and stage in ("E3","E4") else root)/stage
        if stage=="E3" and pressure_release:
            folder=pressure_release
        mapping=read(folder/"routing.json") if (folder/"routing.json").is_file() else {}
        phase=read(folder/"audit.json")
        records=read(folder/"summary.json")
        assert phase["complete"]==phase["expected"]==len(records)==count and not phase["failed"]
        counts=Counter()
        for row in records:
            item=HERE/mapping[row["id"]] if mapping else folder/row["id"]
            spec=read(item/"spec.json")
            assert row==read(item/"result.json")
            assert all(row[k]==value for k,value in spec.items())
            assert row["completed"]==80 and row["status"]=="ALL_COMPLETE"
            assert row["training_gpu_seconds"]+row["recovery_gpu_seconds"]<=row["allocated_gpu_seconds"]+1e-6
            if row["factor"]==0:
                assert row["recovery_gpu_seconds"]==0
            if spec.get("archive"):
                raw=PRIOR/spec["archive"]
            elif spec.get("prior"):
                raw=root/"E1"/spec["prior"]/"raw"
            else:
                raw=item/"raw"
            assert row["events_sha256"]==digest(raw/"events.jsonl.gz"),row["id"]
            if raw not in checked:
                for name,h in read(raw/"output_hashes.json").items():
                    assert digest(raw/name)==h,(raw,name)
                for name,h in read(raw/"audit_hashes.json").items():
                    assert digest(raw/name)==h,(raw,name)
                assert read(raw/"v2_audit.json")["status"]=="PASS",row["id"]
                checked.add(raw)
            continuations+=check_continuation(item)
            counts[row["source"]]+=1
        stages[stage]=dict(conditions=len(records),sources=dict(counts))
    return dict(base=BASE,verified=stages,unique_event_paths=len(checked),verified_continuation_segments=continuations)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--root",type=Path,default=HERE/"verified_runs")
    p.add_argument("--resumed",type=Path)
    p.add_argument("--pressure-release",type=Path)
    p.add_argument("--out",type=Path,default=HERE/"verification.json")
    a=p.parse_args()
    output(a.out,dict(**motions(a.root,a.resumed,a.pressure_release),**fixed_evidence(),input_files=verify_inputs()))
