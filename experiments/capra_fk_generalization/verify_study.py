"""Verify the release records and every archived raw trajectory referenced by this study."""
import argparse
from collections import Counter
from pathlib import Path

from harness import BASE, HERE, PRIOR, digest, output, read

EXPECTED={"E1":36,"E2":72,"E3":112,"E4":40}


def motions(root,resumed):
    checked=set()
    stages={}
    for stage,count in EXPECTED.items():
        folder=(resumed if resumed and stage in ("E3","E4") else root)/stage
        phase=read(folder/"audit.json")
        records=read(folder/"summary.json")
        assert phase["complete"]==phase["expected"]==len(records)==count and not phase["failed"]
        counts=Counter()
        for row in records:
            spec=read(folder/row["id"]/"spec.json")
            assert row==read(folder/row["id"]/"result.json")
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
                raw=folder/row["id"]/"raw"
            assert row["events_sha256"]==digest(raw/"events.jsonl.gz"),row["id"]
            if raw not in checked:
                for name,h in read(raw/"output_hashes.json").items():
                    assert digest(raw/name)==h,(raw,name)
                for name,h in read(raw/"audit_hashes.json").items():
                    assert digest(raw/name)==h,(raw,name)
                assert read(raw/"v2_audit.json")["status"]=="PASS",row["id"]
                checked.add(raw)
            counts[row["source"]]+=1
        stages[stage]=dict(conditions=len(records),sources=dict(counts))
    return dict(base=BASE,verified=stages,unique_event_paths=len(checked))


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--root",type=Path,default=HERE/"verified_runs")
    p.add_argument("--resumed",type=Path)
    p.add_argument("--out",type=Path,default=HERE/"verification.json")
    a=p.parse_args()
    output(a.out,motions(a.root,a.resumed))
