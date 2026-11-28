"""One GPU choose / commit; decision begins before required live snapshot."""
import time,json
from .placement_direct_guard_r7 import select_guard
from .runner_direct_r5 import live_snapshot,convert
from .placement_direct_r5 import gpu_contract,fingerprint
from .contracts import serialized
from .execution import commit_v2
from .runtime_direct_eval_r6 import advance_jobs

def decide(stage,jobs,now,current,locks,remaining,apps,nodes,response,costs,started,method):
    began=time.perf_counter()
    pre={j.name:dict(current_cluster=j.current_cluster,placement=list(j.placement),atomic_bsz=int(j.atomic_bsz),accum_steps=int(j.accum_steps)) for j in jobs if j.name in current}
    batch={k:{f:x[f] for f in ('atomic_bsz','accum_steps')} for k,x in pre.items()};live=live_snapshot(jobs);before_hash=fingerprint(json.loads(json.dumps(live,default=convert)));pre_seconds=time.perf_counter()-began
    before=time.perf_counter();witness,gpu_meta=stage.choose(jobs,now,current,locks,response);gpu_seconds=time.perf_counter()-before
    assert live_snapshot(jobs)==live,'GPU_STAGE_MUTATED_LIVE_JOB';contract=gpu_contract(witness)
    variant='R5' if method=='CAPRA-Direct-G' else 'REMAINING_LOSS_LB_V1';assert method in ('CAPRA-Direct-G','CAPRA-Direct-GL')
    a,s=select_guard(witness,nodes,apps,response,current,locks,remaining,costs,started,pre,variant)
    after_live=live_snapshot(jobs)
    assert after_live==live and gpu_contract(witness)==contract,'CANDIDATE_MUTATED_LIVE_OR_CONTRACT'
    after_hash=fingerprint(json.loads(json.dumps(after_live,default=convert)))
    s['contract_checks'].append(dict(where='BEFORE_COMMIT',fingerprint=fingerprint(contract)))
    before=time.perf_counter();events,usage,predictions=commit_v2(jobs,witness,a,nodes,current,locks,now,remaining,apps,costs,started);commit_seconds=time.perf_counter()-before
    chosen=next(c for c in s['candidates'] if c['label']==s['selected'])
    for k in witness:
        for field in ('new_cost','existing_remaining','delay'):assert abs(predictions[k][field]-chosen['score']['jobs'][k][field])<1e-8
    return a,dict(plan=serialized(witness),lock_repaired_gpu_plan=serialized(witness),raw_sia_plan=gpu_meta.get('original_sia_plan',{}),gpu_stage=gpu_meta,gpu_stage_calls=1,commit_calls=1,selection=s,transitions=events,node_usage=usage,commit_predictions=predictions,post_commit_remaining={j.name:float(j.rescale_time) for j in jobs if j.name in witness},pre_gpu=pre,batch_before=batch,pre_snapshot_seconds=pre_seconds,live_before_fingerprint=before_hash,live_after_candidate_fingerprint=after_hash,gpu_stage_seconds=gpu_seconds,commit_seconds=commit_seconds,decision_seconds=time.perf_counter()-began)
