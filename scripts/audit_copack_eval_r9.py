from pathlib import Path
import sys,argparse,traceback
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
from capra.protocol_copack_eval_r9 import *
from capra.audit_copack_eval_r9 import audit_records,write_table
p=argparse.ArgumentParser();p.add_argument('--directory',required=True);p.add_argument('--output',required=True);a=p.parse_args();out=Path(a.output).resolve();assert out.is_relative_to(RUN) and not out.exists();out.mkdir(parents=True)
try:
    s,j,n,ch=audit_records(a.directory);write_table(out/'per_job.csv',j,list(j[0]));write_table(out/'node_resources.csv',n,['round','time','node','gpus','cpu','ram']);dump(out/'summary.json',s);dump(out/'independent_audit.json',ch);dump(out/'audit_complete.json',dict(status='PASS',files_sha256={p:sha(out/p) for p in ('summary.json','per_job.csv','node_resources.csv','independent_audit.json')},raw_files_sha256={p:sha(Path(a.directory)/p) for p in ('start.json','events.jsonl.gz','termination.json')}));print('R9_AUDIT_PASS',s['method'],s['completed_count'],s['audit_status'],s['mean_jct'],flush=True)
except Exception as e:dump(out/'audit_failure.json',dict(error=repr(e),traceback=traceback.format_exc()));raise
