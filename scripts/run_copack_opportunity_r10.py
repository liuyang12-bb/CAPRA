"""Frozen42-cell serial orchestration; 600s logical-cell cap including audit/cleanup."""
from pathlib import Path
import sys,argparse,gzip,shutil,zipfile
ROOT=Path(__file__).resolve().parents[1];sys.path[:0]=[str(ROOT/'src'),str(ROOT/'scripts')]
from capra.r10.common import *
from capra.r10.control import Budget
FIELDS=('mean_jct','median_jct','p95_jct','p99_jct','makespan','total_waiting','total_training','total_recovery')
def unverified(raw,c,status,reason,simulation):
    rs=read_csv(ROOT/c['workload']);stats={q['name']:dict(job=q['name'],application=q['application'],arrival=float(q['time']),completion=None,jct=None,waiting=0.,training=0.,recovery=0.,progress=0.,audit_status='UNVERIFIED_PREFIX') for q in rs};rounds=0;end=0.
    if (raw/'events.jsonl.gz').exists():
        try:
            with gzip.open(raw/'events.jsonl.gz','rt',encoding='utf8') as f:
                for line in f:
                    if not line.endswith('\n'):break
                    q=json.loads(line);rounds+=1;end=q['time']+60
                    for e in q['executions']:
                        st=stats[e['job']]
                        for k in ('waiting','training','recovery'):st[k]+=e[k]
                        st.update(completion=e['completion_time'],progress=e['progress_after'],jct=e['completion_time']-st['arrival'] if e['completion_time'] is not None else None)
        except (EOFError,gzip.BadGzipFile,ValueError):pass
    summary=dict(version=VERSION,method=c['method'],scenario=c['scenario'],workload_seed=c['seed'],status=status,reason=reason,expected_job_count=80,jobs_loaded_count=80 if (raw/'start.json').exists() else 0,arrived_count=sum(q['arrival']<=end for q in stats.values()),submitted_count=sum(q['arrival']<=end for q in stats.values()),completed_count=sum(q['completion'] is not None for q in stats.values()),censored_count=sum(q['completion'] is None for q in stats.values()),execution_status='FAILED' if status in ('IMPLEMENTATION_ERROR','COMPLETE_AUDIT_FAIL') else 'PARTIAL',audit_status=status,rounds=rounds,observed_prefix_totals={k:sum(q[k] for q in stats.values()) for k in ('waiting','training','recovery')},**{k:None for k in FIELDS});return summary,list(stats.values())
def seed0_gate(cells):
    twelve=cells[:12];by={f'E{i}':0 for i in range(1,5)};healthy=True
    for c in twelve:
        if c['status'] in ('IMPLEMENTATION_ERROR','COMPLETE_AUDIT_FAIL','AUDIT_TIMEOUT','NO_PROGRESS_STOP','CONTROL_OVERHEAD_STOP') or c.get('audit_status')!='PASS':healthy=False
        p=ROOT/c['output']/'independent_audit_attempt01/opportunity_summary.json'
        if p.exists():by[c['scenario']]+=load(p)['counts'].get('profile_complementary_type_rounds',0)
    result=dict(status='PASS' if healthy and all(by.values()) else 'STOP',all_twelve_attempted=all(c['attempts'] for c in twelve),healthy_independent_prefix_audits=healthy,actual_profile_complementary_type_rounds_by_scene=by,performance_or_P_winning_not_a_gate=True,ordinary_timeouts_with_audited_prefix_excluded_from_JCT_but_not_automatic_stop=True);dump(RUN/'seed0_gate.json',result);return result['status']=='PASS'
def main():
    p=argparse.ArgumentParser();p.add_argument('--manifest',default='configs/experiment_manifest_copack_opportunity_r10.json');p.add_argument('--resume',action='store_true');args=p.parse_args();b=Budget();m=load(ROOT/args.manifest);assert m['version']==VERSION and m['baseline']==BASE;assert load(RUN/'validation/validation_gate.json')['status']=='PASS' and load(RUN/'mechanism/independent_audit.json')['status']=='PASS' and load(RUN/'preflight/preflight.json')['formal_gate'];assert sha(ROOT/args.manifest)==load(RUN/'freeze_receipt.json')['manifest_sha256'];matrix=load(RUN/'matrix_ledger.json');cs=matrix['cells'];assert [(c['instance'],c['method']) for c in cs]==[(c['instance'],c['method']) for c in m['cells']]
    if any(c['attempts'] for c in cs):assert args.resume,'EXPLICIT_RESUME_REQUIRED'
    if args.resume:
        assert b.data['formal_start_monotonic'] is not None and b.simulation_left()>120 and any(not c['attempts'] for c in cs),'NO_UNSTARTED_OR_ORIGINAL_BUDGET_EXPIRED';rev=RUN/'closure_revisions'/str(time.time_ns());rev.mkdir(parents=True)
        with zipfile.ZipFile(rev/'prior_derived.zip','w',zipfile.ZIP_DEFLATED) as z:
            prior=[p for p in (RUN/'analysis').rglob('*') if p.is_file()]+[p for p in (RUN/'figures').rglob('*') if p.is_file()]+[RUN/'matrix_ledger.json',RUN/'budget_ledger.json']
            for q in prior:z.write(q,q.relative_to(ROOT).as_posix())
    b.formal();blocked=False
    for c in cs:
        if c['status']=='COMPLETE_PASS':
            for rel,h in c['sealed_files_sha256'].items():assert sha(ROOT/c['output']/rel)==h
            continue
        if c['attempts']:
            blocked=blocked or c['status'] in ('IMPLEMENTATION_ERROR','COMPLETE_AUDIT_FAIL');continue
        if blocked:c.update(reason='SHARED_CORRECTNESS_STOP');dump(RUN/'matrix_ledger.json',matrix);continue
        if c['index']==13 and not seed0_gate(cs):blocked=True;c.update(reason='SEED0_DATA_QUALITY_OR_OPPORTUNITY_GATE_STOP');dump(RUN/'matrix_ledger.json',matrix);continue
        if b.simulation_left()<120 or (RUN/'STOP_REQUEST.json').exists():c.update(status='NOT_STARTED_BUDGET',reason='FORMAL_CLOSURE_RESERVE_OR_USER_STOP');dump(RUN/'matrix_ledger.json',matrix);continue
        began=time.monotonic();raw=ROOT/c['output'];control=RUN/'control/formal'/f'{c["index"]:02d}';c.update(status='RUNNING',reason=None);dump(RUN/'matrix_ledger.json',matrix);cap=min(420,b.simulation_left());simfolder=control/'simulation_attempt01';deadline=time.monotonic()+cap-30;sim=b.run('formal_simulation',[sys.executable,'-X','utf8','-B','scripts/simulate_copack_opportunity_r10.py','--manifest',args.manifest,'--cell',str(c['index']),'--output',str(raw),'--deadline-monotonic',str(deadline),'--stop-file',str(simfolder/'cooperative_stop.json')],simfolder,cap,cell=c['index']);raw.mkdir(parents=True,exist_ok=True);shutil.copyfile(simfolder/'process.json',raw/'simulation_process.json');dump(raw/'stdout_link.json',dict(path=(simfolder/'stdout.log').relative_to(ROOT).as_posix(),sha256=sha(simfolder/'stdout.log')));c['attempts'].append(dict(attempt=1,simulation=sim))
        if not (raw/'termination.json').exists():dump(raw/'termination.json',dict(status='CELL_TIMEOUT' if sim['state']=='EXTERNAL_TIMEOUT' else 'IMPLEMENTATION_ERROR',rounds=None,completed=None,simulated_seconds=None,wall_seconds=sim['charged_seconds'],expected_job_count=80,generated_by_controller=True))
        term=load(raw/'termination.json');audit=None;aout=raw/'independent_audit_attempt01';remaining=min(600-(time.monotonic()-began)-15,b.left('formal'),b.left('task'))
        if (raw/'start.json').exists() and (raw/'events.jsonl.gz').exists() and remaining>31:audit=b.run('formal_audit',[sys.executable,'-X','utf8','-B','scripts/audit_copack_opportunity_r10.py','--directory',str(raw),'--output',str(aout)],control/'audit_attempt01',min(180,remaining),cell=c['index']);c['attempts'][-1]['audit']=audit
        accepted=audit is not None and audit['state']=='PASS' and (aout/'audit_complete.json').exists()
        if accepted:
            for rel,h in load(aout/'audit_complete.json')['files_sha256'].items():assert sha(aout/rel)==h
            s=load(aout/'summary.json');complete=term['status']=='ALL_COMPLETE' and s['audit_status']=='PASS' and s['completed_count']==80 and sim['state']=='PASS';status='COMPLETE_PASS' if complete else 'IMPLEMENTATION_ERROR' if term['status']=='IMPLEMENTATION_ERROR' else 'NO_PROGRESS_STOP' if term['status']=='NO_PROGRESS_30_ROUNDS' else 'CONTROL_OVERHEAD_STOP' if term['status']=='CONTROL_OVERHEAD_3X30S' else 'ROUND_LIMIT' if term['status']=='MAX_ROUNDS' else 'CELL_TIMEOUT';shutil.copyfile(aout/'per_job.csv',raw/'per_job.csv');shutil.copyfile(aout/'node_resources.csv',raw/'node_resources.csv');shutil.copyfile(aout/'independent_audit.json',raw/'independent_audit.json')
        else:
            status='IMPLEMENTATION_ERROR' if (raw/'failure.json').exists() else 'AUDIT_TIMEOUT' if audit is None or audit['state']=='EXTERNAL_TIMEOUT' else 'COMPLETE_AUDIT_FAIL';s,j=unverified(raw,c,status,term['status'],sim);table(raw/'per_job.csv',j);dump(raw/'independent_audit.json',dict(status=status,no_valid_audit_receipt=True))
        if status!='COMPLETE_PASS':assert all(s.get(k) is None for k in FIELDS)
        s.update(status=status,reason=term['status']);dump(raw/'summary.json',s);c.update(status=status,reason=term['status'],audit_status=s['audit_status'],completed_count=s['completed_count'],arrived_count=s['arrived_count'],censored_count=80-s['completed_count'],simulation_seconds=sim['charged_seconds'],audit_seconds=audit['charged_seconds'] if audit else 0,summary={k:s.get(k) for k in FIELDS});seals={q.relative_to(raw).as_posix():sha(q) for q in raw.rglob('*') if q.is_file() and q.name!='attempt_closure.json'};dump(raw/'attempt_closure.json',dict(files_sha256=seals,status=status,manifest_sha256=sha(ROOT/args.manifest)));c['sealed_files_sha256']={**seals,'attempt_closure.json':sha(raw/'attempt_closure.json')};c['logical_wall_seconds']=time.monotonic()-began;assert c['logical_wall_seconds']<=600;dump(RUN/'matrix_ledger.json',matrix);print(json.dumps(dict(event='R10_CELL_END',index=c['index'],scenario=c['scenario'],seed=c['seed'],method=c['method'],status=status,completed=s['completed_count'],expected=80,mean_JCT=s.get('mean_jct'),pass_count=sum(q['status']=='COMPLETE_PASS' for q in cs),logical_seconds=c['logical_wall_seconds'],formal_seconds=time.monotonic()-b.data['formal_start_monotonic'])),flush=True)
        if status in ('IMPLEMENTATION_ERROR','COMPLETE_AUDIT_FAIL'):blocked=True
        if c['index']%3==0:
            trip=cs[c['index']-3:c['index']]
            if all(q['status']=='COMPLETE_PASS' for q in trip):means={q['method']:q['summary']['mean_jct'] for q in trip};print(json.dumps(dict(event='R10_TRIPLE_END',scenario=c['scenario'],seed=c['seed'],means=means,CoPack_vs_Sia_pct=100*(means['SIA-SMART-P']-means['CAPRA-CoPack'])/means['SIA-SMART-P'],CoPack_vs_AUX_pct=100*(means['SIA-SMART-AUX']-means['CAPRA-CoPack'])/means['SIA-SMART-AUX'])),flush=True)
    if not (RUN/'seed0_gate.json').exists() and all(c['attempts'] for c in cs[:12]):seed0_gate(cs)
    if b.left('formal')>120:
        folders=list((RUN/'control/analysis').glob('attempt*')) if (RUN/'control/analysis').exists() else [];v=b.run('formal_analysis',[sys.executable,'-X','utf8','-B','scripts/analyze_copack_opportunity_r10.py'],RUN/'control/analysis'/f'attempt{len(folders)+1:02d}',min(900,b.left('formal')-60));assert v['state']=='PASS'
    if b.left('formal')>61:
        folders=list((RUN/'control/final_verify').glob('attempt*')) if (RUN/'control/final_verify').exists() else [];v=b.run('formal_final_verify',[sys.executable,'-X','utf8','-B','scripts/verify_copack_opportunity_r10.py','--record'],RUN/'control/final_verify'/f'attempt{len(folders)+1:02d}',min(300,b.left('formal')));assert v['state']=='PASS'
    b.save();dump(RUN/'batch_completion.json',dict(status='ALL42_COMPLETE_PASS' if all(c['status']=='COMPLETE_PASS' for c in cs) else 'PARTIAL_DELIVERY',states={state:sum(c['status']==state for c in cs) for state in {c['status'] for c in cs}},all_owned_cleanup_zero=all(a['cleanup']['active_after_cleanup']==0 for a in b.data['attempts']),formal_elapsed_seconds=time.monotonic()-b.data['formal_start_monotonic'],task_elapsed_seconds=time.monotonic()-b.data['task_start_monotonic']));print('R10_CONTROLLED_BATCH_ENDED',flush=True)
if __name__=='__main__':main()
