"""Adapters only. Smart-P is the original R4 path; AUX/CoPack call original runtimes."""
import time
from .contracts import serialized
from .runner_direct_r5 import live_snapshot
from .placement_copack_r8 import sealed_hash
from .runtime_copack_r8 import decide as original_copack
from .runtime_direct_eval_r6 import decide_f,advance_jobs
from .identity import reference
from .placement_r4 import create_placement
from .execution import commit_v2
class CountingStage:
    def __init__(self,stage):self.base=stage;self.calls=0
    def choose(self,jobs,*args):
        before=live_snapshot(jobs);self.calls+=1;value=self.base.choose(jobs,*args);assert live_snapshot(jobs)==before,'GPU_STAGE_MUTATED_LIVE_JOB';return value
def decide(stage,jobs,now,current,locks,remaining,apps,nodes,response,costs,started,method):
    begin=time.perf_counter();before=live_snapshot(jobs);pre={j.name:dict(current_cluster=j.current_cluster,placement=list(j.placement),atomic_bsz=int(j.atomic_bsz),accum_steps=int(j.accum_steps)) for j in jobs if j.name in current};wrapped=CountingStage(stage)
    if method=='CAPRA-CoPack':a,r=original_copack(wrapped,jobs,now,current,locks,remaining,apps,nodes,response,costs,started,method)
    elif method=='SIA-SMART-AUX':
        a,r=decide_f(wrapped,jobs,now,current,locks,remaining,apps,nodes,response,costs,started)
        stable=r['selection']['f_reference']['output_plan'];assert all(x.node==stable[k]['node'] for k,x in a.items()),'AUX_REPLACED_FIXED_STABLE_NODE'
    elif method=='SIA-SMART-P':
        t=time.perf_counter();witness,meta=wrapped.choose(jobs,now,current,locks,response);gpu=time.perf_counter()-t;t=time.perf_counter();plan,ref=reference(witness,nodes,current,locks,remaining,apps,costs,started,response);ref_seconds=time.perf_counter()-t
        placement=create_placement(plan,nodes,apps,response,current,locks,remaining,costs,started,method=method,allocator_mode='none');a,s=placement.select(method);assert live_snapshot(jobs)==before
        t=time.perf_counter();events,usage,pred=commit_v2(jobs,plan,a,nodes,current,locks,now,remaining,apps,costs,started);commit_seconds=time.perf_counter()-t
        chosen=s['candidates'][0]
        for k in plan:
            for f in ('new_cost','existing_remaining','delay'):assert abs(pred[k][f]-chosen['score']['jobs'][k][f])<1e-8
        r=dict(plan=serialized(plan),lock_repaired_gpu_plan=serialized(witness),raw_sia_plan=meta.get('original_sia_plan',{}),reference=ref,gpu_stage=meta,gpu_stage_calls=1,commit_calls=1,selection=s,transitions=events,node_usage=usage,commit_predictions=pred,post_commit_remaining={j.name:float(j.rescale_time) for j in jobs if j.name in plan},gpu_stage_seconds=gpu,reference_seconds=ref_seconds,commit_seconds=commit_seconds,decision_seconds=time.perf_counter()-begin)
    else:raise ValueError(method)
    assert wrapped.calls==r['gpu_stage_calls']==r['commit_calls']==1
    r.setdefault('pre_gpu',pre);r.setdefault('batch_before',{k:{f:v[f] for f in ('atomic_bsz','accum_steps')} for k,v in pre.items()});r['actual_stage_choose_calls']=wrapped.calls;r['method']=method;r['gpu_stage'].setdefault('placement_engine','sia_fast_original' if method=='CAPRA-CoPack' else 'sia_smart_adapted_v1');r['inherited_decision_seconds']=r['decision_seconds'];r['adapter_seconds']=time.perf_counter()-begin;r['adapter_live_before_fingerprint']=sealed_hash(before);r['decision_seconds']=time.perf_counter()-begin
    return a,r
