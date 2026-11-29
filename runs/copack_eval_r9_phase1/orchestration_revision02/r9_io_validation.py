"""Small deterministic Windows sharing test; no Job, Stage, or optimizers."""
from pathlib import Path
import json,os,sys
from r9_windows_shared_read import K,open_shared,shared_load
p=Path(sys.argv[1]);p.mkdir(parents=True,exist_ok=False);target=p/'progress.json';temp=p/'new.json';target.write_text('{"generation":1}',encoding='utf8');temp.write_text('{"generation":2}',encoding='utf8')
h=open_shared(target,share=3);blocked=False
try:
    try:os.replace(temp,target)
    except PermissionError:blocked=True
finally:K.CloseHandle(h)
assert blocked,'DID_NOT_REPRODUCE_WINDOWS_DELETE_SHARING_CONFLICT'
h=open_shared(target,share=7)
try:os.replace(temp,target)
finally:K.CloseHandle(h)
assert shared_load(target)=={'generation':2}
print(json.dumps(dict(status='PASS',ordinary_read_handle_without_delete_share_blocks_replace=blocked,FILE_SHARE_DELETE_permits_replace=True,json_snapshot_read_correct=True,no_solver_or_training=True)))
