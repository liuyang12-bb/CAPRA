"""Bounded Windows file-replacement reproduction and append-only monitoring test."""
from pathlib import Path
import json,os,sys
from r9_progress_log_read import append_progress
p=Path(sys.argv[1]);p.mkdir(parents=True,exist_ok=False);target=p/'progress.json';temp=p/'new.json';target.write_text('{"generation":1}',encoding='utf8');temp.write_text('{"generation":2}',encoding='utf8');blocked=False
with target.open('rb'):
    try:os.replace(temp,target)
    except PermissionError:blocked=True
assert blocked,'DID_NOT_REPRODUCE_WINDOWS_REPLACE_CONFLICT'
log=p/'stdout.log'
with log.open('w',encoding='utf8') as writer:
    writer.write('{"round":1,"completed":0,"total":75,"method":"SIA-SMART-P"}\n');writer.flush()
    assert append_progress(log)['round']==1
    writer.write('partial');writer.flush();assert append_progress(log)['round']==1
    os.replace(temp,target)
assert json.loads(target.read_text('utf8'))=={'generation':2}
print(json.dumps(dict(status='PASS',ordinary_read_handle_blocks_replace=True,append_only_stdout_progress_correct=True,partial_stdout_line_tolerated=True,atomic_progress_replacement_without_progress_reader=True,no_solver_or_training=True)))
