"""Independent two-coordinate min-cost occupancy audit; no production DP imports."""
import math
from .audit_direct_r5 import possible
from .audit_r4 import close

def pure_transition(k,a,current,locks,remaining,apps,costs,seen):
    old=current.get(k)
    if k in locks:
        assert a==locks[k]==old
        return dict(kind='locked',new_cost=0.,existing_remaining=float(remaining[k]),delay=float(remaining[k]),gpu_change=False)
    key=lambda x:None if x is None else tuple(x[f] for f in ('node','gpu_type','gpus'))
    if key(old)==key(a):return dict(kind='unchanged' if old==a else 'aux_update',new_cost=0.,existing_remaining=0.,delay=0.,gpu_change=False)
    fee=costs[apps[k]];fee=float(fee[a['gpu_type']] if isinstance(fee,dict) else fee)
    kind=('resume' if k in seen else 'start') if old is None else ('migration' if old['node']!=a['node'] else 'reconfigure')
    return dict(kind=kind,new_cost=fee,existing_remaining=0.,delay=fee,gpu_change=True)

def independent_cost(contract,nodes,apps,response,current,locks,remaining,costs,seen,layout,U):
    ok,caps=possible(contract,nodes,locks,response,layout,U)
    if not ok:return None,[]
    records=[];total=0.
    for typ in sorted({n['gpu_type'] for n in nodes.values()}):
        ids=sorted(nid for nid,n in nodes.items() if n['gpu_type']==typ);jobs=sorted(k for k in U if contract[k]['gpu_type']==typ);weights={};allowed={}
        for k in jobs:
            p=contract[k];g=p['gpus'];weights[k]={};allowed[k]=[]
            for nid in ids:
                n=nodes[nid];c=g*n['cpu']/n['gpus'];m=g*n['ram']/n['gpus'];ca=response.data['cpu_axis'];ma=response.data['ram_axis']
                if not(g<=caps[nid] and g<=n['gpus'] and ca[0]*g-1e-9<=c<=min(n['cpu'],ca[-1]*g)+1e-9 and ma[0]*g-1e-9<=m<=min(n['ram'],ma[-1]*g)+1e-9):continue
                rho=response.rho(apps[k],g,c,m);a=dict(node=nid,gpu_type=p['gpu_type'],gpus=g,cpu=c,ram=m,rho=rho);t=pure_transition(k,a,current,locks,remaining,apps,costs,set(seen))
                allowed[k].append(nid);weights[k][nid]=dict(cpu=c,ram=m,rho_prop=rho,transition=t,weight=rho*min(t['delay']/180.,1.))
        states={(0,0):0.}
        for k in jobs:
            new={};g=contract[k]['gpus']
            for (x,y),cost in states.items():
                for i,nid in enumerate(ids):
                    if nid not in allowed[k]:continue
                    point=(x+g,y) if i==0 else (x,y+g)
                    if point[0]<=caps[ids[0]] and point[1]<=(caps[ids[1]] if len(ids)==2 else 0):new[point]=min(new.get(point,math.inf),cost+weights[k][nid]['weight'])
            states=new
        assert states,'AUDIT_COST_DP_UNREACHABLE_AFTER_FEASIBILITY';value=min(states.values());total+=value
        records.append(dict(gpu_type=typ,nodes=ids,jobs=jobs,effective_capacities={nid:caps[nid] for nid in ids},allowed_nodes=allowed,weights=weights,loss_lower_bound=value))
    return total,records

def verify_loss(log,completion,contract,nodes,apps,response,current,locks,remaining,costs,seen,layout,U):
    assert completion['feasible'] and not set(U)&set(layout) and set(U)|set(layout)==set(contract)
    value,groups=independent_cost(contract,nodes,apps,response,current,locks,remaining,costs,seen,layout,U);assert value is not None
    assert log['remaining_jobs']==sorted(U) and len(log['groups'])==len(groups)
    assert log['sum_tolerance']==1e-7+len(U)*1e-9
    for actual,expected,source in zip(log['groups'],groups,completion['groups']):
        for field in ('gpu_type','nodes','jobs','effective_capacities','allowed_nodes'):assert actual[field]==expected[field]
        assert source['effective_capacities']==expected['effective_capacities'] and source['allowed_nodes']==expected['allowed_nodes']
        for k,ws in expected['weights'].items():
            assert set(ws)==set(actual['weights'][k])
            for nid,w in ws.items():
                raw=actual['weights'][k][nid]
                for field in ('cpu','ram','rho_prop','weight'):close(raw[field],w[field])
                assert raw['transition']==w['transition']
        close(actual['loss_lower_bound'],expected['loss_lower_bound'])
    assert abs(log['loss_lower_bound']-value)<=1e-7+len(U)*1e-9
    assert log['dp_states_visited']==sum(g['dp_states_visited'] for g in log['groups']) and log['seconds']>=0
    return value
