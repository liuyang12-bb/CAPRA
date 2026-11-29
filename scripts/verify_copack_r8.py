"""One delivery check: sealed evidence consistency and old files/refs; no new replay."""
from pathlib import Path
import sys,argparse,time,json,zipfile,hashlib,csv
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
from capra.protocol_copack_r8 import *
def main():
    ap=argparse.ArgumentParser();ap.add_argument('--manifest',default='configs/experiment_manifest_copack_r8.json');ap.add_argument('--budgeted',action='store_true');args=ap.parse_args();began=time.monotonic()
    if args.budgeted:
        from budget_copack_r8 import assert_window
        assert_window()
    m=load(ROOT/args.manifest);matrix=load(RUN/'matrix_ledger.json')['cells'];assert [(c['scenario'],c['method']) for c in matrix]==ORDER
    for p,h in load(RUN/'protected_base_sha256.json').items():assert sha(ROOT/p)==h,('OLD_FILE_CHANGED',p)
    for p,h in m['source_files_sha256'].items():assert sha(ROOT/p)==h,('FROZEN_SOURCE_CHANGED',p)
    with zipfile.ZipFile(ROOT/m['source_snapshot']) as z:
        assert sha(ROOT/m['source_snapshot'])==m['source_snapshot_sha256']
        for p,h in m['source_files_sha256'].items():assert hashlib.sha256(z.read(p)).hexdigest()==h
    for ref,oid in load(RUN/'old_refs.json').items():assert git('rev-parse',ref).decode().strip()==oid,('OLD_REF_CHANGED',ref)
    rows=list(csv.DictReader((RUN/'analysis/main_results.csv').open(encoding='utf8',newline='')));assert len(rows)==24;checks=[]
    for c in matrix:
        row=next(r for r in rows if (r['scenario'],r['method'])==(c['scenario'],c['method']))
        if not c.get('output'):assert row['mean_jct']=='';continue
        d=ROOT/c['output']
        for p,h in c['sealed_files_sha256'].items():assert sha(d/p)==h,('RAW_SEAL_CHANGED',c['index'],p)
        s=load(d/'summary.json');valid=c['execution_status']=='COMPLETE' and c['audit_status']=='PASS'
        if valid:
            assert load(d/'independent_audit.json')['status']=='PASS' and s['completed_count']==s['arrived_count']==80;assert load(d/'process.json')['cleanup']['active_after_cleanup']==0;assert load(d/'start.json')['manifest_sha256']==sha(ROOT/args.manifest)
            jobs=list(csv.DictReader((d/'per_job.csv').open(encoding='utf8',newline='')));jcts=[float(r['completion'])-float(r['arrival']) for r in jobs];assert len(jcts)==80;assert abs(sum(jcts)/80-s['mean_jct'])<1e-7;assert abs(float(row['mean_jct'])-s['mean_jct'])<1e-7
            for r in jobs:assert abs(float(r['jct'])-(float(r['waiting'])+float(r['training'])+float(r['recovery'])))<1e-7
        else:assert all(s.get(k) is None for k in ('mean_jct','median_jct','p95_jct','p99_jct','makespan','total_waiting','total_training','total_recovery')) and row['mean_jct']==''
        checks.append(dict(index=c['index'],valid_full_performance=valid,status='SEALED_CONSISTENCY_PASS'))
    hindex=load(RUN/'historical_reuse/eligibility_index.json') if (RUN/'historical_reuse/eligibility_index.json').exists() else []
    assert len(hindex)<=16 and all(q['method']!='CAPRA-Direct-GL' for q in hindex)
    for q in hindex:
        if q['state']=='ELIGIBLE':
            for name,h in q['source_files_sha256'].items():assert sha(ROOT/q['source_directory']/name)==h
            assert (ROOT/'runs/copack_r8/historical_reuse'/q['scenario']/q['method']/'independent_audit.json').exists()
    budget=load(RUN/'budget_ledger.json');assert all(a.get('cleanup',{}).get('active_after_cleanup',0)==0 for a in budget['attempts'] if a['state']!='RUNNING');assert sum(a.get('charged_seconds',0) for a in budget['attempts'] if a['kind'] in ('environment','tests'))<=300
    for fig in ('mean_jct','improvement_vs_G','decision_overhead'):
        for ext in ('png','svg'):assert (RUN/f'figures/{fig}.{ext}').exists()
    for case in load(RUN/'analysis/resource_cases_index.json'):
        for f in ('resources','capacity','record'):
            if case.get(f):assert (ROOT/case[f]).exists()
    assert (ROOT/'CAPRA_COPACK_R8_START_HERE.md').exists() and (ROOT/'docs/CAPRA_COPACK_R8_RESULTS.md').exists()
    out=RUN/'verification'/f'check_{time.time_ns()}';result=dict(status='PASS',checks=checks,valid_new_cells=sum(c['execution_status']=='COMPLETE' and c['audit_status']=='PASS' for c in matrix),expected_new_cells=8,eligible_history=sum(q['state']=='ELIGIBLE' for q in hindex),old_files_unchanged=len(load(RUN/'protected_base_sha256.json')),old_refs_unchanged=len(load(RUN/'old_refs.json')),source_execution_head=m['actual_execution_head'],scope='Delivery consistency from prior complete independent per-cell raw replay, no redundant scheduling or audit replay',wall_seconds=time.monotonic()-began)
    dump(out/'verification.json',result)
    if args.budgeted:dump(RUN/'latest_verification_receipt.json',dict(status='PASS',output=out.relative_to(ROOT).as_posix(),sha256=sha(out/'verification.json'),valid_new_cells=result['valid_new_cells']))
    print(json.dumps(dict(event='R8_DELIVERY_VERIFY_PASS',**result)),flush=True)
if __name__=='__main__':main()
