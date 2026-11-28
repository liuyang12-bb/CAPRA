"""At most 20 historical rows; pure R6/R4 raw replay, never an old writing audit."""
from pathlib import Path
import sys,time,csv,json,traceback
ROOT=Path(__file__).resolve().parents[1];sys.path[:0]=[str(ROOT/'src'),str(ROOT/'scripts')]
from capra.protocol_direct_guard_r7 import *
from capra.audit_direct_eval_r6 import audit_records as history_audit,write_table
from verify_direct_eval_r6 import verify_manifest as verify_R6_sources
def main():
    began=time.monotonic();m=load(ROOT/'configs/experiment_manifest_direct_guard_r7.json');m6=load(ROOT/'configs/experiment_manifest_direct_eval_r6.json');global_error=None
    try:
        verify_R6_sources(m6)
        for p,h in load(ROOT/'runs/direct_eval_r6/final_artifact_manifest.json')['files_sha256'].items():assert sha(ROOT/p)==h
        for key in ('versions','numeric_environment','highs_wrapper_sha256','dependency_lock_sha256','solver'):assert m['environment'][key]==m6['environment'][key]
    except Exception as e:global_error=repr(e)
    out=RUN/'historical_reuse';out.mkdir(exist_ok=True);index=[]
    for scenario in dict.fromkeys(s for s,_ in ORDER):
        for method in ('CAPRA-F-Only','CAPRA-Direct','SIA-SMART-P','CAPRA-FK','CAPRA'):
            is6=method in ('CAPRA-F-Only','CAPRA-Direct');dst=out/scenario/method;origin='REUSED_R6' if is6 else 'REUSED_R4';d=ROOT/('runs/direct_eval_r6/CAPRA_V2_DIRECT_EVAL_R6' if is6 else 'runs/pressure_r4/CAPRA_V2_PRESSURE_R4')/scenario/method
            if is6:d=d/'attempt01'
            q=dict(scenario=scenario,method=method,display_method='CAPRA-FKR' if method=='CAPRA' else method,state='UNVERIFIED',result_origin=origin,source_commit=BASE if is6 else R4,source_directory=d.relative_to(ROOT).as_posix(),reason=None)
            try:
                assert global_error is None,global_error;start=load(d/'start.json');summary=load(d/'summary.json');process=load(d/'process.json');spec=next(c for c in m['cells'] if c['scenario']==scenario)
                for kind,key in [('workload','workload'),('cluster','cluster'),('responses','responses')]:assert start['inputs'][kind]['relative']==spec[key] and start['inputs'][kind]['sha256']==INPUTS[spec[key]]
                if is6:
                    assert start['actual_execution_head']==m6['actual_execution_head']=='85d1c1b7c51f7d44f6abdfae5fe5663cc1d3c051'
                    assert process['state']=='PASS' and process['exit_code']==0 and not process['external_timeout'] and summary['execution_status']=='COMPLETE' and summary['audit_status']=='PASS'
                    for p,h in load(d/'attempt_closure.json')['files_sha256'].items():assert sha(d/p)==h
                else:
                    previous=load(ROOT/'runs/direct_eval_r6/historical_reuse'/scenario/method/'reuse_eligibility.json');assert previous['state']=='ELIGIBLE'
                    for p,h in previous['source_files_sha256'].items():assert sha(d/p)==h
                    assert process['exit_code']==0 and not process['external_timeout']
                assert process['cleanup']['active_after_cleanup']==0
                derived,jobs,nodes,checks=history_audit(d,historical=not is6);assert derived['completed_count']==derived['arrived_count']==derived['submitted_count']==80 and derived['execution_status']=='COMPLETE' and derived['audit_status']=='PASS'
                for name in ('mean_jct','p95_jct','p99_jct','makespan'):assert abs(derived[name]-summary[name])<1e-7
                dump(dst/'recomputed_summary.json',derived);dump(dst/'independent_audit.json',checks);write_table(dst/'per_job_recomputed.csv',jobs,list(jobs[0]))
                q.update(state='ELIGIBLE',reason='Exact fixed input/source/performance/fees/GPU/training/numeric environment, full raw resource/recovery/selection/JCT replay pass; guards did not truncate; wall not charged to JCT',source_version=start['version'],source_execution_head=start.get('actual_execution_head',start.get('base_commit')),source_files_sha256={p.name:sha(p) for p in d.iterdir() if p.is_file()})
            except Exception as e:q.update(state='INCOMPATIBLE',reason=repr(e),traceback=traceback.format_exc())
            dump(dst/'reuse_eligibility.json',q);index.append(q);dump(out/'eligibility_index.json',index);print(json.dumps(dict(scenario=scenario,method=method,state=q['state'])),flush=True)
    dump(out/'receipt.json',dict(status='FINISHED',eligible=sum(q['state']=='ELIGIBLE' for q in index),expected=20,wall_seconds=time.monotonic()-began,no_old_data_writes=True,no_history_training_runs=True))
if __name__=='__main__':main()
