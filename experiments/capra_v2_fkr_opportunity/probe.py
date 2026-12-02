"""Exercise identical real CIFAR jobs with the archived and corrected accounting."""
import argparse
import json
from pathlib import Path
from runtime import JOB, ROOT, child, git


def simulate(path):
    import csv
    from contextlib import redirect_stdout
    from importlib.util import module_from_spec, spec_from_file_location
    import io
    from capra.upstream import APPLICATIONS, Job

    spec = spec_from_file_location("archived_job", path)
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    with (ROOT/"data/saturn-2-supported80.csv").open(encoding="utf8") as f:
        row = next(csv.DictReader(f))
    jobs = [cls(row["name"], {"rtx": APPLICATIONS["rtx"][row["application"]]}, float(row["time"]),
                target_num_replicas=int(row["num_replicas"]), target_batch_size=int(row["batch_size"]))
            for cls in (module.Job, Job)]
    with redirect_stdout(io.StringIO()):
        for j in jobs:
            j.migrate("rtx",(2,))
        for i in range(6000):
            start = 120+60*i
            counts = []
            for j in jobs:
                used,recovery = j.used_gpu_seconds,j.wasted_gpu_seconds
                j.current_time = start
                j.capra_segments = []
                j.step(60)
                train = sum(s["seconds"] for s in j.capra_segments)
                counts.append((j.used_gpu_seconds-used,j.wasted_gpu_seconds-recovery,train))
            assert jobs[0].capra_segments==jobs[1].capra_segments
            for field in ("progress","execution_time","completion_time","rescale_time","atomic_bsz",
                          "accum_steps","epoch","current_time","attained_service"):
                assert getattr(jobs[0],field)==getattr(jobs[1],field),field
            assert counts[0][1:]==counts[1][1:] and counts[1][0]==2*counts[1][2]
            if jobs[1].completion_time is not None:
                break
        else:
            raise AssertionError("Example exceeded round limit")
    assert (counts[0][0],counts[1][0],counts[1][2])==(120,54,27)
    return dict(job=row["name"], gpu_count=2, training_seconds=27, previous_used_gpu_seconds=120,
                corrected_used_gpu_seconds=54, recovery_gpu_seconds=counts[1][1],
                allocated_gpu_seconds=120, completion=jobs[1].completion_time, round_start=start,
                identical_rounds=i+1)


if __name__=="__main__":
    from run_static import BASE
    parser = argparse.ArgumentParser()
    parser.add_argument("runtime",type=Path)
    parser.add_argument("output",type=Path)
    parser.add_argument("--archived-job",type=Path)
    args=parser.parse_args()
    if args.archived_job:
        result=simulate(args.archived_job)
        with args.output.open("x",encoding="utf8") as f:
            json.dump(result,f,indent=2)
        print(result)
    else:
        vintage = args.runtime.resolve().parent/"capra_fkr_archived_job.py"
        if not vintage.exists():
            vintage.write_bytes(git("show",BASE+":"+JOB))
        assert vintage.read_bytes()==git("show",BASE+":"+JOB)
        child(args.runtime.resolve(),[str(Path(__file__).resolve()),str(args.runtime.resolve()),
              str(args.output.resolve()),"--archived-job",str(vintage)],check=True)
