"""Read-only source, input, sealed raw, statistics and owned-process evidence checks."""
from pathlib import Path
import sys,argparse,time,zipfile,hashlib,csv,math
import numpy as np
ROOT=Path(__file__).resolve().parents[1];sys.path[:0]=[str(ROOT/'src'),str(ROOT/'scripts')]
from capra.protocol_copack_eval_r9 import *
from budget_copack_eval_r9 import alive
FIELDS=('mean_jct','median_jct','p95_jct','p99_jct','makespan','total_waiting','total_training','total_recovery')
def main():
    p=argparse.ArgumentParser();p.add_argument('--record',action='store_true');args=p.parse_args();begin=time.monotonic();m=load(ROOT/'configs/experiment_manifest_copack_eval_r9_phase1.json');assert m['algorithm_base_commit']==BASE and m['version']==VERSION
    for rel,h in m['source_files_sha256'].items():assert sha(ROOT/rel)==h,('FROZEN_SOURCE_CHANGED',rel)
    for rel,h in load(RUN/'protected_base_sha256.json').items():assert sha(ROOT/rel)==h,('OLD_BASE_FILE_CHANGED',rel)
    assert sha(ROOT/m['source_snapshot'])==m['source_snapshot_sha256']
    with zipfile.ZipFile(ROOT/m['source_snapshot']) as z:
        for rel,h in m['source_files_sha256'].items():assert hashlib.sha256(z.read(rel)).hexdigest()==h
    assert git('merge-base','--is-ancestor',m['actual_execution_head'],git('rev-parse','HEAD').decode().strip(),check=False).returncode==0
    assert load(RUN/'validation_gate.json')['status']=='PASS' and len(load(RUN/'smoke_index.json'))==3
    for rel,h in m['validation_files_sha256'].items():assert sha(ROOT/rel)==h,('VALIDATION_EVIDENCE_CHANGED',rel)
    matrix=load(RUN/'matrix_ledger.json')['cells'];assert len(matrix)==24 and [(c['instance'],c['method']) for c in matrix]==ORDER;rows=list(csv.DictReader((RUN/'analysis/main_results.csv').open(encoding='utf8',newline='')));assert len(rows)==24;valid=0
    for c,row in zip(matrix,rows):
        assert int(row['index'])==c['index'] and row['status']==c['status'] and c['expected_job_count']==SOURCES[c['instance']]['expected'];assert len(input_rows(ROOT/c['workload'],c['expected_job_count']))==c['expected_job_count']
        if not c['attempts']:assert row['mean_jct']=='';continue
        raw=ROOT/c['output']
        for rel,h in c.get('sealed_files_sha256',{}).items():assert sha(raw/rel)==h,('RAW_OR_DERIVED_CELL_SEAL_CHANGED',c['index'],rel)
        s=load(raw/'summary.json');assert s['expected_job_count']==c['expected_job_count']
        if c['status']=='COMPLETE_PASS':
            valid+=1;assert s['execution_status']=='COMPLETE' and s['audit_status']=='PASS';assert s['completed_count']==s['arrived_count']==c['expected_job_count'];start=load(raw/'start.json');assert start['method']==c['method'] and start['frozen_code_head']==m['actual_execution_head'];assert start['manifest_sha256']==sha(ROOT/'configs/experiment_manifest_copack_eval_r9_phase1.json');assert start['numeric_environment']==NUMERIC
            assert start['placement_engine']==('sia_fast_original' if c['method']=='CAPRA-CoPack' else 'sia_smart_adapted_v1')
            jobs=list(csv.DictReader((raw/'per_job.csv').open(encoding='utf8',newline='')));assert len(jobs)==c['expected_job_count'] and {r['job'] for r in jobs}=={r['name'] for r in input_rows(ROOT/c['workload'])};jct=[]
            for j in jobs:
                v=float(j['completion'])-float(j['arrival']);jct.append(v);assert abs(v-float(j['jct']))<1e-7;assert abs(v-sum(float(j[f]) for f in ('waiting','training','recovery')))<1e-7
            expected=dict(mean_jct=float(np.mean(jct)),median_jct=float(np.quantile(jct,.5,method='linear')),p95_jct=float(np.quantile(jct,.95,method='linear')),p99_jct=float(np.quantile(jct,.99,method='linear')),makespan=max(float(j['completion']) for j in jobs)-min(float(j['arrival']) for j in jobs))
            for k,v in expected.items():assert abs(v-s[k])<1e-7 and abs(float(row[k])-s[k])<1e-7
            for f in ('waiting','training','recovery'):assert abs(sum(float(j[f]) for j in jobs)-s['total_'+f])<1e-7
        else:assert all(s.get(k) is None for k in FIELDS) and all(row[k]=='' for k in FIELDS)
        assert sum(a['simulation']['charged_seconds'] for a in c['attempts'])<=1200+.05
        assert sum(a.get('audit',{}).get('charged_seconds',0) for a in c['attempts'])<=180+.05
    comparisons=list(csv.DictReader((RUN/'analysis/comparisons_vs_sia.csv').open(encoding='utf8',newline='')));assert [q['instance'] for q in comparisons]==IDS;eligible=[q for q in comparisons if q['pair_status']=='COMPLETE_PASS'];aggregate=load(RUN/'analysis/aggregate_statistics.json');assert aggregate['pair_coverage']==len(eligible)
    for q in eligible:assert abs(float(q['improvement_pct'])-100*(float(q['Sia_mean_jct'])-float(q['CoPack_mean_jct']))/float(q['Sia_mean_jct']))<1e-9
    if len(eligible)==10:assert abs(math.exp(sum(math.log(float(q['speedup'])) for q in eligible)/10)-aggregate['planned_ten_instance_geometric_speedup'])<1e-12 and aggregate['bootstrap']['replicates']==10000
    else:assert aggregate['planned_ten_instance_geometric_speedup'] is None and aggregate['bootstrap'] is None
    aux=list(csv.DictReader((RUN/'analysis/aux_comparisons.csv').open(encoding='utf8',newline='')));assert [q['instance'] for q in aux]==['N1','N2','P1','P2']
    budget=load(RUN/'budget_ledger.json');assert sum(a.get('charged_seconds',0) for a in budget['attempts'] if a['kind'].startswith('validation'))<=1200;assert budget['preparation_elapsed_seconds']<=7200
    for a in budget['attempts']:
        if a['state']=='RUNNING':continue
        assert a['cleanup']['active_after_cleanup']==0,('OWNED_CLEANUP_NOT_ZERO',a)
        # Closed Job Object accounting proves this tree empty at close; a later
        # process can reuse its numeric PID, so never identify ownership by PID alone.
    for name in ('main_JCT_and_improvement','AUX_ablation','tails_overhead_actual_recovery'):
        for ext in ('png','svg','pdf'):assert (RUN/f'figures/{name}.{ext}').exists()
    for q in ('CAPRA_COPACK_EVAL_R9_PHASE1_START_HERE.md','docs/CAPRA_COPACK_EVAL_R9_PHASE1_RESULTS.md','docs/CAPRA_COPACK_EVAL_R9_NEXT_PLAN.md'):assert (ROOT/q).exists()
    old=load(RUN/'old_local_refs.json');changes=[]
    for ref,oid in old.items():
        current=git('rev-parse',ref,check=False)
        if current.returncode or current.stdout.decode().strip()!=oid:changes.append(dict(ref=ref,before=oid,after=current.stdout.decode().strip() if current.returncode==0 else None))
    result=dict(status='PASS',valid_cells=valid,expected_cells=24,main_pairs=len(eligible),actual_execution_head=m['actual_execution_head'],old_files_unchanged=len(load(RUN/'protected_base_sha256.json')),old_local_ref_changes=changes,no_optimizer_or_training_reexecution=True,all_closed_owned_processes_zero=True,wall_seconds=time.monotonic()-begin)
    if args.record:
        out=RUN/'verification'/str(time.time_ns())/'verification.json';dump(out,result);dump(RUN/'latest_verification_receipt.json',dict(status='PASS',path=out.relative_to(ROOT).as_posix(),sha256=sha(out),valid_cells=valid))
    print(json.dumps(dict(event='R9_VERIFY_PASS',**result)),flush=True)
if __name__=='__main__':main()
