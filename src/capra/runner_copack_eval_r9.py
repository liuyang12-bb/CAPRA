"""Fresh process per logical cell. Real method labels; audited separately under own cap."""
from pathlib import Path
import sys,os,time,json,gzip,argparse,csv,random,traceback,platform
from decimal import Decimal
from collections import Counter
import numpy as np
import scipy,cvxpy
from .protocol_copack_eval_r9 import *
from .contracts import Node,serialized
from .upstream import Job,APPLICATIONS,import_audit
from .gpu_stage import GpuStage
from .gpu_stage_r3 import SmartGpuStage
from .response_v2 import V2Responses
from .costs import application_costs
from .runtime_copack_eval_r9 import decide,advance_jobs
from .protocol_copack_r8 import StopTracker
from .runner_direct_r5 import convert
from .inputs import describe
def run(manifest,cell,output,deadline_monotonic,stop_file,smoke=False,input_path=None,method=None,expected=None,max_rounds=6000):
    begin=time.perf_counter();out=Path(output).resolve();assert out.is_relative_to(RUN) and not out.exists();out.mkdir(parents=True)
    assert {k:os.environ.get(k) for k in NUMERIC}==NUMERIC
    if smoke:
        assert 1<=expected<=8 and method in METHODS and max_rounds<=30;spec=dict(index=None,instance='DEVELOPMENT_SMOKE',scenario='DEVELOPMENT_SMOKE',method=method,expected_job_count=expected,workload=Path(input_path).resolve().relative_to(ROOT).as_posix(),cluster=CLUSTER,responses=RESPONSE);m=None;phase='SMOKE'
    else:
        m=load(manifest);assert m['version']==VERSION and m['algorithm_base_commit']==BASE;spec=next(c for c in m['cells'] if c['index']==cell);method=spec['method'];expected=spec['expected_job_count'];phase='FORMAL';assert max_rounds==6000
        for p,h in m['source_files_sha256'].items():assert sha(ROOT/p)==h,('FROZEN_SOURCE_CHANGED',p)
        assert sha(ROOT/m['source_snapshot'])==m['source_snapshot_sha256'];assert git('merge-base','--is-ancestor',m['actual_execution_head'],git('rev-parse','HEAD').decode().strip(),check=False).returncode==0
    rows=input_rows(ROOT/spec['workload'],expected);random.seed(0);np.random.seed(0);nodes=[Node(**n) for n in load(ROOT/spec['cluster'])];response=V2Responses(ROOT/spec['responses'],neutral=False);types=list(dict.fromkeys(n.gpu_type for n in nodes))
    jobs=[Job(r['name'],{t:APPLICATIONS[t][r['application']] for t in types},float(r['time']),target_num_replicas=int(Decimal(r['num_replicas'])),target_batch_size=int(Decimal(r['batch_size']))) for r in rows];assert len(jobs)==expected
    stage=(GpuStage if method=='CAPRA-CoPack' else SmartGpuStage)(nodes,60,uniform_costs=True);costs=application_costs(jobs);imports=import_audit();imports['ROOT']=str(ROOT.resolve());inputs={kind:describe(ROOT/spec[key]) for kind,key in (('workload','workload'),('cluster','cluster'),('responses','responses'))};fingerprint=digest(dict(inputs=inputs,source=m['source_fingerprint'] if m else 'UNFROZEN_DEVELOPMENT_SMOKE'))
    start=dict(version=VERSION,phase=phase,method=method,instance=spec['instance'],scenario=spec['instance'],algorithm_base_commit=BASE,actual_execution_head=git('rev-parse','HEAD').decode().strip(),frozen_code_head=m['actual_execution_head'] if m else None,manifest_path=Path(manifest).resolve().relative_to(ROOT).as_posix() if m else None,manifest_sha256=sha(manifest) if m else None,source_snapshot=m['source_snapshot'] if m else None,source_snapshot_sha256=m['source_snapshot_sha256'] if m else None,source_fingerprint=m['source_fingerprint'] if m else None,provenance_fingerprint=fingerprint,inputs=inputs,jobs_loaded_count=expected,expected_job_count=expected,original_request_count=len(rows),unique_job_names=len(set(j.name for j in jobs)),max_jobs=None,max_rounds=max_rounds,interval=60,horizon=180,seed=0,neutral=False,arrival_scale=1.0,time_shift=0,requested_batch_preserved=True,costs=costs,numeric_environment=NUMERIC,python=platform.python_version(),numpy=np.__version__,scipy=scipy.__version__,cvxpy=cvxpy.__version__,solver='CVXPY SCIPY/HiGHS time_limit10 mip_rel_gap1e-4 threads1',dependency_lock_sha256=sha(ROOT/'requirements_v2.lock.txt'),import_audit=imports,placement_engine='sia_fast_original' if method=='CAPRA-CoPack' else 'sia_smart_adapted_v1',allocator_mode='none' if method=='SIA-SMART-P' else 'ram_slack_v1',smart_provenance=load(ROOT/'docs/CAPRA_R3_SMART_PROVENANCE.json'),decision_wall_added_to_JCT=False,submitted_definition='original submission_time<=observed simulated end; arrived_count synonymous; expected/loaded are all input rows',deadline_monotonic=deadline_monotonic,start_utc=utc(),command=[sys.executable,*sys.argv]);dump(out/'start.json',start)
    now=0.;rounds=0;current={};tracker=StopTracker();status='MAX_ROUNDS';training_started=False;last_heartbeat=begin
    try:
        with gzip.open(out/'events.jsonl.gz','wt',encoding='utf8') as log:
            for rid in range(max_rounds):
                if time.monotonic()>=deadline_monotonic or Path(stop_file).exists():status='CELL_TIMEOUT';break
                active={j.name:j for j in jobs if j.completion_time is None};current={k:a for k,a in current.items() if k in active};locks={k:a for k,a in current.items() if active[k].rescale_time>EPS};remaining={k:float(active[k].rescale_time) for k in locks};apps={j.name:j.app_name for j in jobs};started={j.name for j in jobs if j.num_restarts is not None};eligible=[j for j in jobs if j.submission_time<=now and j.completion_time is None]
                a,r=decide(stage,jobs,now,current,locks,remaining,apps,nodes,response,costs,started,method);executions=advance_jobs(jobs,a,now,60);training_started=training_started or any(e['training']>0 for e in executions);completed=sum(j.completion_time is not None for j in jobs);now+=60;rounds+=1
                selected={t:dict(count=sum(p['gpu_type']==t for p in r['plan'].values()),applications=dict(Counter(apps[k] for k,p in r['plan'].items() if p['gpu_type']==t))) for t in types}
                r.update(version=VERSION,phase=phase,round=rid,time=now-60,interval=60,current=serialized(current),locks=serialized(locks),lock_remaining=remaining,started=sorted(started),allocations=serialized(a),executions=executions,completed=completed,total=expected,provenance_fingerprint=fingerprint,eligible_active_count=len(eligible),eligible_active_applications=dict(Counter(j.app_name for j in eligible)),eligible_active_count_by_gpu_type={t:len(eligible) for t in types},selected_by_gpu_type=selected,fallbacks=([dict(reason=r['selection']['P_status'])] if method=='CAPRA-CoPack' and r['selection']['P_status'] not in ('P_COMPLETE','P_EMPTY_PLAN') else []))
                log.write(json.dumps(r,ensure_ascii=False,default=convert)+'\n');log.flush();current=a
                progress=dict(instance=spec['instance'],method=method,round=rid,completed=completed,total=expected,arrived=sum(j.submission_time<=now for j in jobs),simulated_seconds=now,wall_seconds=time.perf_counter()-begin,last_decision_seconds=r['decision_seconds'],P_status=r['selection'].get('P_status','NOT_COPACK'),training_started=training_started);dump(out/'progress.json',progress)
                if rid%20==0 or completed==expected or time.perf_counter()-last_heartbeat>=50:print(json.dumps(progress),flush=True);last_heartbeat=time.perf_counter()
                if completed==expected:status='ALL_COMPLETE';break
                stop=tracker.update(now>=max(j.submission_time for j in jobs),executions,r['decision_seconds'])
                if stop:status=stop;break
    except Exception as e:
        status='IMPLEMENTATION_ERROR';dump(out/'failure.json',dict(error=repr(e),traceback=traceback.format_exc(),training_started=training_started,copack_diagnostic=getattr(e,'copack_diagnostic',None),direct_diagnostic=getattr(e,'direct_diagnostic',None)))
    dump(out/'termination.json',dict(status=status,rounds=rounds,completed=sum(j.completion_time is not None for j in jobs),expected_job_count=expected,total=expected,submitted_count=sum(j.submission_time<=now for j in jobs),arrived_count=sum(j.submission_time<=now for j in jobs),simulated_seconds=now,wall_seconds=time.perf_counter()-begin,training_started=training_started,execution_status='COMPLETE' if status=='ALL_COMPLETE' else 'FAILED' if status=='IMPLEMENTATION_ERROR' else 'PARTIAL',end_utc=utc()));print('R9_SIMULATION_ENDED',status,rounds,flush=True)
    return 1 if status=='IMPLEMENTATION_ERROR' else 0
def main():
    p=argparse.ArgumentParser();p.add_argument('--manifest');p.add_argument('--cell',type=int);p.add_argument('--output',required=True);p.add_argument('--deadline-monotonic',type=float,required=True);p.add_argument('--stop-file',required=True);p.add_argument('--smoke',action='store_true');p.add_argument('--input-path');p.add_argument('--method');p.add_argument('--expected',type=int);p.add_argument('--max-rounds',type=int,default=6000);args=p.parse_args()
    try:return run(**vars(args))
    except Exception as e:
        out=Path(args.output);out.mkdir(parents=True,exist_ok=True);dump(out/'failure.json',dict(stage='STARTUP',error=repr(e),traceback=traceback.format_exc(),training_started=False));raise
if __name__=='__main__':raise SystemExit(main())
