"""Read-only final integrity/statistics/process checks; never replays optimizers."""
from pathlib import Path
import sys,argparse,zipfile,hashlib,math
ROOT=Path(__file__).resolve().parents[1];sys.path[:0]=[str(ROOT/'src'),str(ROOT/'scripts')]
from capra.r10.common import *
import numpy as np
FIELDS=('mean_jct','median_jct','p95_jct','p99_jct','makespan','total_waiting','total_training','total_recovery')
def main():
    parser=argparse.ArgumentParser();parser.add_argument('--record',action='store_true');args=parser.parse_args();began=time.monotonic();m=load(ROOT/'configs/experiment_manifest_copack_opportunity_r10.json');assert m['baseline']==BASE and m['algorithm']==ALGORITHM and m['version']==VERSION
    for p,h in load(RUN/'protected_baseline_sha256.json').items():assert sha(ROOT/p)==h,('OLD_BASELINE_CHANGED',p)
    for p,h in m['source_files_sha256'].items():assert sha(ROOT/p)==h,('FROZEN_SOURCE_CHANGED',p)
    assert sha(ROOT/m['source_snapshot'])==m['source_snapshot_sha256']
    with zipfile.ZipFile(ROOT/m['source_snapshot']) as z:
        for p,h in m['source_files_sha256'].items():assert hashlib.sha256(z.read(p)).hexdigest()==h
    git('merge-base','--is-ancestor',m['execution_code_commit'],git('rev-parse','HEAD').decode().strip())
    for p,h in m['validation_evidence_sha256'].items():assert sha(ROOT/p)==h,('VALIDATION_EVIDENCE_CHANGED',p)
    assert load(RUN/'validation/validation_gate.json')['status']=='PASS' and load(RUN/'mechanism/independent_audit.json')['status']=='PASS' and load(RUN/'preflight/preflight.json')['formal_gate'];matrix=load(RUN/'matrix_ledger.json')['cells'];assert len(matrix)==42 and [(c['instance'],c['method']) for c in matrix]==[(c['instance'],c['method']) for c in m['cells']];rs=read_csv(RUN/'analysis/main_results.csv');assert len(rs)==42;valid=0
    for c,row in zip(matrix,rs):
        assert c['status']==row['status'] and int(row['index'])==c['index'];assert all(sha(ROOT/c[k])==c[k+'_sha256'] for k in ('workload','cluster','responses'));assert len(read_csv(ROOT/c['workload']))==80
        if not c['attempts']:assert all(row[k]=='' for k in FIELDS);continue
        d=ROOT/c['output']
        for p,h in c['sealed_files_sha256'].items():assert sha(d/p)==h,('SEALED_CELL_CHANGED',c['index'],p)
        assert c['logical_wall_seconds']<=600;assert sum(a['simulation']['charged_seconds']+a.get('audit',{}).get('charged_seconds',0) for a in c['attempts'])<=600;s=load(d/'summary.json')
        if c['status']=='COMPLETE_PASS':
            valid+=1;assert s['execution_status']=='COMPLETE' and s['audit_status']=='PASS' and s['completed_count']==s['arrived_count']==80;start=load(d/'start.json');assert start['frozen_code_head']==m['execution_code_commit'] and start['manifest_sha256']==sha(ROOT/'configs/experiment_manifest_copack_opportunity_r10.json');assert start['numeric_environment']==NUMERIC and start['seed']==start['runtime_seed']==0 and start['workload_seed']==c['seed'];assert start['placement_engine']==('sia_fast_original' if c['method']=='CAPRA-CoPack' else 'sia_smart_adapted_v1');jobs=read_csv(d/'per_job.csv');assert len(jobs)==80 and {q['job'] for q in jobs}=={q['name'] for q in read_csv(ROOT/c['workload'])};jct=[]
            for q in jobs:
                v=float(q['completion'])-float(q['arrival']);assert abs(v-float(q['jct']))<1e-7 and abs(v-sum(float(q[k]) for k in ('waiting','training','recovery')))<1e-7;jct.append(v)
            expected=dict(mean_jct=float(np.mean(jct)),median_jct=float(np.quantile(jct,.5,method='linear')),p95_jct=float(np.quantile(jct,.95,method='linear')),p99_jct=float(np.quantile(jct,.99,method='linear')),makespan=max(float(q['completion']) for q in jobs)-min(float(q['arrival']) for q in jobs))
            for k,v in expected.items():assert abs(v-s[k])<1e-7 and abs(float(row[k])-v)<1e-7
            for k in ('waiting','training','recovery'):assert abs(sum(float(q[k]) for q in jobs)-s['total_'+k])<1e-7
        else:assert all(s.get(k) is None for k in FIELDS) and all(row[k]=='' for k in FIELDS)
    comparisons=read_csv(RUN/'analysis/comparisons.csv');assert len(comparisons)==42;main=matrix[:36];stats=load(RUN/'analysis/aggregate_statistics.json')
    for pair,ag in stats.items():
        baseline,method=pair.split(' -> ');qs=[q for q in comparisons if q['role']=='MAIN' and q['baseline']==baseline and q['method']==method and q['pair_status']=='COMPLETE_PASS'];assert len(qs)==ag['coverage']
        for q in qs:assert abs(float(q['improvement_pct'])-100*(float(q['baseline_mean_jct'])-float(q['method_mean_jct']))/float(q['baseline_mean_jct']))<1e-8
        if len(qs)==12 and all(c['status']=='COMPLETE_PASS' for c in main):assert abs(math.exp(sum(math.log(float(q['speedup'])) for q in qs)/12)-ag['planned_geometric_speedup'])<1e-12
        else:assert ag['planned_geometric_speedup'] is None
        assert (ag['bootstrap'] is not None)==all(c['status']=='COMPLETE_PASS' for c in main)
    b=load(RUN/'budget_ledger.json');clock=load(RUN/'task_clock.json')
    for k in ('task_start_monotonic','task_start_epoch','task_deadline_monotonic','task_deadline_epoch','preparation_deadline_monotonic','preparation_deadline_epoch'):assert b[k]==clock[k]
    assert b['preparation_elapsed_seconds']<=5400 and m['phase01_elapsed_seconds']<=2700
    for a in b['attempts']:
        if a['state']!='RUNNING':assert a['cleanup']['active_after_cleanup']==0
    for name in ('main_JCT_improvement','tails_recovery_overhead','boundary_controls','mechanism_M2'):
        for ext in ('png','svg','pdf'):assert (RUN/f'figures/{name}.{ext}').exists()
    old=load(RUN/'old_local_refs.json');changed=[]
    for ref,oid in old.items():
        try:actual=git('rev-parse',ref).decode().strip()
        except AssertionError:actual=None
        if oid!=actual:changed.append(dict(ref=ref,before=oid,after=actual))
    rec=dict(status='PASS',valid_cells=valid,total=42,original_R9_files_unchanged=len(load(RUN/'protected_baseline_sha256.json')),execution_code_commit=m['execution_code_commit'],old_local_ref_changes_observed_not_rolled_back=changed,owned_closed_process_trees_zero=True,no_optimizer_or_training_replay=True,wall_seconds=time.monotonic()-began)
    if args.record:
        out=RUN/'verification'/str(time.time_ns())/'verification.json';dump(out,rec);dump(RUN/'latest_verification_receipt.json',dict(path=out.relative_to(ROOT).as_posix(),sha256=sha(out),status='PASS'))
    print(json.dumps(dict(event='R10_VERIFY_PASS',**rec)),flush=True)
if __name__=='__main__':main()
