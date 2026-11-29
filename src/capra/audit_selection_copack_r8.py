"""Actual R8 outer audit; explicitly adapts only the sealed G candidate interface."""
import itertools
from .audit_pool_copack_r8 import verify_pool,h,canon,wire
from .audit_proxy_copack_r8 import verify_proxy
from .audit_guard_selection_r7 import audit_guard
from .audit_direct_eval_r6 import check_alloc
from .audit_direct_r5 import same_score,complete_better
from .audit_ram_r2 import verify_trace
from .audit_r4 import score,close
E=1e-9
STATES={'P_EMPTY_PLAN','P_UNSUPPORTED_SCOPE','P_NOT_STARTED_BUDGET','P_ENUMERATION_BUDGET','P_PROXY_BUDGET','P_EXACT_BUDGET','P_MERGE_BUDGET','P_COMPLETE'}
def audit_selection(r,nodes,apps,response,costs):
    s=r['selection'];p=s['P'];contract={k:{f:v[f] for f in ('name','gpu_type','gpus','nodes','atomic_bsz','accum_steps')} for k,v in sorted(r['plan'].items())};cur=r['current'];locks=r['locks'];rem=r['lock_remaining'];seen=set(r['started']);flat={a:next(iter(c.values())) if isinstance(c,dict) else c for a,c in costs.items()}
    assert s['contract']==contract and s['contract_fingerprint']==h(contract) and s['P_status']==p['status'] in STATES
    assert [x['where'] for x in s['contract_checks']]==['BEFORE_G','AFTER_G','AFTER_P','BEFORE_COMMIT']
    assert len({x['state'] for x in s['contract_checks']})==1 and all(x['fingerprint']==h(contract) for x in s['contract_checks'])
    assert h(s['g_trace'])==s['g_trace_hash'];assert s['placement_deadline']==s['placement_start']+5. and p['deadline']==s['placement_deadline'];assert s['recording_clock_calls']>0
    guard_candidate_audit_view=dict(r,method='CAPRA-Direct-G',selection=s['g_trace'],allocations=s['G_allocations'])
    ga=audit_guard(guard_candidate_audit_view,nodes,apps,response,costs);gs=score(ga,cur,locks,rem,apps,flat,seen);same_score(gs,s['G_score']);assert s['G_internal_winner']==s['g_trace']['selected']
    refs={}
    for t in p['types']:
        refs.update(verify_pool(t,contract,nodes,locks,apps,response))
    for key,ref in p['references'].items():
        assert key in refs
        for field in ('node','gpu_type','gpus','cpu','ram'):assert ref[field]==refs[key][field]
        close(ref['rho'],refs[key]['rho'])
    verify_proxy(p,r,nodes,apps,response,costs,r['method'])
    allocator=p.get('allocator');requests=p['exact_requests'];assert len(requests)<=24;traces=allocator['ram_traces'] if allocator else [];cache={};cold=hits=0
    for i,x in enumerate(requests):
        assert x['id']==i and x['end']>=x['start'];key=(x['node'],tuple(x['jobs']));assert x['cache_hit']==(key in cache)
        if key in cache:assert x['ram_trace_id']==cache[key];hits+=1
        else:assert x['ram_trace_id']==cold;cache[key]=cold;cold+=1
        t=traces[x['ram_trace_id']];assert t['node']==x['node'] and t['jobs']==x['jobs']
    if allocator:assert (allocator['ram_requests'],allocator['ram_calls'],allocator['ram_cache_hits'])==(len(requests),cold,hits)
    assert len(traces)==cold
    for i,t in enumerate(traces):
        assert t['trace_id']==i;verify_trace(t,nodes[t['node']],apps,response,locks);check_alloc({k:r['plan'][k] for k in t['jobs']},t['final'],nodes,apps,response,{k:v for k,v in locks.items() if k in t['jobs']})
    referenced=[]
    for t in p['types']:
        results=t.get('exact',[]);assert len(results)<=min(4,t.get('pool_count',0));assert sum(len(x['requests']) for x in results)<=min(4,t.get('pool_count',0))*len(t['nodes'])
        for i,x in enumerate(results):
            assert x['index']==i and x['mask']==t['top_masks'][i];row=t['ranked'][i];assert canon(x['canonical'])==canon(row['canonical']);groups=[(n,ids) for n,ids in row['canonical'] if ids];assert len(x['requests'])<=len(groups);a={}
            for req,(nid,ids) in zip(x['requests'],groups):
                z=requests[req];assert (z['node'],z['jobs'])==(nid,ids);part=traces[z['ram_trace_id']]['final'];assert not set(a)&set(part);a.update(part);referenced.append(req)
            if not x['complete']:continue
            assert len(x['requests'])==len(groups) and set(a)==set(t['jobs']) and a==x['allocations'];same_score(score(a,cur,locks,rem,apps,flat,seen),x['score'])
    assert referenced==list(range(len(requests)))
    combos=p['combinations'];assert len(combos)<=64;best=None;ba=None;winner=None
    if combos:
        lists=[t['exact'] for t in p['types']];expected=sorted(itertools.product(*lists),key=lambda xs:tuple(canon(x['canonical']) for x in xs))
        assert len(combos)<=len(expected)<=64
        for i,(raw,values) in enumerate(zip(combos,expected)):
            assert all(x['complete'] for x in values);assert raw['indices']==[x['index'] for x in values] and wire(raw['canonical'])==wire([x['canonical'] for x in values]);a={}
            for x in values:assert not set(a)&set(x['allocations']);a.update(x['allocations'])
            a={k:a[k] for k in sorted(a)};check_alloc(r['plan'],a,nodes,apps,response,locks);v=score(a,cur,locks,rem,apps,flat,seen)
            for k in ('phi','total_delay','total_new_cost','changes'):close(v[k],raw['score'][k])
            if best is None or complete_better(v,best):best=v;ba=a;winner=i
        assert p['chosen_combination']==winner
    if p['status']=='P_COMPLETE':
        assert len(p['types'])==len({n['gpu_type'] for n in nodes.values()}) and all(t['enumeration_complete'] and len(t['exact'])==min(4,t['pool_count']) and all(x['complete'] for x in t['exact']) for t in p['types'])
        assert len(combos)==len(expected) and p['online_eligible'] and p['complete_at']<p['deadline'] and p['qualified_at']<p['deadline'];assert p['allocations']==ba;same_score(best,p['score'])
    else:
        assert not p['online_eligible']
        if p['status']=='P_EMPTY_PLAN':assert not contract and not requests and not p['types']
        if p['status'].endswith('_BUDGET'):assert p['budget_event']['time']>=p['deadline']
    choose_p=p['status']=='P_COMPLETE' and complete_better(best,gs);assert s['selected']==('P' if choose_p else 'G');actual=ba if choose_p else ga
    assert actual==r['allocations'];close(s['phi'],(best if choose_p else gs)['phi']);assert s['phi']>=gs['phi']-E
    if choose_p:assert s['commit_qualification_time']<p['deadline']
    assert sum(s['timing'][k] for k in ('G','P'))<=r['decision_seconds']+1e-6
    return actual
