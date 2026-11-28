"""Independent versioned R7 audit; direct copy of R5 mathematics, extended explicitly."""
from .audit_direct_r5 import FIELDS,EPS,CAP_EPS,digest,same_score,possible,node_better,complete_better
from .audit_r4 import score,stable,close
from .audit_ram_r2 import verify_trace
from .audit_loss_direct_r7 import verify_loss
def trial_better(a,b,variant):
    return node_better(dict(a,delta=a['Q']),dict(b,delta=b['Q'])) if variant=='REMAINING_LOSS_LB_V1' else node_better(a,b)
def audit_construction(witness,s,nodes,apps,response,current,locks,remaining,costs,started):
    costs={k:(next(iter(v.values())) if isinstance(v,dict) else v) for k,v in costs.items()}
    contract={k:{f:p[f] for f in FIELDS} for k,p in sorted(witness.items())}
    assert contract==s['contract'] and digest(contract)==s['contract_fingerprint']
    assert [x['where'] for x in s['contract_checks'][:2]]==['BEFORE_GUARDS_DIRECT','AFTER_GUARDS_DIRECT']
    assert all(x['fingerprint']==digest(contract) for x in s['contract_checks'])
    assert s['identity_scope']=='F_ONLY_REFERENCE; D_PHYSICAL_IDS_UNCHANGED'
    assert s['horizon']==180 and s['D_status'] in ('COMPLETE','D_BUDGET','D_NOT_STARTED_BUDGET')
    def sc(a):return score(a,current,locks,remaining,apps,costs,set(started))
    def alloc(a,ids):
        assert set(a)==set(ids);use={n:[0.,0.,0.] for n in nodes}
        for k,x in a.items():
            n=nodes[x['node']];p=contract[k];g=p['gpus'];ca=response.data['cpu_axis'];ma=response.data['ram_axis']
            assert p['nodes']==1 and (x['gpu_type'],x['gpus'])==(p['gpu_type'],g) and x['gpu_type']==n['gpu_type']
            assert ca[0]*g-1e-9<=x['cpu']<=min(n['cpu'],ca[-1]*g)+1e-9
            assert ma[0]*g-1e-9<=x['ram']<=min(n['ram'],ma[-1]*g)+1e-9
            close(x['rho'],response.rho(apps[k],g,x['cpu'],x['ram']))
            if k in locks:assert x==locks[k]
            else:assert x['rho']>=response.rho(apps[k],g,g*n['cpu']/n['gpus'],g*n['ram']/n['gpus'])-EPS
            for i,f in enumerate(('gpus','cpu','ram')):use[x['node']][i]+=x[f]
        for nid,u in use.items():assert all(x<=nodes[nid][f]+CAP_EPS for x,f in zip(u,('gpus','cpu','ram')))
    traces=s['allocation_traces'];ram=s['allocator']['ram_traces']
    assert len(traces)==len(ram)==s['counts']['cold_solves']
    for i,t in enumerate(traces):
        assert t['id']==i and t['jobs']==sorted(t['allocations']) and t['ram_trace_id']==i
        assert all(x['node']==t['node'] for x in t['allocations'].values())
        alloc(t['allocations'],t['jobs']);same_score(sc(t['allocations']),t['score'])
        assert ram[i]['trace_id']==i and ram[i]['final']==t['allocations']
        verify_trace(ram[i],nodes[t['node']],apps,response,locks)
    requests=s['solve_requests'];keys={};hits=0
    for r in requests:
        k=(r['node'],tuple(r['jobs']));assert r['jobs']==sorted(r['jobs'])
        warm=k in keys;assert r['cache_hit']==warm;hits+=warm
        if not warm:keys[k]=len(keys)
        assert r['trace_id']==keys[k];t=traces[r['trace_id']];assert (t['node'],t['jobs'])==(r['node'],r['jobs'])
    M=len(contract)-len(locks);N=len(nodes);counts=s['counts'];ast=s['allocator']
    assert len(requests)==counts['solve_requests']==ast['ram_requests']<=2*M+2*N
    assert hits==counts['cache_hits']==ast['ram_cache_hits'] and len(keys)==ast['node_calls']
    assert sum(r['phase']=='D_AFTER' for r in requests)<=2*M
    assert counts['solve_request_bound']==2*M+2*N and counts['D_after_request_bound']==2*M
    assert counts['response_queries']==counts['response_hits']+counts['response_misses'] and counts['response_misses']>=0
    ref=s['f_reference'];assert ref['input_witness']==witness
    prop={}
    for k,p in witness.items():
        n=nodes[p['node']];g=p['gpus'];c=n['cpu']*g/n['gpus'];m=n['ram']*g/n['gpus']
        prop[k]=locks[k] if k in locks else dict(node=n['id'],gpu_type=p['gpu_type'],gpus=g,cpu=c,ram=m,rho=response.rho(apps[k],g,c,m))
    assert ref['details']['before']==prop
    expected=stable(prop,nodes,current,locks,remaining,apps,costs,set(started))
    assert expected==ref['details']['after']
    assert set(ref['output_plan'])==set(contract)
    for k,p in ref['output_plan'].items():
        assert all(p[f]==contract[k][f] for f in FIELDS) and p['node']==expected[k]['node']
    candidates=s['candidates'];assert [c['label'] for c in candidates]==['F','K','C','D'];f,d=candidates[0],candidates[-1];assert f['feasible']
    def combined(refs):
        a={}
        for nid,tid in refs.items():
            assert traces[tid]['node']==nid
            assert not set(a)&set(traces[tid]['allocations']);a.update(traces[tid]['allocations'])
        return a
    assert combined(f['trace_ids'])==f['allocations'];alloc(f['allocations'],contract);same_score(sc(f['allocations']),f['score'])
    assert all(f['allocations'][k]['node']==ref['output_plan'][k]['node'] for k in contract)
    close(ref['details']['mapping']['before_delay'],sc(prop)['total_delay']);close(ref['details']['mapping']['after_delay'],sc(expected)['total_delay'])
    prefix={k:a['node'] for k,a in sorted(locks.items())};refs={};dp=0;preferred_count=0
    def check(log,layout,left):
        nonlocal dp
        dp+=1;value,capacities=possible(contract,nodes,locks,response,layout,left)
        assert value==log['feasible'],'INDEPENDENT_CAN_FINISH'
        assert bool(log['reason'])
        if 'reservations' in log:
            for nid,r in log['reservations'].items():assert r['effective_gpus']==capacities[nid]
        return value
    if s['initial_check'] is not None:
        assert check(s['initial_check'],prefix,set(contract)-set(locks))
    init_requests=[r for r in requests if r['phase']=='LOCK_INITIAL']
    for r in init_requests:
        assert r['jobs']==sorted(k for k,n in prefix.items() if n==r['node']);refs[r['node']]=r['trace_id']
    assert [r['node'] for r in init_requests]==sorted(nodes)[:len(init_requests)]
    initial_todo=sorted(set(contract)-set(locks));ordering=[]
    for index,row in enumerate(s['ordering']):
        k=initial_todo[index];assert row['job']==k
        matching=sorted(n for n in nodes if nodes[n]['gpu_type']==contract[k]['gpu_type']);legal=[];pressures=[]
        assert [c['node'] for c in row['candidates']]==matching[:len(row['candidates'])]
        for c in row['candidates']:
            trial=dict(prefix);trial[k]=c['node'];ok=check(c['can_finish'],trial,set(initial_todo)-{k})
            if ok and 'pressure' in c:
                # Frozen-table joint preferred point; no allocator/placement invocation.
                from types import SimpleNamespace
                n=nodes[c['node']];cpu,mem=response.preferred(apps[k],contract[k]['gpus'],SimpleNamespace(**n));preferred_count+=1
                close(cpu,c['preferred_cpu']);close(mem,c['preferred_ram'])
                p=max(0,cpu/n['cpu']-contract[k]['gpus']/n['gpus'],mem/n['ram']-contract[k]['gpus']/n['gpus'])
                close(p,c['pressure']);legal.append(c['node']);pressures.append(p)
            elif ok:assert not row['complete'] and s['D_status']=='D_BUDGET'
        assert row['legal_nodes']==legal
        if row['complete']:
            assert len(row['candidates'])==len(matching) and pressures
            close(row['pressure'],max(pressures));ordering.append((len(legal),-contract[k]['gpus'],-round(max(pressures),12),k))
        else:assert index==len(s['ordering'])-1 and s['order'] is None
    if s['order'] is not None:
        assert len(ordering)==len(initial_todo) and s['order']==[x[-1] for x in sorted(ordering)]
        assert set(refs)==set(nodes)
    for index,step in enumerate(s['steps']):
        assert s['order'] is not None and step['job']==s['order'][index] and step['index']==index
        k=step['job'];matching=sorted(n for n in nodes if nodes[n]['gpu_type']==contract[k]['gpu_type']);options=[]
        assert [c['node'] for c in step['candidates']]==matching[:len(step['candidates'])]
        for c in step['candidates']:
            trial=dict(prefix);trial[k]=c['node'];ok=check(c['can_finish'],trial,s['order'][index+1:])
            if not ok:assert 'after_trace_id' not in c;continue
            if 'after_trace_id' not in c:
                assert not step['complete'] and s['D_status']=='D_BUDGET';continue
            if s['direct_variant']=='REMAINING_LOSS_LB_V1' and 'lookahead' not in c:
                assert not step['complete'] and s['D_status']=='D_BUDGET';continue
            before=traces[c['before_trace_id']];after=traces[c['after_trace_id']]
            assert c['before_trace_id']==refs[c['node']]
            assert before['jobs']==sorted(j for j,n in prefix.items() if n==c['node'])
            assert after['node']==c['node'] and after['jobs']==sorted(before['jobs']+[k])
            close(c['delta'],after['score']['phi']-before['score']['phi'])
            close(c['inserted_new_cost'],after['score']['jobs'][k]['new_cost'])
            assert c['keeps_current_node']==(k in current and current[k]['node']==c['node'])
            if s['direct_variant']=='REMAINING_LOSS_LB_V1':
                lb=verify_loss(c['lookahead'],c['can_finish'],contract,nodes,apps,response,current,locks,remaining,costs,started,trial,s['order'][index+1:])
                close(c['loss_lower_bound'],lb);close(c['Q'],c['delta']-lb)
            options.append(c)
        if step['complete']:
            assert len(step['candidates'])==len(matching) and options
            winner=options[0]
            for c in options[1:]:
                if trial_better(c,winner,s['direct_variant']):winner=c
            assert step['chosen_node']==winner['node'],'WRONG_NODE_DELTA_CHOICE'
            prefix[k]=winner['node'];refs[winner['node']]=winner['after_trace_id']
        else:
            assert step['chosen_node'] is None and index==len(s['steps'])-1 and s['D_status']=='D_BUDGET'
    assert prefix==s['prefix_layout'] and refs==s['prefix_trace_ids']
    assert counts['dp_checks']==dp and counts['preferred_queries']==preferred_count
    if s['D_status']=='COMPLETE':
        assert d['feasible'] and len(s['steps'])==M and set(prefix)==set(contract)
        assert combined(refs)==d['allocations'] and d['trace_ids']==refs
        assert {k:a['node'] for k,a in d['allocations'].items()}==prefix,'POST_D_IDENTITY'
        alloc(d['allocations'],contract);same_score(sc(d['allocations']),d['score'])
        close(d['score']['phi'],sum(traces[i]['score']['phi'] for i in refs.values()))
    else:
        assert not d['feasible'] and d['reason']==s['D_status'] and 'allocations' not in d and 'score' not in d
        assert s['selected'] in ('F','K','C') and s['candidate_seconds']>=s['budget_seconds']
        if s['D_status']=='D_NOT_STARTED_BUDGET':assert not s['steps'] and s['initial_check'] is None
    winner=f
    for c in candidates[1:]:
        if c['feasible'] and complete_better(c['score'],winner['score']):winner=c
    assert s['selected']==winner['label'];close(s['phi'],winner['score']['phi']);close(s['relative_to_F'],winner['score']['phi']-f['score']['phi'])
    assert s['relative_to_F']>=-EPS
    assert all(v>=0 for v in s['timing'].values());assert s['timing']['f_reference']+s['timing']['f_quota']+s['timing']['D']<=s['candidate_seconds']+1e-6
    close(s['budget_overrun_seconds'],max(0,s['candidate_seconds']-s['budget_seconds']))
    return winner['allocations']
