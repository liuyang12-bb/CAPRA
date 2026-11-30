"""Post-run descriptive donor/slack diagnostics; never alters or replays scheduling."""
from pathlib import Path
import sys,json,gzip,time,math,csv,shutil,hashlib
from collections import Counter,defaultdict
R=Path('D:/科研启航/CAPRA-copack-opportunity-r10');sys.path.insert(0,str(R/'src'))
from capra.audit_copack_r8 import AuditResponses
from capra.audit_copack_eval_r9 import complete_lines
RUN=R/'runs/copack_opportunity_r10'
def load(p):return json.loads(p.read_text('utf8'))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    began=time.monotonic();b=load(RUN/'budget_ledger.json');assert not any(a['state']=='RUNNING' for a in b['attempts']);assert min(b['formal_deadline_monotonic']-time.monotonic(),b['formal_deadline_epoch']-time.time(),b['task_deadline_monotonic']-time.monotonic(),b['task_deadline_epoch']-time.time())>60;cells=load(RUN/'matrix_ledger.json')['cells'];rows=[];rawhash={};distribution=[];boundary_p=[];scores=[];score_summaries=[]
    for c in cells:
        raw=R/c['output']
        if not (raw/'start.json').exists() or not (raw/'events.jsonl.gz').exists():continue
        apps={q['name']:q['application'] for q in csv.DictReader((R/c['workload']).open(encoding='utf8',newline=''))};nodes={n['id']:n for n in load(R/c['cluster'])};response=AuditResponses(R/c['responses']);stats=defaultdict(Counter);shapes=defaultdict(Counter);rawhash[c['output']+'/events.jsonl.gz']=sha(raw/'events.jsonl.gz');score_totals=Counter()
        with gzip.open(raw/'events.jsonl.gz','rt',encoding='utf8') as f:
            for line in complete_lines(f,load(raw/'termination.json')):
                r=json.loads(line);group={nid:{k:a for k,a in r['allocations'].items() if a['node']==nid} for nid in nodes};fund={}
                rho_sum=math.fsum(a['rho'] for a in r['allocations'].values());phi=r['selection']['phi'];loss=rho_sum-phi;assert loss>=-1e-7
                sr=dict(index=c['index'],scenario=c['scenario'],seed=c['seed'],method=c['method'],qualification=c['status'],round=r['round'],time=r['time'],selected_jobs=len(r['allocations']),raw_sumrho=rho_sum,predicted_recovery_weighted_loss=loss,Phi=phi,actual_recovery_job_seconds_this_round=math.fsum(e['recovery'] for e in r['executions']))
                scores.append(sr)
                if r['allocations']:
                    score_totals['nonempty_rounds']+=1
                    for key in ('raw_sumrho','predicted_recovery_weighted_loss','Phi','actual_recovery_job_seconds_this_round'):score_totals[key]+=sr[key]
                if c['scenario'] in ('E5','E6') and c['method']=='CAPRA-CoPack' and r['selection']['selected']=='P':
                    s=r['selection'];gg=s['G_allocations'];pp=s['P']['allocations'];score_keys=('phi','total_delay','total_new_cost','changes');boundary_p.append(dict(scenario=c['scenario'],seed=c['seed'],qualification=c['status'],round=r['round'],time=r['time'],G_internal_winner=s['G_internal_winner'],G_score={k:s['G_score'][k] for k in score_keys},P_score={k:s['P']['score'][k] for k in score_keys},differences=[dict(job=k,current=r['current'].get(k),G=gg[k],P=pp[k]) for k in gg if gg[k]!=pp[k]],raw=c['output']+'/events.jsonl.gz'))
                for nid,aa in group.items():
                    n=nodes[nid];gused=sum(a['gpus'] for a in aa.values());free=n['gpus']-gused;excess_cpu=math.fsum(max(0,a['cpu']-n['cpu']*a['gpus']/n['gpus']) for a in aa.values());excess_ram=math.fsum(max(0,a['ram']-n['ram']*a['gpus']/n['gpus']) for a in aa.values());fund[nid]=dict(full=free==0,neutral=any(apps[k]=='bert' for k in aa),all_above_prop_cpu_fits_unused_GPU_quota=excess_cpu<=n['cpu']*free/n['gpus']+1e-7,all_above_prop_ram_fits_unused_GPU_quota=excess_ram<=n['ram']*free/n['gpus']+1e-7)
                for k,a in r['allocations'].items():shapes[apps[k],a['gpu_type'],a['gpus']]['selected_job_rounds']+=1
                for e in r['executions']:
                    a=e['allocation'];dt=e['training'];app=apps[e['job']]
                    if a:shapes[app,a['gpu_type'],a['gpus']]['actual_training_seconds']+=dt
                    if not a or not dt or app=='bert':continue
                    n=nodes[a['node']];g=a['gpus'];cp=n['cpu']*g/n['gpus'];mp=n['ram']*g/n['gpus'];base=response.rho(app,g,cp,mp);gain=a['rho']-base;q=stats[app];q['training_seconds']+=dt
                    if gain>1e-9:
                        q['above_proportion_training_seconds']+=dt;meta=fund[a['node']];q['positive_on_full_GPU_node_seconds']+=dt*meta['full'];q['positive_with_neutral_on_same_node_seconds']+=dt*meta['neutral'];q['positive_without_neutral_on_same_node_seconds']+=dt*(not meta['neutral']);resource='cpu' if app=='cifar10' else 'ram';q['positive_where_all_node_extras_fit_unused_GPU_quota_seconds']+=dt*meta['all_above_prop_'+resource+'_fits_unused_GPU_quota']
        for app,q in stats.items():rows.append(dict(index=c['index'],scenario=c['scenario'],seed=c['seed'],method=c['method'],qualification=c['status'],application=app,**dict(q)))
        for (app,typ,g),q in shapes.items():distribution.append(dict(index=c['index'],scenario=c['scenario'],seed=c['seed'],method=c['method'],qualification=c['status'],application=app,gpu_type=typ,gpus=g,**dict(q)))
        nr=score_totals['nonempty_rounds'];score_summaries.append(dict(index=c['index'],scenario=c['scenario'],seed=c['seed'],method=c['method'],qualification=c['status'],nonempty_rounds=nr,mean_raw_sumrho=score_totals['raw_sumrho']/nr if nr else None,mean_predicted_recovery_weighted_loss=score_totals['predicted_recovery_weighted_loss']/nr if nr else None,mean_Phi=score_totals['Phi']/nr if nr else None,actual_recovery_job_seconds=score_totals['actual_recovery_job_seconds_this_round']))
        assert rawhash[c['output']+'/events.jsonl.gz']==sha(raw/'events.jsonl.gz')
    out=RUN/'analysis/slack_donor_diagnostic.csv';keys=list(dict.fromkeys(k for q in rows for k in q))
    with out.open('w',encoding='utf8',newline='') as f:w=csv.DictWriter(f,keys);w.writeheader();w.writerows(rows)
    keys=list(dict.fromkeys(k for q in distribution for k in q))
    with (RUN/'analysis/selected_GPU_distribution.csv').open('w',encoding='utf8',newline='') as f:w=csv.DictWriter(f,keys);w.writeheader();w.writerows(distribution)
    for filename,items in [('selected_score_ledger.csv',scores),('selected_score_summary.csv',score_summaries)]:
        with (RUN/'analysis'/filename).open('w',encoding='utf8',newline='') as f:w=csv.DictWriter(f,list(dict.fromkeys(k for q in items for k in q)));w.writeheader();w.writerows(items)
    (RUN/'analysis/boundary_P_adoptions.json').write_text(json.dumps(boundary_p,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    receipt=dict(status='PASS',raw_files_sha256=rawhash,wall_seconds=time.monotonic()-began,no_optimizer_or_simulation=True,posthoc_descriptive_only=True,interpretation='Positive profile training on underfilled nodes can exploit otherwise unallocated auxiliary quota. The all-extras-fit witness resets all below-proportional quotas to proportional while retaining every above-proportional allocation on that node, checking unused-GPU proportional capacity. This is a resource-feasibility witness, not a causal performance rerun; no claim that individual gains add independently. Full-GPU-node positive gains necessarily rely on reallocating quotas within that node. Partial cells retain qualification and are not full-JCT results.')
    (RUN/'analysis/slack_donor_receipt.json').write_text(json.dumps(receipt,ensure_ascii=False,indent=2)+'\n',encoding='utf8');own=RUN/'analysis_tools';own.mkdir(exist_ok=True);shutil.copyfile(__file__,own/Path(__file__).name);print(json.dumps(dict(status='PASS',rows=len(rows),wall_seconds=receipt['wall_seconds'])),flush=True)
if __name__=='__main__':main()
