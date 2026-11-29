"""Read progress from append-only stdout; never open replace-written progress.json."""
from pathlib import Path
import json
def append_progress(path):
    p=Path(path)
    if not p.exists():return {}
    with p.open('rb') as f:
        f.seek(0,2);size=f.tell();start=max(0,size-131072);f.seek(start);data=f.read()
    lines=data.split(b'\n')[:-1]
    if start and lines:lines=lines[1:]
    for line in reversed(lines):
        try:q=json.loads(line.decode('utf8'))
        except (ValueError,UnicodeDecodeError):continue
        if isinstance(q,dict) and all(k in q for k in ('round','completed','total','method')):return q
    return {}
def progress_aware_load(path):
    p=Path(path)
    if p.name=='progress.json':
        run=p.parents[4];index=int(p.parents[2].name.split('_')[0]);return append_progress(run/'control'/f'{index:02d}'/'simulation_attempt01/stdout.log')
    return json.loads(p.read_text('utf8'))
