"""Shared F/K/C guard; one locks-only R5 D or remaining-loss lookahead D_L."""
import time,copy
from dataclasses import asdict
from .contracts import Allocation,JobGpuPlan,serialized,validate
from .costs import evaluate,EPS
from .placement_direct_r5 import DirectPlacement,PlacementBudget,better_complete
from .construct_lookahead_r7 import LookaheadPlacement
from .placement_r4 import create_placement
from .placement import CandidateInfeasible

def current_candidate(witness,nodes,apps,response,current,locks,remaining,costs,started,pre):
    def no(reason):return dict(label='C',feasible=False,reason=reason),None
    if not witness:return no('C_EMPTY_PLAN')
    if set(witness)!=set(current):return no('C_JOB_SET_CHANGED')
    for k,p in witness.items():
        a=current[k]
        if p.nodes!=1:return no('C_UNSUPPORTED_SINGLE_NODE')
        if (p.gpu_type,p.gpus)!=(a.gpu_type,a.gpus):return no('C_GPU_SHAPE_CHANGED')
        q=pre[k]
        if q['current_cluster']!=a.gpu_type or tuple(q['placement'])!=(a.gpus,):return no('C_EXECUTION_SHAPE_CHANGED')
        if (q['atomic_bsz'],q['accum_steps'])!=(p.atomic_bsz,p.accum_steps):return no('C_BATCH_CHANGED')
    a=dict(current);nm={n.id:n for n in nodes};validate(witness,a,nodes,locks)
    for k,x in a.items():
        n=nm[x.node];assert response.legal(x.gpus,x.cpu,x.ram,n),'C_PROFILE_DOMAIN'
        assert abs(x.rho-response.rho(apps[k],x.gpus,x.cpu,x.ram))<=1e-7,'C_RHO_MISMATCH'
        if k not in locks:assert x.rho>=response.rho(apps[k],x.gpus,n.cpu*x.gpus/n.gpus,n.ram*x.gpus/n.gpus)-EPS,'C_PROPORTIONAL_FLOOR'
    return dict(label='C',feasible=True,reason='C_EXACT_CURRENT',allocations=serialized(a),score=evaluate(a,current,locks,remaining,apps,costs,started,180.)),a

def select_guard(witness,nodes,apps,response,current,locks,remaining,costs,started,pre,variant,budget_seconds=5.,clock=time.perf_counter):
    assert variant in ('R5','REMAINING_LOSS_LB_V1')
    p=(DirectPlacement if variant=='R5' else LookaheadPlacement)(witness,nodes,apps,response,current,locks,remaining,costs,started,budget_seconds,clock)
    # Includes every mandatory guard, and is never reset before D.
    p.began=p.clock();hits,misses=response.hits,response.misses;p.unchanged('BEFORE_GUARDS_DIRECT');f,fa=p.prepare_f()
    before=p.clock();reference={k:JobGpuPlan(**x) for k,x in p.trace['f_reference']['output_plan'].items()}
    legacy=create_placement(reference,nodes,apps,response,current,locks,remaining,costs,started,method='CAPRA-FK',allocator_mode='ram_slack_v1')
    ka=None
    try:
        kc=legacy.retained();ka=kc['allocations'];k=dict(kc,allocations=serialized(ka))
    except CandidateInfeasible as error:k=dict(label='K',feasible=False,reason=str(error))
    kt=p.clock()-before;k_trace=dict(allocator=legacy.allocator.stats(),gpu_dp_checks=legacy.dp_checks,mapping_seconds=legacy.mapping_seconds,r_calls=legacy.r_calls)
    assert legacy.r_calls==0
    before=p.clock();c,ca=current_candidate(witness,nodes,apps,response,current,locks,remaining,costs,started,pre);ct=p.clock()-before
    guard=f;actual=fa
    for candidate,a in ((k,ka),(c,ca)):
        if candidate['feasible'] and better_complete(candidate['score'],guard['score']):guard,actual=candidate,a
    best_guard=guard['label'];d=None;da=None;before=p.clock()
    try:
        if p.clock()-p.began>=p.budget:p.trace['D_status']='D_NOT_STARTED_BUDGET'
        else:d,da=p.construct_d()
    except PlacementBudget:p.trace['D_status']='D_BUDGET'
    except Exception as error:
        p.trace['D_status']='IMPLEMENTATION_ERROR';error.direct_diagnostic=copy.deepcopy(p.trace);raise
    p.trace['timing'].update(D=p.clock()-before,K=kt,C=ct)
    if d is not None and better_complete(d['score'],guard['score']):guard,actual=d,da
    p.unchanged('AFTER_GUARDS_DIRECT');p.check_alloc(actual,True)
    s=p.trace;req=s['solve_requests'];M=len(witness)-len(locks);N=len(nodes)
    assert len(req)<=2*M+2*N and sum(r['phase']=='D_AFTER' for r in req)<=2*M
    s['counts'].update(solve_requests=len(req),cold_solves=len(s['allocation_traces']),cache_hits=sum(r['cache_hit'] for r in req),response_hits=response.hits-hits,response_misses=response.misses-misses,response_queries=response.hits+response.misses-hits-misses,solve_request_bound=2*M+2*N,D_after_request_bound=2*M)
    state='COMPLETE_DIRECT_WIN' if guard['label']=='D' else 'COMPLETE_GUARD_WIN'
    if s['D_status']=='D_NOT_STARTED_BUDGET':state='D_NOT_STARTED_BUDGET'
    elif s['D_status']=='D_BUDGET':state='D_ABORTED_BUDGET'
    s.update(candidates=[f,k,c,d if d is not None else dict(label='D',feasible=False,reason=s['D_status'])],selected=guard['label'],best_guard=best_guard,k_trace=k_trace,direct_variant=variant,phi=guard['score']['phi'],relative_to_F=guard['score']['phi']-f['score']['phi'],reason=state,outcome=state,horizon=180.,allocator=p.allocator.stats(),budget_seconds=p.budget,candidate_seconds=p.clock()-p.began)
    s['budget_overrun_seconds']=max(0.,s['candidate_seconds']-p.budget)
    assert guard['score']['phi']>=f['score']['phi']-EPS
    return actual,s
