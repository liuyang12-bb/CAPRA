"""Compare replay-relevant fields against all six historical W4 decision ledgers."""
import gzip
import io
from itertools import zip_longest
import json
import subprocess

from capra.runner_v2 import dump

from matrix import ARCHIVE, HERE, HISTORY, PRESSURES, ROOT


def verify(pressure, method):
    directory = HERE / "runs" / pressure / "original" / method / "raw"
    source = f"{ARCHIVE}:{HISTORY}/resumed_runs/E3/W4.{pressure}.{method}/raw/events.jsonl.gz"
    git = ["git", "-C", str(ROOT), "show", source]
    with subprocess.Popen(git, stdout=subprocess.PIPE) as original, gzip.open(
            directory / "events.jsonl.gz", "rt", encoding="utf8") as repeated, io.TextIOWrapper(
                gzip.GzipFile(fileobj=original.stdout), encoding="utf8") as archived:
        rounds = 0
        for a, b in zip_longest(map(json.loads, repeated), map(json.loads, archived)):
            assert a is not None and b is not None, (pressure, method, rounds)
            for key in ("round", "plan", "current", "locks", "lock_remaining", "allocations", "completed"):
                assert a[key] == b[key], (pressure, method, rounds, key)
            assert a["selection"]["selected"] == b["selection"]["selected"]
            for lhs, rhs in zip(a["selection"]["candidates"], b["selection"]["candidates"], strict=True):
                for key in ("label", "feasible", "reason", "score", "allocations"):
                    assert lhs.get(key) == rhs.get(key), (pressure, method, rounds, key)
            lhs = {e["job"]: e for e in a["executions"]}
            rhs = {e["job"]: e for e in b["executions"] if e["allocation"]}
            assert lhs.keys() == rhs.keys()
            for j in lhs:
                for key in ("progress_before", "progress_after", "training", "recovery", "rescale_remaining", "completion_time"):
                    assert lhs[j][key] == rhs[j][key], (pressure, method, rounds, j, key)
            rounds += 1
        assert original.wait() == 0
    return dict(pressure=pressure, method=method, matched_rounds=rounds)


if __name__ == "__main__":
    result = [verify(pressure, method) for pressure in PRESSURES for method in ("P", "F", "FK")]
    dump(HERE / "historical_round_regression.json", {"status": "PASS", "cells": result})
    print(result)
