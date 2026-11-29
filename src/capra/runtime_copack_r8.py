"""One actual GPU choose and commit; sealed G trace stays byte-identical."""
import time,json
from .placement_copack_r8 import select_copack,sealed_hash
from .runner_direct_r5 import live_snapshot,convert
from .placement_direct_r5 import gpu_contract,fingerprint
from .contracts import serialized
from .execution import commit_v2
from .runtime_direct_eval_r6 import advance_jobs
def decide(stage,jobs,now,current,locks,remaining,apps,nodes,response,costs,started,method):
    began=time.perf_counter();pre={j.name:dict(current_cluster=j.current_cluster,placement=list(j.placement),atomic_bsz=int(j.atomic_bsz),accum_steps=int(j.accum_steps)) for j in jobs if j.name in current};batch={k:{f:q[f] for f in ('atomic_bsz','accum_steps')} for k,q in pre.items()};live=live_snapshot(jobs);before_hash=sealed_hash(live);snapshot_seconds=time.perf_counter()-began
    before=time.perf_counter();witness,meta=stage.choose(jobs,now,current,locks,response);gpu_seconds=time.perf_counter()-before;assert live_snapshot(jobs)==live
    result=select_copack(witness,nodes,apps,response,current,locks,remaining,costs,started,pre,method);s=result.trace;assert live_snapshot(jobs)==live and gpu_contract(witness)==s['contract'];assert sealed_hash(s['g_trace'])==s['g_trace_hash']
    after_live=live_snapshot(jobs);qualified=time.perf_counter()
    if s['selected']=='P' and qualified>=s['placement_deadline']:
        s['P'].update(status='P_MERGE_BUDGET',online_eligible=False,budget_event=dict(phase='merge',boundary='before_commit',time=qualified,overrun_seconds=qualified-s['placement_deadline']));s['P_status']='P_MERGE_BUDGET';s['selected']='G';s['phi']=s['G_score']['phi'];result.allocations=result.guard_allocations
    s['commit_qualification_time']=qualified;s['contract_checks'].append(dict(where='BEFORE_COMMIT',fingerprint=s['contract_fingerprint'],state=s['contract_checks'][0]['state']));a=result.allocations;chosen=s['P']['score'] if s['selected']=='P' else s['G_score'];before=time.perf_counter();events,usage,pred=commit_v2(jobs,witness,a,nodes,current,locks,now,remaining,apps,costs,started);commit_seconds=time.perf_counter()-before
    for k in witness:
        for f in ('new_cost','existing_remaining','delay'):assert abs(pred[k][f]-chosen['jobs'][k][f])<1e-8
    return a,dict(plan=serialized(witness),lock_repaired_gpu_plan=serialized(witness),raw_sia_plan=meta.get('original_sia_plan',{}),gpu_stage=meta,gpu_stage_calls=1,commit_calls=1,selection=s,transitions=events,node_usage=usage,commit_predictions=pred,post_commit_remaining={j.name:float(j.rescale_time) for j in jobs if j.name in witness},pre_gpu=pre,batch_before=batch,pre_snapshot_seconds=snapshot_seconds,live_before_fingerprint=before_hash,live_after_candidate_fingerprint=sealed_hash(after_live),gpu_stage_seconds=gpu_seconds,commit_seconds=commit_seconds,decision_seconds=time.perf_counter()-began)
