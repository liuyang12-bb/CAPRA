"""Extend an audited censored trajectory after validating physical state round by round."""
import argparse
import gzip
import json
from pathlib import Path
import shutil
import subprocess
import sys

from harness import HERE, METHOD, digest, environment, events, measure, output, read
from metrics import first_change


def execute(runtime, prior, destination):
    initial=read(prior/"result.json")
    assert initial["status"] in ("WALL_LIMIT","ROUND_LIMIT") and initial["completed"]<80
    spec=read(prior/"spec.json")
    assert all(initial[k]==v for k,v in spec.items())
    source=prior/"raw"
    assert read(source/"v2_audit.json")["status"]=="PASS"
    raw_hash=read(source/"output_hashes.json")
    assert digest(source/"events.jsonl.gz")==initial["events_sha256"]
    assert all(digest(source/name)==h for name,h in raw_hash.items())
    env=dict(environment(runtime),CAPRA_COST_FACTOR=str(spec["factor"]),CAPRA_EVAL_WINDOW=str(spec["horizon"]),
             CAPRA_STUDY_CLUSTER=str(runtime/spec["cluster"]))
    destination.mkdir(parents=True,exist_ok=False)
    worker=HERE/"warm_worker.py"
    prefix_file=worker
    extra=[]
    prefix_rounds=observed_rounds(source)
    max_rounds=6000
    if initial["status"]=="ROUND_LIMIT" or prefix_rounds>=6000:
        max_rounds=max(18000,prefix_rounds+12000)
        worker=HERE/"warm_worker_round_limit.py"
        extra=[str(prefix_file),str(max_rounds)]
    scratch=runtime.parent/"capra_fk_extensions"/spec["id"]/(str(destination.stat().st_ctime_ns))
    scratch.parent.mkdir(parents=True,exist_ok=True)
    # Load the diagnostic into __main__ so the stock import audit sees only frozen modules.
    entry="import sys;from pathlib import Path;p=Path(sys.argv.pop(1));exec(compile(p.read_bytes(),str(p),'exec'))"
    args=[str(source/"events.jsonl.gz"),str(scratch),str(source/"start.json"),
          str(runtime/spec["trace"]),METHOD[spec["method"]],str(runtime/"data"/(spec["profile"]+".json")),"7200"]
    with (destination/"resume.log").open("xb") as log:
        subprocess.run([sys.executable,"-B","-X","utf8","-c",entry,str(worker),*extra,*args],
                       cwd=runtime,env=env,stdout=log,stderr=subprocess.STDOUT,check=True,timeout=7260)
    raw=destination/"raw"
    raw.mkdir()
    shutil.copyfile(scratch/"start.json",raw/"start.json")
    shutil.copyfile(scratch/"termination.json",raw/"termination.json")
    continued=events(scratch)
    used_prefix=new_rounds=0
    keys=lambda row:{k:v for k,v in row.items() if k!="response_cache"}
    with gzip.open(raw/"events.jsonl.gz","wt",encoding="utf8") as stream:
        for left in events(source):
            right=next(continued,None)
            assert right is not None,(spec["id"],used_prefix,prefix_rounds)
            difference=first_change(keys(left),keys(right),strict=False)
            assert difference is None,(spec["id"],used_prefix,difference)
            stream.write(json.dumps(left,allow_nan=False)+"\n")
            used_prefix+=1
        for row in continued:
            stream.write(json.dumps(row,allow_nan=False)+"\n")
            new_rounds+=1
    assert used_prefix==prefix_rounds and new_rounds>0,(spec["id"],used_prefix,new_rounds)
    output(raw/"output_hashes.json",{nm:digest(raw/nm) for nm in ("start.json","termination.json","events.jsonl.gz")})
    audit="import sys;from capra.audit_v2 import audit;audit(sys.argv[1])"
    with (destination/"audit.log").open("xb") as log:
        subprocess.run([sys.executable,"-B","-X","utf8","-c",audit,str(raw)],
                       cwd=runtime,env=env,stdout=log,stderr=subprocess.STDOUT,check=True)
    result=dict(spec,**measure(raw,spec),source="verified_wall_extension" if not extra else "verified_round_extension")
    output(destination/"continuation.json",dict(censored_source=prior.relative_to(HERE).as_posix(),
           original_events_sha256=initial["events_sha256"],identical_prefix_rounds=used_prefix,
           new_runner_wall_limit=7200,new_rounds=new_rounds,worker_sha256=digest(worker),
           prefix_file_sha256=digest(prefix_file),new_max_rounds=max_rounds))
    output(destination/"spec.json",spec)
    output(destination/"result.json",result)
    print(spec["id"],result["status"],used_prefix,used_prefix+new_rounds,flush=True)
    return result


def observed_rounds(raw):
    termination=read(raw/"termination.json")
    # The stock wall guard reports the attempted round even when no event was emitted.
    return termination["rounds"]-(termination["status"]=="WALL_LIMIT")


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("runtime",type=Path)
    p.add_argument("id",nargs="+")
    args=p.parse_args()
    for name in args.id:
        execute(args.runtime.resolve(),HERE/"resumed_runs/E3"/name,HERE/"extended_pressure"/name)
