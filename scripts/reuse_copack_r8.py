"""Qualify only R7 G four and R7-qualified R4 twelve. Read-only historical replay."""
from pathlib import Path
import sys,time,traceback
ROOT=Path(__file__).resolve().parents[1];sys.path[:0]=[str(ROOT/'src'),str(ROOT/'scripts')]
from capra.protocol_copack_r8 import *
from capra.audit_direct_guard_r7 import audit_records as audit_G
from capra.audit_direct_eval_r6 import audit_records as audit_R4,write_table
from verify_direct_guard_r7 import verify_sources
from verify_direct_eval_r6 import recorded_imports_owned
def main():
    began=time.monotonic();m=load(ROOT/'configs/experiment_manifest_copack_r8.json');old=load(ROOT/'configs/experiment_manifest_direct_guard_r7.json');error=None
    try:
        verify_sources(old) # metadata only, does not run or inspect GL selection logs
        assert old['actual_execution_head']=='d32239aa088727bfa75232322e24859fcc152679'
        for key in ('versions','numeric_environment','highs_wrapper_sha256','dependency_lock_sha256','solver'):assert m['environment'][key]==old['environment'][key]
    except Exception as e:error=repr(e)
    index=[];out=RUN/'historical_reuse'
    for scenario in dict.fromkeys(s for s,_ in ORDER):
        for method in ('CAPRA-Direct-G','SIA-SMART-P','CAPRA-FK','CAPRA'):
            isG=method=='CAPRA-Direct-G';d=ROOT/('runs/direct_guard_r7/CAPRA_V2_DIRECT_GUARD_R7' if isG else 'runs/pressure_r4/CAPRA_V2_PRESSURE_R4')/scenario/method
            if isG:d=d/'attempt01'
            dst=out/scenario/method;q=dict(scenario=scenario,method=method,display_method='CAPRA-FKR' if method=='CAPRA' else method,result_origin='REUSED_R7' if isG else 'REUSED_R4',source_delivery_commit=BASE if isG else R4,source_execution_head=None,source_directory=d.relative_to(ROOT).as_posix(),state='UNVERIFIED',reason=None)
            try:
                assert error is None,error;start=load(d/'start.json');stored=load(d/'summary.json');proc=load(d/'process.json');spec=next(c for c in m['cells'] if c['scenario']==scenario);recorded_imports_owned(start)
                for kind,key in (('workload','workload'),('cluster','cluster'),('responses','responses')):assert start['inputs'][kind]['relative']==spec[key] and start['inputs'][kind]['sha256']==INPUTS[spec[key]]
                if isG:
                    assert start['actual_execution_head']==old['actual_execution_head'];seal=load(d/'attempt_closure.json')['files_sha256']
                else:
                    prior=load(ROOT/'runs/direct_guard_r7/historical_reuse'/scenario/method/'reuse_eligibility.json');assert prior['state']=='ELIGIBLE';seal=prior['source_files_sha256'];q['prior_eligibility_sha256']=sha(ROOT/'runs/direct_guard_r7/historical_reuse'/scenario/method/'reuse_eligibility.json')
                for name,hashvalue in seal.items():assert sha(d/name)==hashvalue
                assert proc['exit_code']==0 and not proc['external_timeout'] and proc['cleanup']['active_after_cleanup']==0
                derived,jobs,nodes,checks=audit_G(d) if isG else audit_R4(d,historical=True)
                assert derived['completed_count']==derived['arrived_count']==derived['submitted_count']==80 and derived['execution_status']=='COMPLETE' and derived['audit_status']=='PASS'
                for key in ('mean_jct','median_jct','p95_jct','p99_jct','makespan','total_waiting','total_training','total_recovery'):assert abs(derived[key]-stored[key])<1e-7
                derived['result_origin']=q['result_origin'];dump(dst/'recomputed_summary.json',derived);dump(dst/'independent_audit.json',checks);write_table(dst/'per_job_recomputed.csv',jobs,list(jobs[0]))
                q.update(state='ELIGIBLE',reason='Fixed inputs, exact version/environment/fees/allocator/training/GPU and sealed raw resource, transition, recovery, rho-once, JCT replay passed',source_execution_head=start.get('actual_execution_head',start.get('base_commit')),source_version=start['version'],source_files_sha256={p.name:sha(p) for p in d.iterdir() if p.is_file()},source_input_hashes={k:x['sha256'] for k,x in start['inputs'].items()},source_fingerprint=start.get('source_fingerprint'),source_config_sha256=start.get('manifest_sha256'),independent_audit_sha256=sha(dst/'independent_audit.json'))
            except Exception as e:q.update(state='INCOMPATIBLE',reason=repr(e),traceback=traceback.format_exc())
            dump(dst/'reuse_eligibility.json',q);index.append(q);dump(out/'eligibility_index.json',index);print(json.dumps({k:q[k] for k in ('scenario','method','state','reason')}),flush=True)
    dump(out/'receipt.json',dict(status='FINISHED',eligible=sum(q['state']=='ELIGIBLE' for q in index),expected=16,wall_seconds=time.monotonic()-began,no_old_writes=True,no_historical_runs=True,no_GL_replay=True))
if __name__=='__main__':main()
