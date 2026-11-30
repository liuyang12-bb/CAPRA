"""Offline opportunity and G/P evidence from actual raw selected contracts."""
from .common import *
from .opportunity import measure
from capra.contracts import Node
from capra.audit_copack_r8 import AuditResponses
from capra.audit_direct_r5 import complete_better
from collections import Counter
import gzip
class Query:
    def __init__(self,p):self.base=AuditResponses(p);self.data=self.base.data
    def rho(self,*args):return self.base.rho(*args)
    def legal(self,g,c,m,n):return self.data['cpu_axis'][0]*g-1e-9<=c<=min(n.cpu,self.data['cpu_axis'][-1]*g)+1e-9 and self.data['ram_axis'][0]*g-1e-9<=m<=min(n.ram,self.data['ram_axis'][-1]*g)+1e-9
def derive(directory,out):
    d=Path(directory);out=Path(out);start=load(d/'start.json');nodes=[Node(**n) for n in load(ROOT/start['inputs']['cluster']['relative'])];rows=read_csv(ROOT/start['inputs']['workload']['relative']);apps={r['name']:r['application'] for r in rows};response=Query(ROOT/start['inputs']['responses']['relative']);counts=Counter();resources=Counter();quotas=Counter();checks=0
    from capra.audit_copack_eval_r9 import complete_lines
    with gzip.open(d/'events.jsonl.gz','rt',encoding='utf8') as src,gzip.open(out/'opportunity.jsonl.gz','wt',encoding='utf8') as dst:
        for line in complete_lines(src,load(d/'termination.json')):
            r=json.loads(line)
            if not r['plan']:continue
            counts['nonempty_rounds']+=1;s=r['selection'];typed=measure(r['lock_repaired_gpu_plan'],nodes,apps,response,r['locks'],r['current']);counts['P_wins']+=start['method']=='CAPRA-CoPack' and s['selected']=='P';counts['G_wins']+=start['method']=='CAPRA-CoPack' and s['selected']=='G';counts['P_STATUS_'+s.get('P_status','NOT_COPACK')]+=1
            for q in typed:
                ids=q['selected_jobs'];typ=q['gpu_type'];counts['nonempty_type_rounds']+=bool(ids);counts['same_type_sensitive_and_neutral_rounds']+=bool(q['capacity_feasible_free_heterogeneous_pairs']);counts['profile_complementary_type_rounds']+=bool(q['profile_complementary_free_pairs']) and q['complete_groups_with_resource_complementarity']>0;counts['profile_complementary_pair_instances']+=len(q['profile_complementary_free_pairs']);counts['full_complementary_group_instances']+=q['complete_groups_with_resource_complementarity'];counts['locked_job_rounds']+=q['locked_count']
                actual={n.id:sorted(k for k,a in r['allocations'].items() if a['node']==n.id) for n in nodes if n.gpu_type==typ};active={k:a for k,a in r['current'].items() if a['gpu_type']==typ};q.update(round=r['round'],time=r['time'],actual_resource_holding_active_count=len(active),actual_active_applications=dict(Counter(apps[k] for k in active)),actual_final_groups=actual,actual_final_allocations={k:r['allocations'][k] for k in ids},method=start['method'],scenario=start['scenario'],workload_seed=start['workload_seed'])
                if start['method']=='CAPRA-CoPack':
                    p=s['P'];t=next((x for x in p['types'] if x['gpu_type']==typ),None);q['pool']=dict(feasible=t['feasible_count'],retained=t.get('pool_count'),truncated=t['pool_limit_hit'],exact=len(t.get('exact',[])),scanned=t['scanned']) if t else None;counts['pool_truncated_type_rounds']+=bool(t and t['pool_limit_hit']);q['P_complete']=p['status']=='P_COMPLETE';q['P_beats_G']=p['status']=='P_COMPLETE' and complete_better(p['score'],s['G_score']);q['final_selected']=s['selected'];q['G_groups']={n.id:sorted(k for k,a in s['G_allocations'].items() if a['node']==n.id) for n in nodes if n.gpu_type==typ};q['G_allocations']={k:s['G_allocations'][k] for k in ids};q['P_groups']={n.id:sorted(k for k,a in p.get('allocations',{}).items() if a['node']==n.id) for n in nodes if n.gpu_type==typ} if p['status']=='P_COMPLETE' else None;q['P_allocations']={k:p['allocations'][k] for k in ids} if p['status']=='P_COMPLETE' else None
                dst.write(json.dumps(q,ensure_ascii=False)+'\n');checks+=1
            nm={n.id:n for n in nodes}
            for k,a in r['allocations'].items():
                n=nm[a['node']];c=n.cpu*a['gpus']/n.gpus;m=n.ram*a['gpus']/n.gpus;quotas[apps[k]+'_samples']+=1
                for f,base in [('cpu',c),('ram',m)]:quotas[apps[k]+'_'+f+'_above_proportion']+=a[f]>base+EPS;quotas[apps[k]+'_'+f+'_below_proportion']+=a[f]<base-EPS
            totalrho=sum(a['rho'] for a in r['allocations'].values());resources['sumrho_over_rounds']+=totalrho;resources['Phi_over_rounds']+=s['phi'];resources['predicted_recovery_weighted_loss_over_rounds']+=totalrho-s['phi']
            for e in r['transitions']:
                old,new=e.get('old'),e.get('new');k=e['job']
                if e['kind']=='migration' and old and new and (old['gpu_type'],old['gpus'])==(new['gpu_type'],new['gpus']) and k in r['pre_gpu'] and (r['pre_gpu'][k]['atomic_bsz'],r['pre_gpu'][k]['accum_steps'])==(r['plan'][k]['atomic_bsz'],r['plan'][k]['accum_steps']):counts['pure_node_migrations']+=1;counts['pure_node_migrations_without_individual_rho_gain']+=new['rho']<=old['rho']+EPS
    summary=dict(status='DERIVED',selected_type_records=checks,counts=dict(counts),quota_samples=dict(quotas),model_scores=dict(resources),note='Only actual selected contracts; locked tasks not counted as free resource donors. All complete groups label physical nodes. Profile queries use independent audit interpolation. Summed per-round sumrho/Phi are mechanism descriptors, not measured throughput or executed recovery.',raw_sha256=sha(d/'events.jsonl.gz'));dump(out/'opportunity_summary.json',summary);return summary
