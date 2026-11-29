"""Freeze one acyclic execution snapshot; --check is read only and repeatable."""
from pathlib import Path
import sys,argparse,zipfile,json,hashlib,time
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
from capra.protocol_copack_eval_r9 import *
def main():
    ap=argparse.ArgumentParser();ap.add_argument('--check',action='store_true');a=ap.parse_args();mp=ROOT/'configs/experiment_manifest_copack_eval_r9_phase1.json'
    if a.check:
        m=load(mp)
        for p,h in m['source_files_sha256'].items():assert sha(ROOT/p)==h
        assert sha(ROOT/m['source_snapshot'])==m['source_snapshot_sha256'];print('R9_FROZEN_SOURCE_CHECK_PASS',m['actual_execution_head']);return
    assert not mp.exists();assert load(RUN/'validation_gate.json')['status']=='PASS';assert load(RUN/'validation_unit_gate.json')['status']=='PASS';assert len(load(RUN/'smoke_index.json'))==3
    for d in ('src/capra','scripts','tests'):
        for p in (ROOT/d).glob('*r9.py'):compile(p.read_text('utf8'),str(p),'exec')
    changed=git('diff','--name-status',BASE).decode().splitlines();assert all(x.startswith('A\t') for x in changed),'OLD_BASE_MODIFICATION'
    names=[p.relative_to(ROOT).as_posix() for d in ('src/capra','scripts','tests') for p in (ROOT/d).glob('*r9.py')]+['data/copack_eval_r9_phase1','configs/protocol_copack_eval_r9_phase1.json','docs/CAPRA_COPACK_EVAL_R9_PHASE1_DESIGN.md']
    git('add','--',*names);assert all(x.startswith('A\t') for x in git('diff','--cached','--name-status',BASE).decode().splitlines());git('commit','-q','-m','CAPRA CoPack R9: frozen 24-cell evaluation shell and true smart AUX control');head=git('rev-parse','HEAD').decode().strip();files=source_files();snapshot=RUN/'source_snapshot.zip';assert not snapshot.exists()
    with zipfile.ZipFile(snapshot,'w',zipfile.ZIP_DEFLATED) as z:
        for p in files:z.write(ROOT/p,p)
        z.writestr('FILES_SHA256.json',json.dumps(files,indent=2))
    validfiles={p.relative_to(ROOT).as_posix():sha(p) for p in (RUN/'development').rglob('*') if p.is_file() and 'freeze' not in p.relative_to(RUN/'development').parts};validfiles.update({p.relative_to(ROOT).as_posix():sha(p) for p in (RUN/'validation_gate.json',RUN/'validation_unit_gate.json',RUN/'smoke_index.json')})
    manifest=dict(**load(ROOT/'configs/protocol_copack_eval_r9_phase1.json'),actual_execution_head=head,source_files_sha256=files,source_fingerprint=digest(files),source_snapshot=snapshot.relative_to(ROOT).as_posix(),source_snapshot_sha256=sha(snapshot),validation_files_sha256=validfiles,environment=load(RUN/'environment.json'),cells=cells(),frozen_utc=utc(),command_template='python -X utf8 -B -m capra.runner_copack_eval_r9 --manifest configs/experiment_manifest_copack_eval_r9_phase1.json --cell <1..24> --output <fresh attempt directory> --deadline-monotonic <controller soft deadline> --stop-file <owned control/cooperative_stop.json>',all_methods_frozen_before_first_formal=True)
    dump(mp,manifest);dump(RUN/'freeze_receipt.json',dict(status='PASS',manifest_sha256=sha(mp),source_snapshot_sha256=sha(snapshot),actual_execution_head=head,source_fingerprint=manifest['source_fingerprint'],base_commit=BASE,old_algorithms_unchanged=True));print('R9_FORMAL_FROZEN',head,len(files),manifest['source_fingerprint'],flush=True)
if __name__=='__main__':main()
