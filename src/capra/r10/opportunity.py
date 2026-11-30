"""Read-only selected-contract opportunity accounting, never a scheduling choice."""
from collections import Counter,defaultdict
from dataclasses import asdict,is_dataclass
import math
def wire(x):return {k:asdict(v) if is_dataclass(v) else v for k,v in x.items()}
def measure(plan,nodes,apps,response,locks,current):
    plan=wire(plan);locks=wire(locks);current=wire(current);out=[]
    for typ in sorted({n.gpu_type for n in nodes}):
        ns=sorted([n for n in nodes if n.gpu_type==typ],key=lambda n:n.id);ids=sorted(k for k,p in plan.items() if p['gpu_type']==typ);free=[k for k in ids if k not in locks];locked=[k for k in ids if k in locks];pairs=[];positive=[]
        assert len(ns)==2 and ns[0].gpus==ns[1].gpus and ns[0].cpu==ns[1].cpu and ns[0].ram==ns[1].ram and len(ids)<=16
        n=ns[0]
        for k in free:
            if apps[k] not in ('cifar10','deepspeech2'):continue
            p=plan[k];g=p['gpus'];c=g*n.cpu/n.gpus;m=g*n.ram/n.gpus;floor=response.rho(apps[k],g,c,m)
            for j in free:
                if apps[j]!='bert' or g+plan[j]['gpus']>n.gpus:continue
                gj=plan[j]['gpus'];dc=gj*n.cpu/n.gpus;dm=gj*n.ram/n.gpus;df=response.rho('bert',gj,dc,dm);pairs.append([k,j]);axis='CPU' if apps[k]=='cifar10' else 'RAM';donc=float(response.data['cpu_axis'][0])*gj if axis=='CPU' else dc;donm=float(response.data['ram_axis'][0])*gj if axis=='RAM' else dm;newc=min(c+dc-donc,g*float(response.data['cpu_axis'][-1]),n.cpu-donc) if axis=='CPU' else c;newm=min(m+dm-donm,g*float(response.data['ram_axis'][-1]),n.ram-donm) if axis=='RAM' else m
                dr=response.rho('bert',gj,donc,donm);rr=response.rho(apps[k],g,newc,newm)
                if response.legal(gj,donc,donm,n) and response.legal(g,newc,newm,n) and dr>=df-1e-9 and rr>floor+1e-9:positive.append(dict(receiver=k,donor=j,resource=axis,receiver_before=dict(cpu=c,ram=m,rho=floor),receiver_after=dict(cpu=newc,ram=newm,rho=rr),donor_before=dict(cpu=dc,ram=dm,rho=df),donor_after=dict(cpu=donc,ram=donm,rho=dr)))
        # All permitted R10 application pairs have uniform positive/zero signs at a
        # fixed per-GPU capacity. Do not miscount a partially positive contract.
        assert len(positive) in (0,len(pairs)),('NONUNIFORM_PAIR_SIGN_NEEDS_EXACT_ACCOUNTING',typ)
        used=[]
        for nd in ns:used.append([sum(a[f] for k,a in locks.items() if k in locked and a['node']==nd.id) for f in ('gpus','cpu','ram')])
        limits=[]
        for nd,u in zip(ns,used):limits.append(min(nd.gpus-u[0],math.floor((nd.cpu-u[1]+1e-7)/(nd.cpu/nd.gpus)),math.floor((nd.ram-u[2]+1e-7)/(nd.ram/nd.gpus))))
        dp={(0,0,0):1};total=sum(plan[k]['gpus'] for k in free)
        for k in free:
            bit=2 if apps[k]=='bert' else 1;g=plan[k]['gpus'];nxt=defaultdict(int)
            for (g0,a,b),count in dp.items():
                if g0+g<=limits[0]:nxt[g0+g,a|bit,b]+=count
                nxt[g0,a,b|bit]+=count
            dp=nxt
        feasible=mixed=0
        for (g0,a,b),count in dp.items():
            if total-g0<=limits[1]:feasible+=count;mixed+=count*((a==3) or (b==3))
        current_groups={nd.id:sorted(k for k,a in current.items() if k in ids and a['node']==nd.id) for nd in ns};selected_groups={nd.id:sorted(k for k,p in plan.items() if k in ids and p['node']==nd.id) for nd in ns}
        out.append(dict(gpu_type=typ,selected_jobs=ids,selected_count=len(ids),applications=dict(Counter(apps[k] for k in ids)),contracts={k:plan[k] for k in ids},locked_count=len(locked),locked_jobs=locked,locked_resource_usage={nd.id:u for nd,u in zip(ns,used)},capacity_feasible_free_heterogeneous_pairs=pairs,profile_complementary_free_pairs=positive,complete_proportional_floor_group_count=feasible,complete_groups_with_free_mixed_applications=mixed,complete_groups_with_resource_complementarity=mixed if positive else 0,current_groups=current_groups,current_already_mixed=any(len({apps[k] for k in group})>1 for group in current_groups.values()),selected_reference_groups=selected_groups,selected_reference_already_mixed=any(len({apps[k] for k in group})>1 for group in selected_groups.values()),count_note='Physical nodes labeled; all selected jobs assigned once; locks fixed at exact quotas; free jobs at proportional floors. Candidate compatible queue is not counted.'))
    return out
