"""Exactly 24 predeclared serial cells. No algorithm tuning or automatic timeout retry."""
from pathlib import Path
import sys,time,argparse,shutil,csv,gzip,json,traceback
ROOT=Path(__file__).resolve().parents[3];sys.path[:0]=[str(ROOT/'src'),str(ROOT/'scripts'),str(Path(__file__).resolve().parent)]
from capra.protocol_copack_eval_r9 import *
from budget_copack_eval_r9 import Budget
from r9_progress_log_read import progress_aware_load
import budget_copack_eval_r9 as _bm
_bm.load=progress_aware_load
load=progress_aware_load
_revision=load(Path(__file__).with_name('io_continuation_manifest.json'))
for _rel,_hash in _revision['revision_files_sha256'].items():assert sha(ROOT/_rel)==_hash,('IO_CONTINUATION_CODE_CHANGED',_rel)
assert sha(ROOT/'configs/experiment_manifest_copack_eval_r9_phase1.json')==_revision['original_manifest_sha256']
def acknowledged_io_failure(c):
    if c['index']!=12 or c['status']!='IMPLEMENTATION_ERROR':return False
    assert sha(ROOT/c['output']/'failure.json')==_revision['failed_cell_failure_sha256']
    for name,h in c['sealed_files_sha256'].items():assert sha(ROOT/c['output']/name)==h
    assert len(c['attempts'])==1 and c['completed_count']==15 and c['expected_job_count']==75
    return True
METRICS=('mean_jct','median_jct','p95_jct','p99_jct','makespan','total_waiting','total_training','total_recovery')
def unqualified(raw,c,status,reason):
    rows=input_rows(ROOT/c['workload'],c['expected_job_count']);stats={r['name']:dict(job=r['name'],application=r['application'],arrival=float(r['time']),completion=None,jct=None,waiting=0.,training=0.,recovery=0.,progress=0.,audit_status='UNVERIFIED_PREFIX') for r in rows};last_time=0.;rounds=0
    if (raw/'events.jsonl.gz').exists():
        try:
            with gzip.open(raw/'events.jsonl.gz','rt',encoding='utf8') as f:
                for line in f:
                    r=json.loads(line);rounds+=1;last_time=r['time']+60
                    for e in r['executions']:
                        st=stats[e['job']]
                        for k in ('waiting','training','recovery'):st[k]+=e[k]
                        st.update(completion=e['completion_time'],progress=e['progress_after'],jct=e['completion_time']-st['arrival'] if e['completion_time'] is not None else None)
        except (EOFError,gzip.BadGzipFile,json.JSONDecodeError):pass
    completed=sum(s['completion'] is not None for s in stats.values());arrived=sum(s['arrival']<=last_time for s in stats.values());summary=dict(version=VERSION,phase='FORMAL',method=c['method'],scenario=c['instance'],instance=c['instance'],expected_job_count=len(rows),jobs_loaded_count=len(rows),submitted_count=arrived,arrived_count=arrived,completed_count=completed,censored_count=len(rows)-completed,execution_status='FAILED' if status in ('COMPLETE_AUDIT_FAIL','IMPLEMENTATION_ERROR') else 'PARTIAL',audit_status='AUDIT_TIMEOUT' if status=='AUDIT_TIMEOUT' else 'FAIL',status=status,reason=reason,termination_reason=reason,rounds=rounds,observed_prefix_totals={k:sum(s[k] for s in stats.values()) for k in ('waiting','training','recovery')},**{k:None for k in METRICS})
    return summary,list(stats.values())
def write_jobs(p,rows):
    with p.open('w',encoding='utf8',newline='') as f:w=csv.DictWriter(f,list(rows[0]));w.writeheader();w.writerows(rows)
def main():
    ap=argparse.ArgumentParser();ap.add_argument('--manifest',default='configs/experiment_manifest_copack_eval_r9_phase1.json');ap.add_argument('--resume',action='store_true');args=ap.parse_args()
    b=Budget();m=load(ROOT/args.manifest);assert m['version']==VERSION and m['algorithm_base_commit']==BASE and [(c['instance'],c['method']) for c in m['cells']]==ORDER;assert load(RUN/'validation_gate.json')['status']=='PASS';assert load(RUN/'freeze_receipt.json')['manifest_sha256']==sha(ROOT/args.manifest)
    ledger=RUN/'matrix_ledger.json';matrix=load(ledger);assert [(c['instance'],c['method']) for c in matrix['cells']]==ORDER
    if (RUN/'final_verification.json').exists():
        assert args.resume,'SEALED_R9_NEEDS_EXPLICIT_RESUME';assert b.data['formal_start_monotonic'] is not None and b.sim_left()>=120,'ORIGINAL_BUDGET_EXPIRED_NO_NEW_WINDOW';assert any(not c['attempts'] for c in matrix['cells']),'NO_UNSTARTED_CELLS'
        import zipfile
        revision=RUN/'closure_revisions'/str(time.time_ns());revision.mkdir(parents=True)
        archived=[p for p in (RUN/'analysis').rglob('*') if p.is_file()]+[p for p in (RUN/'figures').rglob('*') if p.is_file()]+list((ROOT/'docs').glob('CAPRA_COPACK_EVAL_R9*.md'))+[ROOT/'CAPRA_COPACK_EVAL_R9_PHASE1_START_HERE.md']+[RUN/p for p in ('matrix_ledger.json','budget_ledger.json','final_artifact_manifest.json','batch_completion.json','latest_verification_receipt.json') if (RUN/p).exists()]
        with zipfile.ZipFile(revision/'prior_derived_delivery.zip','w',zipfile.ZIP_DEFLATED) as z:
            for p in archived:
                if p.exists():z.write(p,p.relative_to(ROOT).as_posix())
        (RUN/'final_verification.json').rename(revision/'prior_final_verification.json');dump(revision/'resume.json',dict(utc=utc(),same_manifest_sha256=sha(ROOT/args.manifest),same_budget_start=b.data['formal_start_monotonic'],only_unstarted_cells=True,no_round_checkpoint_resume=True))
    for c in matrix['cells']:
        if c['status']=='RUNNING' and not c['attempts']:
            lost=next(a for a in reversed(b.data['attempts']) if a['kind']=='formal_simulation' and a['cell']==c['index']);c['attempts']=[dict(attempt=1,simulation=lost,interrupted=True)];c.update(status='CELL_TIMEOUT',reason='INTERRUPTED_NO_VALIDATED_ROUND_CHECKPOINT')
            raw=ROOT/c['output'];s,j=unqualified(raw,c,'CELL_TIMEOUT',c['reason']);dump(raw/'summary.json',s);write_jobs(raw/'per_job.csv',j);c.update(completed_count=s['completed_count'],arrived_count=s['arrived_count'],censored_count=s['censored_count'],summary={k:None for k in METRICS})
    dump(ledger,matrix)
    if any(c['attempts'] for c in matrix['cells']):assert args.resume,'EXPLICIT_RESUME_REQUIRED'
    if b.data['formal_start_monotonic'] is None:b.start_formal()
    blocked=False
    for c in matrix['cells']:
        if c['status']=='COMPLETE_PASS':
            for name,h in c['sealed_files_sha256'].items():assert sha(ROOT/c['output']/name)==h,('PASSED_RESULT_SEAL_CHANGED',c['index'],name)
            continue
        if c['attempts']:
            blocked=blocked or (c['status'] in ('COMPLETE_AUDIT_FAIL','IMPLEMENTATION_ERROR') and not acknowledged_io_failure(c));continue
        if blocked:c.update(reason='SHARED_CORRECTNESS_BLOCK');dump(ledger,matrix);continue
        if b.sim_left()<120 or (RUN/'STOP_REQUEST.json').exists():c.update(status='NOT_STARTED_BUDGET',reason='SIMULATION_DEADLINE_RESERVE' if b.sim_left()<120 else 'USER_STOP');dump(ledger,matrix);continue
        spec=next(s for s in m['cells'] if s['index']==c['index']);raw=ROOT/spec['output']/'attempt01';control=RUN/'control'/f'{c["index"]:02d}'/'simulation_attempt01';cap=min(1200,b.sim_left());soft=time.monotonic()+cap-30;cmd=[sys.executable,'-X','utf8','-B','-m','capra.runner_copack_eval_r9','--manifest',args.manifest,'--cell',str(c['index']),'--output',str(raw),'--deadline-monotonic',str(soft),'--stop-file',str(control/'cooperative_stop.json')]
        c.update(status='RUNNING',output=raw.relative_to(ROOT).as_posix(),reason=None);dump(ledger,matrix);sim=b.run('formal_simulation',cmd,control,cap,cell=c['index'],progress_path=raw/'progress.json');c['attempts'].append(dict(attempt=1,simulation=sim));raw.mkdir(parents=True,exist_ok=True);shutil.copyfile(control/'process.json',raw/'simulation_process.json');shutil.copyfile(control/'stdout.log',raw/'stdout.log')
        if not (raw/'termination.json').exists():dump(raw/'termination.json',dict(status='CELL_TIMEOUT' if sim['state']=='EXTERNAL_TIMEOUT' else 'IMPLEMENTATION_ERROR',rounds=None,completed=None,simulated_seconds=None,wall_seconds=sim['charged_seconds'],expected_job_count=c['expected_job_count'],generated_by_controller=True,reason='Worker ended before a normal termination record; counts must be derived from readable raw prefix'))
        term=load(raw/'termination.json');auditout=raw/'independent_audit_attempt01';audit=None
        if (raw/'start.json').exists() and (raw/'events.jsonl.gz').exists() and b.formal_left()>61:
            audit=b.run('formal_audit',[sys.executable,'-X','utf8','-B','scripts/audit_copack_eval_r9.py','--directory',str(raw),'--output',str(auditout)],RUN/'control'/f'{c["index"]:02d}'/'audit_attempt01',min(180,b.formal_left()),cell=c['index']);c['attempts'][-1]['audit']=audit
        qualified=audit is not None and audit['state']=='PASS' and (auditout/'audit_complete.json').exists()
        if qualified:
            receipt=load(auditout/'audit_complete.json')
            for p,h in receipt['files_sha256'].items():assert sha(auditout/p)==h
            s=load(auditout/'summary.json');allcomplete=term['status']=='ALL_COMPLETE' and s['execution_status']=='COMPLETE' and s['audit_status']=='PASS' and s['completed_count']==s['arrived_count']==c['expected_job_count'] and sim['state']=='PASS'
            if allcomplete:status='COMPLETE_PASS'
            elif term['status']=='IMPLEMENTATION_ERROR':status='IMPLEMENTATION_ERROR'
            elif term['status']=='NO_PROGRESS_30_ROUNDS':status='NO_PROGRESS_STOP'
            elif term['status']=='CONTROL_OVERHEAD_3X30S':status='CONTROL_OVERHEAD_STOP'
            elif term['status']=='MAX_ROUNDS':status='ROUND_LIMIT'
            else:status='GLOBAL_BUDGET_STOP' if b.sim_left()<31 else 'CELL_TIMEOUT'
            s.update(status=status);dump(raw/'summary.json',s);shutil.copyfile(auditout/'per_job.csv',raw/'per_job.csv');shutil.copyfile(auditout/'node_resources.csv',raw/'node_resources.csv');shutil.copyfile(auditout/'independent_audit.json',raw/'independent_audit.json')
        else:
            status='AUDIT_TIMEOUT' if audit is None or audit['state']=='EXTERNAL_TIMEOUT' else 'COMPLETE_AUDIT_FAIL';status='IMPLEMENTATION_ERROR' if (raw/'failure.json').exists() else status;s,jobs=unqualified(raw,c,status,term['status']);dump(raw/'summary.json',s);write_jobs(raw/'per_job.csv',jobs);dump(raw/'independent_audit.json',dict(status=s['audit_status'],reason=status,worker_output=auditout.relative_to(ROOT).as_posix()))
        if status!='COMPLETE_PASS':
            assert all(s.get(k) is None for k in METRICS)
        c.update(status=status,execution_status=s['execution_status'],audit_status=s['audit_status'],reason=term['status'],completed_count=s['completed_count'],arrived_count=s['arrived_count'],censored_count=s['censored_count'],summary={k:s.get(k) for k in METRICS},simulation_seconds=sim['charged_seconds'],audit_seconds=audit['charged_seconds'] if audit else 0)
        if status in ('COMPLETE_AUDIT_FAIL','IMPLEMENTATION_ERROR'):blocked=True
        seals={p.relative_to(raw).as_posix():sha(p) for p in raw.rglob('*') if p.is_file() and p.name!='attempt_closure.json'};dump(raw/'attempt_closure.json',dict(files_sha256=seals,status=status,manifest_sha256=sha(ROOT/args.manifest)));c['sealed_files_sha256']={**seals,'attempt_closure.json':sha(raw/'attempt_closure.json')};dump(ledger,matrix);print(json.dumps(dict(event='R9_CELL_END',index=c['index'],instance=c['instance'],method=c['method'],status=status,completed=s['completed_count'],expected=c['expected_job_count'],mean_jct=s.get('mean_jct'),passed=sum(x['status']=='COMPLETE_PASS' for x in matrix['cells']),formal_elapsed=time.monotonic()-b.data['formal_start_monotonic'],formal_left=b.formal_left())),flush=True)
        if c['index']<=20 and c['index']%2==0:
            pair=matrix['cells'][c['index']-2:c['index']]
            if all(x['status']=='COMPLETE_PASS' for x in pair):base=next(x for x in pair if x['method']=='SIA-SMART-P');ours=next(x for x in pair if x['method']=='CAPRA-CoPack');print(json.dumps(dict(event='R9_PAIR_COMPLETE',instance=c['instance'],Sia=base['summary']['mean_jct'],CoPack=ours['summary']['mean_jct'],improvement_percent=100*(base['summary']['mean_jct']-ours['summary']['mean_jct'])/base['summary']['mean_jct'])),flush=True)
    if b.formal_left()>91:
        old=list((RUN/'development/analysis').glob('attempt*')) if (RUN/'development/analysis').exists() else [];r=b.run('formal_analysis',[sys.executable,'-X','utf8','-B','scripts/analyze_copack_eval_r9.py'],RUN/'development/analysis'/f'attempt{len(old)+1:02d}',min(900,b.formal_left()));assert r['state']=='PASS'
    if b.formal_left()>61:
        old=list((RUN/'development/final_verify').glob('attempt*')) if (RUN/'development/final_verify').exists() else [];r=b.run('formal_delivery_verify',[sys.executable,'-X','utf8','-B','scripts/verify_copack_eval_r9.py','--record'],RUN/'development/final_verify'/f'attempt{len(old)+1:02d}',min(300,b.formal_left()));assert r['state']=='PASS'
    b.save();dump(RUN/'batch_completion.json',dict(status='ALL_24_COMPLETE_PASS' if all(c['status']=='COMPLETE_PASS' for c in matrix['cells']) else 'PARTIAL_DELIVERY',states={s:sum(c['status']==s for c in matrix['cells']) for s in {c['status'] for c in matrix['cells']}},formal_elapsed_seconds=time.monotonic()-b.data['formal_start_monotonic'],task_elapsed_seconds=time.monotonic()-b.data['task_start_monotonic'],all_owned_cleanup_zero=all(a.get('cleanup',{}).get('active_after_cleanup',0)==0 for a in b.data['attempts'])));print('R9_FIXED_BATCH_ENDED',flush=True)
if __name__=='__main__':main()
