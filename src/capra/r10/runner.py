"""Fresh R10 experiment process; unchanged R9 adapter and R8 execution chain."""
from .common import *
import argparse,gzip,traceback,platform,sys
from collections import Counter
import numpy as np,scipy,cvxpy
from capra.contracts import Node,serialized
from capra.upstream import import_audit
from capra.gpu_stage import GpuStage
from capra.gpu_stage_r3 import SmartGpuStage
from capra.response_v2 import V2Responses
from capra.costs import application_costs
from capra.runtime_copack_eval_r9 import decide,advance_jobs
from capra.protocol_copack_r8 import StopTracker
from capra.runner_direct_r5 import convert
from capra.inputs import describe
def run(manifest,cell,output,deadline_monotonic,stop_file,smoke=False,max_rounds=6000):
    began=time.monotonic();m=load(manifest);spec=next(c for c in m['cells'] if c['index']==cell);method=spec['method'];out=Path(output).resolve();assert out.is_relative_to(RUN) and not out.exists();out.mkdir(parents=True);phase='SMOKE' if smoke else 'FORMAL';assert {k:os.environ.get(k) for k in NUMERIC}==NUMERIC
    assert m['version']==VERSION and m['baseline']==BASE and method in METHODS
    if smoke:assert 1<=max_rounds<=30
    else:
        assert max_rounds==6000
        for p,h in m['source_files_sha256'].items():assert sha(ROOT/p)==h,('FROZEN_SOURCE_CHANGED',p)
        assert sha(ROOT/m['source_snapshot'])==m['source_snapshot_sha256'];git('merge-base','--is-ancestor',m['execution_code_commit'],git('rev-parse','HEAD').decode().strip())
    rows=read_csv(ROOT/spec['workload']);assert len(rows)==len({q['name'] for q in rows})==80
    for key in ('workload','cluster','responses'):assert sha(ROOT/spec[key])==spec[key+'_sha256']
    random.seed(0);np.random.seed(0);nodes=[Node(**n) for n in load(ROOT/spec['cluster'])];jobs=make_jobs(rows,nodes);response=V2Responses(ROOT/spec['responses'],neutral=False);stage=(GpuStage if method=='CAPRA-CoPack' else SmartGpuStage)(nodes,60,uniform_costs=True);costs=application_costs(jobs);imports=import_audit();inputs={kind:describe(ROOT/spec[kind]) for kind in ('workload','cluster','responses')};fingerprint=digest(dict(inputs=inputs,source=m.get('source_fingerprint','DEVELOPMENT_NOT_FORMAL')))
    start=dict(version=VERSION,phase=phase,method=method,scenario=spec['scenario'],scenario_id=spec['scenario'],instance=spec['instance'],workload_seed=spec['seed'],runtime_seed=0,seed=0,cell_index=cell,r9_baseline=BASE,algorithm_base_commit=ALGORITHM,actual_execution_head=git('rev-parse','HEAD').decode().strip(),frozen_code_head=m.get('execution_code_commit'),source_fingerprint=m.get('source_fingerprint'),manifest_path=Path(manifest).resolve().relative_to(ROOT).as_posix(),manifest_sha256=sha(manifest),source_snapshot=m.get('source_snapshot'),source_snapshot_sha256=m.get('source_snapshot_sha256'),provenance_fingerprint=fingerprint,inputs=inputs,jobs_loaded_count=80,expected_job_count=80,original_request_count=80,unique_job_names=80,max_jobs=None,max_rounds=max_rounds,interval=60,horizon=180,neutral=False,arrival_scale=1.,time_shift=0,requested_batch_preserved=True,costs=costs,numeric_environment=NUMERIC,python=platform.python_version(),numpy=np.__version__,scipy=scipy.__version__,cvxpy=cvxpy.__version__,solver='CVXPY SCIPY/HiGHS time_limit10 mip_rel_gap1e-4 threads1',dependency_lock_sha256=sha(ROOT/'requirements_v2.lock.txt'),import_audit=imports,placement_engine='sia_fast_original' if method=='CAPRA-CoPack' else 'sia_smart_adapted_v1',allocator_mode='none' if method=='SIA-SMART-P' else 'ram_slack_v1',smart_provenance=load(ROOT/'docs/CAPRA_R3_SMART_PROVENANCE.json'),decision_wall_added_to_JCT=False,opportunity_analysis='Read-only derived after execution from actual selected contracts, current and locks; never influences production selection or5s budget',deadline_monotonic=deadline_monotonic,start_utc=utc(),command=[sys.executable,*sys.argv]);dump(out/'start.json',start);now=0.;current={};rounds=0;tracker=StopTracker();status='MAX_ROUNDS';training_started=False;last_beat=began
    try:
        with gzip.open(out/'events.jsonl.gz','wt',encoding='utf8') as f:
            for rid in range(max_rounds):
                if time.monotonic()>=deadline_monotonic or Path(stop_file).exists():status='CELL_TIMEOUT';break
                active={j.name:j for j in jobs if j.completion_time is None};current={k:a for k,a in current.items() if k in active};locks={k:a for k,a in current.items() if active[k].rescale_time>EPS};remaining={k:float(active[k].rescale_time) for k in locks};apps={j.name:j.app_name for j in jobs};started={j.name for j in jobs if j.num_restarts is not None};eligible=[j for j in jobs if j.submission_time<=now and j.completion_time is None]
                a,record=decide(stage,jobs,now,current,locks,remaining,apps,nodes,response,costs,started,method);executions=advance_jobs(jobs,a,now,60.);training_started=training_started or any(e['training']>0 for e in executions);now+=60.;rounds+=1;completed=sum(j.completion_time is not None for j in jobs);record.update(version=VERSION,phase=phase,round=rid,time=now-60,interval=60,current=serialized(current),locks=serialized(locks),lock_remaining=remaining,started=sorted(started),allocations=serialized(a),executions=executions,completed=completed,total=80,provenance_fingerprint=fingerprint,eligible_active_count=len(eligible),eligible_active_applications=dict(Counter(j.app_name for j in eligible)));f.write(json.dumps(record,ensure_ascii=False,default=convert)+'\n');f.flush();current=a
                progress=dict(event='R10_PROGRESS',scenario=spec['scenario'],seed=spec['seed'],method=method,round=rid,completed=completed,total=80,arrived=sum(j.submission_time<=now for j in jobs),simulated_seconds=now,wall_seconds=time.monotonic()-began,last_decision_seconds=record['decision_seconds'],P_status=record['selection'].get('P_status','NOT_COPACK'),training_started=training_started);dump(out/'progress.json',progress)
                if rid%10==0 or completed==80 or time.monotonic()-last_beat>=50:print(json.dumps(progress),flush=True);last_beat=time.monotonic()
                if completed==80:status='ALL_COMPLETE';break
                stop=tracker.update(now>=max(j.submission_time for j in jobs),executions,record['decision_seconds'])
                if stop:status=stop;break
    except Exception as e:status='IMPLEMENTATION_ERROR';dump(out/'failure.json',dict(error=repr(e),traceback=traceback.format_exc(),training_started=training_started,copack_diagnostic=getattr(e,'copack_diagnostic',None),direct_diagnostic=getattr(e,'direct_diagnostic',None)))
    dump(out/'termination.json',dict(status=status,rounds=rounds,completed=sum(j.completion_time is not None for j in jobs),expected_job_count=80,total=80,submitted_count=sum(j.submission_time<=now for j in jobs),arrived_count=sum(j.submission_time<=now for j in jobs),simulated_seconds=now,wall_seconds=time.monotonic()-began,training_started=training_started,execution_status='COMPLETE' if status=='ALL_COMPLETE' else 'FAILED' if status=='IMPLEMENTATION_ERROR' else 'PARTIAL',end_utc=utc()));print(json.dumps(dict(event='R10_SIMULATION_END',status=status,rounds=rounds,completed=sum(j.completion_time is not None for j in jobs))),flush=True);return 1 if status=='IMPLEMENTATION_ERROR' else 0
def main():
    p=argparse.ArgumentParser();p.add_argument('--manifest',required=True);p.add_argument('--cell',type=int,required=True);p.add_argument('--output',required=True);p.add_argument('--deadline-monotonic',type=float,required=True);p.add_argument('--stop-file',required=True);p.add_argument('--smoke',action='store_true');p.add_argument('--max-rounds',type=int,default=6000);a=p.parse_args()
    try:return run(**vars(a))
    except Exception as e:
        out=Path(a.output);out.mkdir(parents=True,exist_ok=True);dump(out/'failure.json',dict(stage='STARTUP',error=repr(e),traceback=traceback.format_exc(),training_started=False));raise
if __name__=='__main__':raise SystemExit(main())
