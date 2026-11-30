"""Small independent tests for new opportunity counts and frozen synthetic inputs."""
from .common import *
from .opportunity import measure
from .opportunity_log import Query
from capra.contracts import Node
import itertools,gzip
def brute(plan,nodes,apps,locks):
    ids=sorted(plan);free=[k for k in ids if k not in locks];count=mixed=0
    for bits in itertools.product(range(2),repeat=len(free)):
        place={k:a['node'] for k,a in locks.items()};place.update({k:nodes[i].id for k,i in zip(free,bits)});ok=True
        for n in nodes:
            use=[0.,0.,0.]
            for k,nid in place.items():
                if nid!=n.id:continue
                g=plan[k]['gpus'];a=locks.get(k,dict(gpus=g,cpu=g*n.cpu/n.gpus,ram=g*n.ram/n.gpus))
                for j,f in enumerate(('gpus','cpu','ram')):use[j]+=a[f]
            if any(v>getattr(n,f)+1e-7 for v,f in zip(use,('gpus','cpu','ram'))):ok=False;break
        if ok:
            count+=1;mixed+=any({'bert'}!={apps[k] for k in free if place[k]==n.id} and len({apps[k] for k in free if place[k]==n.id})==2 for n in nodes)
    return count,mixed
def main():
    pre=load(RUN/'preflight/preflight.json');assert pre['formal_gate'];out=RUN/'validation';out.mkdir(exist_ok=True);cases=0;response=Query(ROOT/RESPONSE)
    for dry in sorted((ROOT/pre['attempt_output']).glob('*_dryrun.json')):
        d=load(dry);apps={q['name']:q['application'] for q in read_csv(ROOT/workload(d['scenario'],0))};nodes=[Node(**n) for n in load(ROOT/cluster(d['scenario']))]
        for got in d['opportunity']:
            ns=[n for n in nodes if n.gpu_type==got['gpu_type']];p={k:x for k,x in d['plan'].items() if x['gpu_type']==got['gpu_type']};c,m=brute(p,ns,apps,{});assert c==got['complete_proportional_floor_group_count'] and m==got['complete_groups_with_free_mixed_applications'];cases+=1
            for pair in got['profile_complementary_free_pairs']:
                rec=pair['receiver'];don=pair['donor'];g=p[rec]['gpus'];dg=p[don]['gpus'];before=pair['receiver_before'];after=pair['receiver_after'];old=pair['donor_before'];new=pair['donor_after'];assert response.rho(apps[rec],g,after['cpu'],after['ram'])>response.rho(apps[rec],g,before['cpu'],before['ram'])+1e-9;assert response.rho('bert',dg,new['cpu'],new['ram'])>=response.rho('bert',dg,old['cpu'],old['ram'])-1e-9
    with gzip.open(RUN/'mechanism/M1_layout_records.jsonl.gz','rt',encoding='utf8') as f:q=json.loads(f.readline())
    nodes=[Node(**n) for n in q['nodes']];ids=sorted(q['plan']);locks={k:q['allocations'][k] for k in ids[:2]};actual=measure(q['plan'],nodes,q['apps'],response,locks,q['allocations'])[0];c,m=brute(q['plan'],nodes,q['apps'],locks);assert (c,m)==(actual['complete_proportional_floor_group_count'],actual['complete_groups_with_free_mixed_applications']);cases+=1
    high=[Node(n.id,n.gpu_type,n.gpus,9*n.gpus,n.ram) for n in nodes];check=measure(q['plan'],high,q['apps'],response,{},{});assert all(not x['profile_complementary_free_pairs'] and x['complete_groups_with_resource_complementarity']==0 for x in check);cases+=1
    assert response.rho('deepspeech2',1,3,46.875)<response.rho('deepspeech2',1,3,62.5);record=dict(status='PASS',independent_brute_count_cases=cases,locked_resource_case=True,resource_sufficient_negative_control=True,low_ram_not_renormalized=True,all_saved_dryruns_reused_no_GPU_reexecution=True,no_Job_step_or_commit=True);dump(out/'unit_gate.json',record);print(json.dumps(dict(event='R10_TARGETED_VALIDATION_PASS',**record)),flush=True)
if __name__=='__main__':main()
