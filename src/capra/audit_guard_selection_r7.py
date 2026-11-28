"""Versioned guard audit using only pure arithmetic and recorded allocator traces."""
from .audit_construction_r7 import audit_construction
from .audit_direct_eval_r6 import check_alloc
from .audit_r4 import score,stable,close
from .audit_direct_r5 import same_score,complete_better
from .audit_ram_r2 import verify_trace
from .audit_loss_direct_r7 import pure_transition

def retained_layout(p,nodes,apps,response,current,locks,remaining,costs,seen):
    def reserve(layout):
        use={nid:[0,0.,0.] for nid in nodes};alloc={}
        for k,nid in layout.items():
            n=nodes[nid];g=p[k]['gpus'];c=g*n['cpu']/n['gpus'];m=g*n['ram']/n['gpus']
            a=locks[k] if k in locks else dict(node=nid,gpu_type=p[k]['gpu_type'],gpus=g,cpu=c,ram=m,rho=response.rho(apps[k],g,c,m))
            ca=response.data['cpu_axis'];ma=response.data['ram_axis']
            if p[k]['gpu_type']!=n['gpu_type'] or not(ca[0]*g-1e-9<=a['cpu']<=min(n['cpu'],ca[-1]*g)+1e-9 and ma[0]*g-1e-9<=a['ram']<=min(n['ram'],ma[-1]*g)+1e-9):return None
            alloc[k]=a
            for i,f in enumerate(('gpus','cpu','ram')):use[nid][i]+=a[f]
        return alloc if all(all(v<=nodes[nid][f]+1e-7 for v,f in zip(u,('gpus','cpu','ram'))) for nid,u in use.items()) else None
    def can_add(layout,k,nid):return reserve(dict(layout,**{k:nid})) is not None
    def feasible(layout,U):
        for typ in sorted({n['gpu_type'] for n in nodes.values()}):
            ids=sorted(nid for nid,n in nodes.items() if n['gpu_type']==typ);free={nid:nodes[nid]['gpus']-sum(p[k]['gpus'] for k,n in layout.items() if n==nid) for nid in ids};states={(0,0)}
            for k in sorted(U):
                if p[k]['gpu_type']!=typ:continue
                new=set();g=p[k]['gpus']
                for x,y in states:
                    if can_add(layout,k,ids[0]) and x+g<=free[ids[0]]:new.add((x+g,y))
                    if len(ids)==2 and can_add(layout,k,ids[1]) and y+g<=free[ids[1]]:new.add((x,y+g))
                states=new
                if not states:return False
        return True
    layout={k:a['node'] for k,a in locks.items()}
    for k,x in sorted(p.items()):
        if k not in layout and k in current and (current[k]['gpu_type'],current[k]['gpus'])==(x['gpu_type'],x['gpus']):layout[k]=current[k]['node']
    if reserve(layout) is None:return None,'K_CURRENT_PROPORTIONAL_RESERVATION_INFEASIBLE'
    todo=sorted(set(p)-set(layout),key=lambda k:(-p[k]['gpus'],k))
    if not feasible(layout,todo):return None,'K_PINNED_GPU_FRAGMENTATION'
    while todo:
        k=todo.pop(0);options=[]
        for nid,n in nodes.items():
            if not can_add(layout,k,nid):continue
            trial=dict(layout,**{k:nid})
            if not feasible(trial,todo):continue
            a=reserve(trial)[k];delay=pure_transition(k,a,current,locks,remaining,apps,costs,seen)['delay'];free=n['gpus']-sum(p[j]['gpus'] for j,v in layout.items() if v==nid);options.append(((delay,free,nid),nid))
        if not options:return None,'K_NO_COMPLETE_DETERMINISTIC_EXTENSION'
        layout[k]=min(options)[1]
    return layout,None

def audit_guard(r,nodes,apps,response,costs):
    s=r['selection'];p=r['plan'];cur=r['current'];locks=r['locks'];rem=r['lock_remaining'];seen=set(r['started']);flat={k:next(iter(v.values())) if isinstance(v,dict) else v for k,v in costs.items()}
    assert s['direct_variant']==('R5' if r['method']=='CAPRA-Direct-G' else 'REMAINING_LOSS_LB_V1')
    assert r['live_before_fingerprint']==r['live_after_candidate_fingerprint'] and r['pre_snapshot_seconds']>=0
    f,k,c,d=s['candidates'];reference=s['f_reference']['output_plan'];expected,reason=retained_layout(reference,nodes,apps,response,cur,locks,rem,flat,seen)
    assert k['feasible']==(expected is not None)
    kt=s['k_trace'];assert kt['r_calls']==0
    ram=kt['allocator']['ram_traces']
    for i,t in enumerate(ram):assert t['trace_id']==i;verify_trace(t,nodes[t['node']],apps,response,locks)
    if expected is None:assert k['reason']==reason
    else:
        assert {j:a['node'] for j,a in k['mapping_before'].items()}==expected
        assert stable(k['mapping_before'],nodes,cur,locks,rem,apps,flat,seen)==k['allocations']
        check_alloc(p,k['allocations'],nodes,apps,response,locks);same_score(score(k['allocations'],cur,locks,rem,apps,flat,seen),k['score'])
        for nid,meta in k['quota'].items():assert ram[meta['ram_trace_id']]['final']=={j:a for j,a in k['mapping_before'].items() if a['node']==nid}
    why=None
    if not p:why='C_EMPTY_PLAN'
    elif set(p)!=set(cur):why='C_JOB_SET_CHANGED'
    else:
        for j,x in p.items():
            a=cur[j];q=r['pre_gpu'][j]
            if x['nodes']!=1:why='C_UNSUPPORTED_SINGLE_NODE';break
            if (x['gpu_type'],x['gpus'])!=(a['gpu_type'],a['gpus']):why='C_GPU_SHAPE_CHANGED';break
            if q['current_cluster']!=a['gpu_type'] or q['placement']!=[a['gpus']]:why='C_EXECUTION_SHAPE_CHANGED';break
            if (q['atomic_bsz'],q['accum_steps'])!=(x['atomic_bsz'],x['accum_steps']):why='C_BATCH_CHANGED';break
    assert c['feasible']==(why is None)
    if why is not None:assert c['reason']==why
    else:
        assert c['allocations']==cur;check_alloc(p,cur,nodes,apps,response,locks);same_score(score(cur,cur,locks,rem,apps,flat,seen),c['score'])
    guard=f
    for candidate in (k,c):
        if candidate['feasible'] and complete_better(candidate['score'],guard['score']):guard=candidate
    assert s['best_guard']==guard['label']
    winner=audit_construction(p,s,nodes,apps,response,cur,locks,rem,costs,seen)
    assert winner==r['allocations']
    state='D_NOT_STARTED_BUDGET' if s['D_status']=='D_NOT_STARTED_BUDGET' else ('D_ABORTED_BUDGET' if s['D_status']=='D_BUDGET' else ('COMPLETE_DIRECT_WIN' if s['selected']=='D' else 'COMPLETE_GUARD_WIN'))
    assert state==s['outcome']==s['reason']
    assert s['timing']['f_reference']+s['timing']['f_quota']+s['timing']['K']+s['timing']['C']+s['timing']['D']<=s['candidate_seconds']+1e-6
    return winner
