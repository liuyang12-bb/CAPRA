"""Portable pure R7 log replay. Default writes a fresh receipt, never sealed pointers."""
from pathlib import Path
import sys,argparse,time,json,csv,zipfile,hashlib
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
from capra.protocol_direct_guard_r7 import *
from capra.audit_direct_guard_r7 import audit_records
from capra.audit_direct_eval_r6 import audit_records as history_audit
from verify_direct_eval_r6 import recorded_imports_owned

def verify_sources(m):
    assert m['version']==VERSION and m['algorithm_base_commit']==BASE and m['phase']=='FORMAL'
    head=git('rev-parse','HEAD').decode().strip()
    assert git('merge-base','--is-ancestor',BASE,m['actual_execution_head'],check=False).returncode==0
    assert git('merge-base','--is-ancestor',m['actual_execution_head'],head,check=False).returncode==0
    assert sha(ROOT/m['source_snapshot'])==m['source_snapshot_sha256']
    with zipfile.ZipFile(ROOT/m['source_snapshot']) as z:
        for p,h in m['source_files_sha256'].items():assert hashlib.sha256(z.read(p)).hexdigest()==h
    for p,h in m['execution_source_files_sha256'].items():assert sha(ROOT/p)==h,('FROZEN_EXECUTION_CHANGED',p)
    for p,h in load(RUN/'protected_base_sha256.json').items():assert sha(ROOT/p)==h,('OLD_BYTES_CHANGED',p)
    changed=[]
    for p,h in m['source_files_sha256'].items():
        if p not in m['execution_source_files_sha256'] and sha(ROOT/p)!=h:changed.append(p)
    # Corrections after formal execution require an explicit immutable source revision.
    for p in changed:
        revision=load(RUN/'tooling_source_revision.json');assert revision['execution_unchanged'] and revision['scope']=='REPORT_VERIFY_ONLY'
        assert revision['parent_manifest_sha256']==sha(ROOT/'configs/experiment_manifest_direct_guard_r7.json')
        assert revision['files_sha256'][p]==sha(ROOT/p)
    return dict(execution_head=m['actual_execution_head'],current_head=head,old_files_unchanged=len(load(RUN/'protected_base_sha256.json')),tooling_revisions=changed)

def compare_jobs(jobs,path):
    rows={r['job']:r for r in csv.DictReader(Path(path).open(encoding='utf8',newline=''))};assert set(rows)=={r['job'] for r in jobs}
    for row in jobs:
        for key in ('arrival','completion','waiting','training','recovery','progress','jct'):
            if row[key] is None:assert rows[row['job']][key] in ('',None)
            else:assert abs(float(rows[row['job']][key])-row[key])<1e-7

def main():
    p=argparse.ArgumentParser();p.add_argument('--manifest',default='configs/experiment_manifest_direct_guard_r7.json');p.add_argument('--budgeted',action='store_true');args=p.parse_args();began=time.monotonic()
    if args.budgeted:
        from budget_direct_guard_r7 import assert_window
        assert_window()
    path=ROOT/args.manifest;m=load(path);source=verify_sources(m);out=RUN/'verification'/f'check_{time.time_ns()}';out.mkdir(parents=True);matrix=load(RUN/'matrix_ledger.json')['cells'];new=[]
    for c in matrix:
        entry=dict(index=c['index'],method=c['method'],scenario=c['scenario'],execution_status=c['execution_status'],audit_status=c['audit_status'])
        if c['execution_status']=='COMPLETE' and c['audit_status']=='PASS':
            d=ROOT/c['output'];start=load(d/'start.json');recorded_imports_owned(start)
            assert start['manifest_sha256']==sha(path) and start['frozen_code_head']==m['actual_execution_head'] and start['source_fingerprint']==m['source_fingerprint']
            assert git('merge-base','--is-ancestor',start['actual_execution_head'],source['current_head'],check=False).returncode==0
            for name,h in c['sealed_files_sha256'].items():assert sha(d/name)==h
            summary,jobs,nodes,checks=audit_records(d);stored=load(d/'summary.json');assert summary['completed_count']==80 and summary['execution_status']=='COMPLETE' and summary['audit_status']=='PASS'
            for key in ('mean_jct','median_jct','p95_jct','p99_jct','makespan','total_waiting','total_training','total_recovery'):assert abs(summary[key]-stored[key])<1e-7
            compare_jobs(jobs,d/'per_job.csv');assert load(d/'process.json')['cleanup']['active_after_cleanup']==0
            dump(out/f'new_{c["index"]:02d}.json',dict(status='PASS',checks=checks));entry['replay']='PASS'
        else:
            entry['replay']='NOT_VALID_FOR_FULL_PERFORMANCE'
            if c.get('output') and (ROOT/c['output']/'summary.json').exists():assert all(load(ROOT/c['output']/'summary.json').get(k) is None for k in ('mean_jct','p95_jct','p99_jct','makespan'))
        new.append(entry)
    hist=[]
    for scenario in dict.fromkeys(s for s,_ in ORDER):
        for method in ('CAPRA-F-Only','CAPRA-Direct','SIA-SMART-P','CAPRA-FK','CAPRA'):
            q=load(RUN/'historical_reuse'/scenario/method/'reuse_eligibility.json');entry=dict(scenario=scenario,method=method,state=q['state'])
            if q['state']=='ELIGIBLE':
                d=ROOT/q['source_directory']
                for name,h in q['source_files_sha256'].items():assert sha(d/name)==h
                s,j,n,ch=history_audit(d,historical=q['result_origin']=='REUSED_R4');assert s['completed_count']==80 and s['audit_status']=='PASS'
                expected=load(RUN/'historical_reuse'/scenario/method/'recomputed_summary.json')
                for key in ('mean_jct','median_jct','p95_jct','p99_jct','makespan'):assert abs(s[key]-expected[key])<1e-7
                entry['replay']='PASS'
            hist.append(entry)
    budget=load(RUN/'budget_ledger.json');assert all(a.get('cleanup',{}).get('active_after_cleanup',0)==0 for a in budget['attempts'])
    result=dict(status='PASS',valid_new_cells=sum(c['execution_status']=='COMPLETE' and c['audit_status']=='PASS' for c in matrix),expected_new_cells=8,source=source,new_cells=new,historical=hist,no_scheduler_or_training_calls=True,wall_seconds=time.monotonic()-began)
    dump(out/'verification.json',result)
    if args.budgeted:dump(RUN/'latest_verification_receipt.json',dict(status='PASS',output=out.relative_to(ROOT).as_posix(),sha256=sha(out/'verification.json'),valid_new_cells=result['valid_new_cells']))
    print(json.dumps(dict(status='R7_VERIFY_PASS',valid_new_cells=result['valid_new_cells'],eligible_history=sum(q['state']=='ELIGIBLE' for q in hist),output=out.relative_to(ROOT).as_posix(),wall_seconds=result['wall_seconds'])),flush=True)
if __name__=='__main__':main()
