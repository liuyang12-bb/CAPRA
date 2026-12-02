"""Run the preregistered five-method Mixed-64 matrix and preserve every attempt."""
import argparse
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from hashlib import sha256
import json
import os
from pathlib import Path
from subprocess import STDOUT, run, TimeoutExpired
import sys
from time import perf_counter

from prepare_inputs import HERE, INPUTS, LEVELS, PILOT, SEEDS, write
from validate_inputs import validate

ROOT = HERE.parents[1]
METHODS = ("SIA-P", "CAPRA-F", "CAPRA-FK", "CAPRA-RA", "CAPRA-FK-RA")
BASE = "9ea38ce89afd36a5f2fd22110b1c522de0abcafc"
REVISION = "CAPRA_V2_2_FK_RA_LOCK_QUOTA_R1"
PILOT_ROUNDS = 2000
SIMULATION_WALL_LIMIT = 86400
PILOT_WALL_LIMIT = 3600
FINAL_ROUNDS = 250000


def read(path):
    return json.loads(path.read_bytes())


def digest(path):
    h = sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(2**20), b""):
            h.update(chunk)
    return h.hexdigest()


def environment():
    cap = {f"{k}_NUM_THREADS": "1" for k in ("OMP", "OPENBLAS", "MKL", "NUMEXPR")}
    return dict(os.environ, **cap, PYTHONPATH=str(ROOT/"src"), PYTHONHASHSEED="0",
                PYTHONDONTWRITEBYTECODE="1")


def specs():
    return [dict(level=level, seed=seed, method=method) for level in LEVELS
            for seed in (SEEDS if level == 85 else SEEDS[:5]) for method in METHODS]


def freeze():
    inputs = sorted(p for p in INPUTS.iterdir() if p.suffix in (".csv", ".json"))
    code = [*sorted((ROOT/"src/capra").glob("*.py")), *sorted(HERE.glob("*.py"))]
    immutable = [ROOT/f for f in ("data/responses.json", "third_party/sia/sia-simulator/job.py",
                                 "third_party/sia/sia-simulator/sia.py",
                                 "third_party/sia/sia-simulator/applications.py")]
    return dict(base=BASE, revision=REVISION, methods=METHODS, formal=specs(), pilot_seed=PILOT,
                pilot_rounds=PILOT_ROUNDS, max_rounds=FINAL_ROUNDS, wall_seconds=SIMULATION_WALL_LIMIT,
                interval=60, horizon=180, data_and_code={p.relative_to(ROOT).as_posix():digest(p)
                                  for p in (*inputs,*code,*immutable)})


def case(destination, spec, phase):
    seed, level, method = (spec[k] for k in ("seed","level","method"))
    out = destination / f"{level}-{seed}-{method}"
    if out.exists():
        if not (out/"result.json").is_file():
            raise RuntimeError(f"Existing interrupted cell must be preserved before a retry: {out}")
        saved = read(out/"result.json")
        assert all(saved[k] == v for k,v in spec.items())
        return saved
    out.mkdir(parents=True)
    write(out/"spec.json",spec)
    rounds, wall = ((PILOT_ROUNDS,PILOT_WALL_LIMIT) if phase=="pilot"
                    else (FINAL_ROUNDS,SIMULATION_WALL_LIMIT))
    command = [sys.executable,"-X","utf8","-B","-m","capra.runner_fk_ra",
               "--input",str(INPUTS/f"mixed-{seed}.csv"),"--cluster",str(INPUTS/f"cluster-{level}.json"),
               "--method",method,"--output",str(out/"raw"),"--seed",str(seed),
               "--max-rounds",str(rounds),"--wall-limit",str(wall)]
    began = perf_counter()
    print("START", phase, out.name, flush=True)
    with (out/"simulation.log").open("xb") as log:
        try:
            proc = run(command, cwd=ROOT, env=environment(), stdout=log, stderr=STDOUT, timeout=wall+3600)
            code = proc.returncode
        except TimeoutExpired:
            code = None
    failure = out/"raw/failure.json"
    if code == 0:
        extra = read(out/"raw/summary.json")
        assert extra["method"] == method
    else:
        extra = dict(status="PROCESS_TIMEOUT" if code is None else "FAILED", audit="UNAVAILABLE",
                     failure=read(failure) if failure.is_file() else None)
    row = dict(**spec, **{k:v for k,v in extra.items() if k not in spec},
               exit_code=code, process_wall_seconds=perf_counter()-began)
    write(out/"result.json",row)
    print("END",phase,out.name,row["status"],row.get("completed"),flush=True)
    return row


def phase(cells, mode, output, workers):
    output.mkdir(parents=True, exist_ok=True)
    halt = output/"STOP_REQUEST.json"
    assert not halt.is_file(), "Preserve the stopped attempt and diagnose before proceeding"
    queue = iter(enumerate(cells))
    with ThreadPoolExecutor(max_workers=workers) as pool:
        jobs = {}
        results = {}

        def submit():
            item = next(queue, None)
            if item is not None:
                i, cell = item
                jobs[pool.submit(case, output, cell, mode)] = i

        for _ in range(workers):
            submit()
        while jobs:
            ready,_ = wait(jobs,return_when=FIRST_COMPLETED)
            for future in ready:
                i = jobs.pop(future)
                row = future.result()
                results[i] = row
                if mode == "formal" and row["status"] != "ALL_COMPLETE" and not halt.is_file():
                    write(halt, dict(reason="formal condition needs diagnosis", cell=cells[i], status=row["status"]))
            if not halt.is_file():
                for _ in ready:
                    submit()
    return [results[i] for i in sorted(results)]


def pilot(output, workers):
    validate()
    cells = [dict(level=85, seed=PILOT, method=m) for m in METHODS]
    results = phase(cells, "pilot", output/"pilot", workers)
    passed = all(r["audit"] == "PASS" and r["total"] == 1000
                 and (r["status"] == "ALL_COMPLETE" or r["status"] == "ROUND_LIMIT"
                      and r["rounds"] == PILOT_ROUNDS) for r in results)
    write(output/"pilot.json", dict(passed=passed, scope="1000-job input, first 2000 observed rounds", cases=results))
    if not passed:
        raise RuntimeError("Pilot did not pass; diagnosis required before formal runs")
    write(output/"study_freeze.json", freeze())


def formal(output, workers):
    assert read(output/"pilot.json")["passed"], "PILOT_NOT_RELEASED"
    manifest = read(output/"study_freeze.json")
    assert manifest == json.loads(json.dumps(freeze())), "FROZEN_STUDY_CHANGED"
    earlier = read(HERE/"runs/study_freeze.json")
    assert all(manifest[k] == earlier[k] for k in ("formal","pilot_seed","max_rounds","wall_seconds",
           "interval","horizon")), "ORIGINAL_EXPERIMENT_CHANGED"
    prefix = INPUTS.relative_to(ROOT).as_posix() + "/"
    unchanged = [p for p in earlier["data_and_code"] if p.startswith(prefix)
                 or p.startswith(("data/","third_party/"))]
    unchanged.extend("src/capra/" + p for p in ("gpu_stage.py","node_allocator.py","placement.py",
                                                "execution.py","costs.py"))
    assert unchanged and all(manifest["data_and_code"][p] == earlier["data_and_code"][p]
                             for p in unchanged), "ORIGINAL_INPUTS_CHANGED"
    for level in LEVELS:
        name = output/f"formal-{level}.json"
        if name.is_file():
            previous = read(name)
            assert not previous["failed"], "Earlier formal phase needs diagnosis"
            continue
        cells = [s for s in specs() if s["level"] == level]
        result = phase(cells, "formal", output/"formal", workers)
        failed = [r for r in result if r["status"] != "ALL_COMPLETE" or r.get("completed") != 1000]
        write(name, dict(expected=len(cells), attempted=len(result), completed=len(result)-len(failed),
                         failed=failed, results=result))
        if failed:
            raise RuntimeError(f"Formal level {level} requires diagnosis before next level")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("stage",choices=("pilot","formal"))
    parser.add_argument("--output",type=Path,default=HERE/"runs/lock-quota-r1")
    parser.add_argument("--workers",type=int,default=5)
    args = parser.parse_args()
    assert args.workers > 0
    (pilot if args.stage == "pilot" else formal)(args.output.resolve(),args.workers)
