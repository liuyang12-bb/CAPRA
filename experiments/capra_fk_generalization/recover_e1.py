"""Re-audit zero-cost raw event artifacts after correcting the audit assertion."""
import argparse
from pathlib import Path
import shutil
import subprocess
import sys

from harness import HERE, csv_file, digest, environment, measure, output, read


def run(runtime,source,destination):
    prior=read(source/"summary.json")
    results=[]
    recoveries=[]
    destination.mkdir(parents=True,exist_ok=True)
    for old in prior:
        cell_id=old["id"]
        origin=source/cell_id
        target=destination/cell_id
        target.mkdir(exist_ok=True)
        spec=read(origin/"spec.json")
        if (target/"spec.json").exists():
            assert read(target/"spec.json")==spec
        else:
            output(target/"spec.json",spec)
        raw=origin/"raw"
        if raw.is_dir():
            corrected=target/"raw"
            if not corrected.exists():
                shutil.copytree(raw,corrected)
        if (target/"result.json").exists():
            cached=read(target/"result.json")
            assert old["status"]==cached["status"]=="ALL_COMPLETE" and cached==old
            results.append(cached)
            continue
        if old["status"]=="ALL_COMPLETE":
            if raw.is_dir():
                measure(corrected,spec)
            result=old
        else:
            assert spec["factor"]==0 and raw.is_dir()
            term=read(raw/"termination.json")
            assert term["completed"]==80 and term["status"]=="ALL_COMPLETE"
            log=(origin/"simulation.log").read_text(encoding="utf8",errors="replace")
            assert "e['old']['node']!=e['new']['node'] and e['cost']>0" in log
            assert log.rstrip().endswith("AssertionError")
            protected=read(raw/"output_hashes.json")
            assert {"start.json","events.jsonl.gz","termination.json"}<=protected.keys()
            for filename,expected in protected.items():
                assert digest(raw/filename)==digest(corrected/filename)==expected
            with (target/"audit_only_v2.log").open("xb") as f:
                entry="import sys; from capra.audit_v2 import audit; audit(sys.argv[1])"
                subprocess.run([sys.executable,"-X","utf8","-B","-c",entry,str(corrected)],
                               cwd=runtime,env=environment(runtime),stdout=f,stderr=subprocess.STDOUT,check=True)
            for filename,expected in protected.items():
                assert digest(raw/filename)==digest(corrected/filename)==expected
            result=dict(spec,**measure(corrected,spec),source="audit_only")
            recoveries.append(dict(id=cell_id,protected_raw=protected,original_process_status=old["status"],
                                   corrected_audit_sha256=digest(corrected/"v2_audit.json")))
        output(target/"result.json",result)
        results.append(result)
        print(cell_id,result["status"],flush=True)
    output(destination/"summary.json",results)
    flat=[{k:v for k,v in r.items() if not isinstance(v,dict)} for r in results]
    keys=list(dict.fromkeys(k for r in flat for k in r))
    csv_file(destination/"summary.csv",[{k:r.get(k) for k in keys} for r in flat])
    assert len(results)==36 and all(r["status"]=="ALL_COMPLETE" and r["completed"]==80 for r in results)
    output(destination/"audit.json",dict(expected=36,complete=36,failed=[],recovered_without_rerun=recoveries))


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("runtime",type=Path)
    a=p.parse_args()
    run(a.runtime.resolve(),HERE/"runs/E1",HERE/"verified_runs/E1")
