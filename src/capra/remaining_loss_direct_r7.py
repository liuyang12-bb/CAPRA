"""Cost-only two-bin DP in the exact existing proportional completion domain.

No allocator, completion search, predecessor, or returned layout. Not a Phi/JCT bound.
"""
import math,time
from .contracts import Allocation
from .costs import transition
H=180.
ITEM_TOL=1e-9
def sum_tolerance(n):return 1e-7+n*ITEM_TOL

def remaining_loss(contract,nodes,apps,response,current,locks,remaining,costs,started,completion,U,budget_check=lambda:None):
    began=time.perf_counter();assert completion['feasible'];U=sorted(U)
    assert not set(U)&set(locks) and sorted(k for group in completion['groups'] for k in group['jobs'])==U
    nm={n.id:n for n in nodes};groups=[];total=0.;visits=0
    for group in completion['groups']:
        ids=sorted(group['effective_capacities']);jobs=sorted(group['jobs']);caps=group['effective_capacities'];allowed=group['allowed_nodes'];weights={}
        assert 1<=len(ids)<=2
        for k in jobs:
            budget_check();p=contract[k];weights[k]={}
            for nid in allowed[k]:
                budget_check();n=nm[nid];g=p['gpus'];cpu=g*n.cpu/n.gpus;ram=g*n.ram/n.gpus;rho=response.rho(apps[k],g,cpu,ram)
                a=Allocation(nid,p['gpu_type'],g,cpu,ram,rho);t=transition(k,a,current,locks,remaining,apps,costs,started)
                assert all(math.isfinite(t[f]) and t[f]>=0 for f in ('new_cost','existing_remaining','delay'))
                weights[k][nid]=dict(cpu=cpu,ram=ram,rho_prop=rho,transition=t,weight=rho*min(t['delay']/H,1.))
        # One scalar occupancy axis; the other occupancy is processed_gpu-x.
        dp={0:0.};processed=0;local_visits=0
        for k in jobs:
            budget_check();g=contract[k]['gpus'];new={}
            for x,value in dp.items():
                budget_check();local_visits+=1;y=processed-x
                if ids[0] in allowed[k] and x+g<=caps[ids[0]] and (len(ids)==1 or y<=caps[ids[1]]):
                    z=x+g;v=value+weights[k][ids[0]]['weight'];new[z]=min(new.get(z,math.inf),v)
                if len(ids)==2 and ids[1] in allowed[k] and x<=caps[ids[0]] and y+g<=caps[ids[1]]:
                    v=value+weights[k][ids[1]]['weight'];new[x]=min(new.get(x,math.inf),v)
            processed+=g;dp=new
        assert dp,'COST_DP_INFEASIBLE_AFTER_TRUE_CAN_FINISH'
        value=min(dp.values());assert math.isfinite(value) and value>=0;total+=value;visits+=local_visits
        groups.append(dict(gpu_type=group['gpu_type'],nodes=ids,jobs=jobs,effective_capacities=dict(caps),allowed_nodes=allowed,weights=weights,loss_lower_bound=value,dp_states_visited=local_visits))
    return dict(remaining_jobs=U,groups=groups,loss_lower_bound=total,dp_states_visited=visits,seconds=time.perf_counter()-began,sum_tolerance=sum_tolerance(len(U)),scope='Remaining recovery-weighted loss only in original proportional completion domain')
