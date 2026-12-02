"""Extract realized aggregate progress and GPU use from audited E1 ledgers."""
from csv import DictReader
from math import isclose

from harness import HERE, PRIOR, csv_file, digest, read


def write_table():
    phase = HERE / "verified_runs/E1"
    records = read(phase / "summary.json")
    assert len(records) == 36
    output_rows = []
    for record in records:
        raw = PRIOR / record["archive"] if "archive" in record else phase / record["id"] / "raw"
        assert read(raw / "v2_audit.json")["status"] == "PASS"
        assert record["events_sha256"] == digest(raw / "events.jsonl.gz")
        with (raw / "per_job.csv").open(encoding="utf8", newline="") as stream:
            jobs = list(DictReader(stream))
        assert len(jobs) == 80 and all(row["completion"] for row in jobs)
        assert all(isclose(float(j["jct"]), sum(float(j[k]) for k in ("waiting", "training", "recovery")),
                           rel_tol=0, abs_tol=1e-6) for j in jobs)
        stop = read(raw / "termination.json")["simulated_seconds"]
        progress = sum(float(job["progress"]) for job in jobs)
        train, recovery, alloc = (record[k] for k in ("training_gpu_seconds", "recovery_gpu_seconds",
                                                     "allocated_gpu_seconds"))
        output_rows.append(dict(id=record["id"], profile=record["profile"], trace=record["trace"],
                                method=record["method"], cost_factor=record["factor"], window_seconds=stop,
                                training_progress=progress, aggregate_progress_per_second=progress / stop,
                                completed_jobs_per_second=len(jobs) / stop, training_gpu_seconds=train,
                                recovery_gpu_seconds=recovery, allocated_gpu_seconds=alloc,
                                training_gpu_utilization=train / (40 * stop),
                                recovery_gpu_utilization=recovery / (40 * stop),
                                allocated_gpu_utilization=alloc / (40 * stop)))
    csv_file(HERE / "E1_goodput.csv", output_rows)


if __name__ == "__main__":
    write_table()
