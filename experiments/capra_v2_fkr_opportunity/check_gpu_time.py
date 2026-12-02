"""Reproduce end-of-job GPU accounting and measure its footprint in the sealed v2 logs."""
import argparse
import csv
import gzip
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BASE = "0b87934ae558960921889b01d14502155fb0c41c"
SEALED = ROOT / "runs/capra_v2/CAPRA_V2_R1"


def reproduce():
    vendor = Path("third_party/sia/sia-simulator")
    for filename in ("job.py", "applications.py", "simulator_config.py"):
        path = vendor / filename
        assert (ROOT / path).read_bytes() == subprocess.check_output(
            ["git", "show", BASE + ":" + path.as_posix()], cwd=ROOT)
    sys.path.insert(0, str(ROOT / vendor))
    from applications import APPLICATIONS
    from job import Job
    with (ROOT / "data/saturn-2-supported80.csv").open(encoding="utf8") as stream:
        row = next(csv.DictReader(stream))
    job = Job(row["name"], {"rtx": APPLICATIONS["rtx"][row["application"]]},
              float(row["time"]), target_num_replicas=int(row["num_replicas"]),
              target_batch_size=int(row["batch_size"]))
    job.migrate("rtx", (2,))
    for index in range(6000):
        job.current_time = start = 120 + index * 60
        used, trained = job.used_gpu_seconds, job.execution_time
        job.step(60)
        if job.completion_time is not None:
            actual = job.execution_time - trained
            recorded = job.used_gpu_seconds - used
            assert actual == job.completion_time - start and recorded > 2 * actual
            return dict(job=job.name, gpu_count=2, round_start=start, completion=job.completion_time,
                        training_seconds=actual, counted_gpu_seconds=recorded,
                        training_gpu_seconds=2 * actual, excess_gpu_seconds=recorded-2*actual)
    raise AssertionError("Example did not complete")


def archived(path):
    jobs = affected = 0
    excess = trained = 0.
    first = None
    with gzip.open(path, "rt", encoding="utf8") as stream:
        for line in stream:
            row = json.loads(line)
            for event in row["executions"]:
                allocation = event["allocation"]
                if allocation:
                    trained += event["training"] * allocation["gpus"]
                if event["completion_time"] is None:
                    continue
                jobs += 1
                g = allocation["gpus"]
                overrun = (row["time"] + row["interval"] - event["end"]) * g
                if overrun > 0:
                    affected += 1
                    excess += overrun
                    if first is None:
                        first = dict(job=event["job"], time=row["time"], gpu_count=g,
                                     completion=event["end"], excess_gpu_seconds=overrun)
    assert jobs == 80
    return dict(trace=path.parts[-3], method=path.parts[-2], completed=jobs,
                affected=affected, inferred_excess_gpu_seconds=excess,
                observed_training_gpu_seconds=trained, first=first)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    result = dict(base=BASE, direct=reproduce(), archived=[
        archived(p) for p in sorted(SEALED.glob("saturn-*/*/events.jsonl.gz"))])
    assert len(result["archived"]) == 6
    with args.output.open("x", encoding="utf8") as stream:
        json.dump(result, stream, indent=2)
