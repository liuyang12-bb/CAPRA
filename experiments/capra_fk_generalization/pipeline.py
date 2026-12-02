"""Run E2–E4 in order with auditable release gates."""
import argparse
from pathlib import Path
import sys

from harness import BASE, HERE, PRIOR, WALL_LIMIT, digest, output, read, run_phase, sensitivity_plan


def seal(runtime, destination):
    e12=read(HERE/"e1_e2_manifest.json")
    e34=read(HERE/"e3_e4_manifest.json")
    assert e12["base"]==e34["base"]==BASE
    assert all(digest(runtime/"data/study"/p)==h for p,h in e34["files"].items())
    expected=digest(runtime/"data/public.json")
    assert e34["public_sha256"]==expected==digest(PRIOR/"static/public.json")
    e2=list(sensitivity_plan())
    assert {c["id"] for c in e2}=={c["id"] for c in e12["cells"] if c["stage"]=="E2"}
    out=dict(base=BASE,factor_application="new physical startup/recovery/reconfiguration cost; native Sia prior",
             e2_design="separate cost and horizon sweeps, each anchored at factor 1 / H180",
             wall_limit_seconds=WALL_LIMIT,
             seeds=e34["holdout_seeds"],cells=e2+e34["cells"],
             inputs={k:digest(HERE/k) for k in ("e1_e2_manifest.json","e3_e4_manifest.json","harness.py","inputs.py")},
             runtime={p.relative_to(runtime).as_posix():digest(p) for p in sorted(runtime.rglob("*"))
                      if p.is_file() and "__pycache__" not in p.parts})
    output(destination,out)


def verify(runtime, spec):
    for path,sha in spec["inputs"].items():
        assert digest(HERE/path)==sha,path
    for path,sha in spec["runtime"].items():
        assert digest(runtime/path)==sha,path


def run(runtime, results, manifest, workers):
    spec=read(manifest)
    assert spec["base"]==BASE
    for stage in ("E2","E3","E4"):
        prior={"E2":"E1","E3":"E2","E4":"E3"}[stage]
        release=read(results/prior/"audit.json")
        assert release["expected"]==release["complete"] and not release["failed"],prior
        verify(runtime,spec)
        if run_phase(runtime,results,manifest,stage,workers):
            return 1
    verify(runtime,spec)
    output(results/"completed.json",{stage:read(results/stage/"audit.json") for stage in ("E1","E2","E3","E4")})
    return 0


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("action",choices=("seal","run"))
    p.add_argument("runtime",type=Path)
    p.add_argument("manifest",type=Path)
    p.add_argument("--results",type=Path)
    p.add_argument("--workers",type=int,default=12)
    a=p.parse_args()
    if a.action=="seal":
        seal(a.runtime.resolve(),a.manifest)
    else:
        sys.exit(run(a.runtime.resolve(),a.results.resolve(),a.manifest,a.workers))
