"""Post-run all-qualified-pair extreme jobs and original execution trajectories.

Extremes use the same prespecified delta-JCT rule as the frozen analyzer,
extended to AUX comparisons so censored CoPack cells do not hide RAM cases.
No scheduling, allocation, response fitting, or training is invoked.
"""
from pathlib import Path
import sys,json,gzip,csv,time,hashlib,shutil
from collections import defaultdict,Counter
R=Path('D:/科研启航/CAPRA-copack-opportunity-r10');sys.path.insert(0,str(R/'src'))
from capra.audit_copack_eval_r9 import complete_lines
RUN=R/'runs/copack_opportunity_r10';OUT=RUN/'analysis'
def load(p):return json.loads(p.read_text('utf8'))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):
    with p.open(encoding='utf8',newline='') as f:return list(csv.DictReader(f))
def table(p,rows):
    with p.open('w',encoding='utf8',newline='') as f:
        w=csv.DictWriter(f,list(dict.fromkeys(k for q in rows for k in q)));w.writeheader();w.writerows(rows)
def main():
    began=time.monotonic();budget=load(RUN/'budget_ledger.json');assert not any(q['state']=='RUNNING' for q in budget['attempts'])
    assert min(budget['formal_deadline_monotonic']-time.monotonic(),budget['formal_deadline_epoch']-time.time(),budget['task_deadline_monotonic']-time.monotonic(),budget['task_deadline_epoch']-time.time())>60
    groups=defaultdict(list);wanted=defaultdict(set);extremes=[];rawhash={};summaries=[]
    for q in read(OUT/'per_job_comparisons.csv'):
        q['seed']=int(q['seed'])
        for k in ('delta_JCT','delta_waiting','delta_training','delta_recovery','baseline_JCT','method_JCT','method_over_baseline'):q[k]=float(q[k])
        groups[q['scenario'],q['seed'],q['baseline'],q['method']].append(q)
    for (scene,seed,base,method),rows in groups.items():
        assert len(rows)==80 and len({q['job'] for q in rows})==80
        for label,key in [('best',lambda q:(q['delta_JCT'],q['job'])),('worst',lambda q:(-q['delta_JCT'],q['job']))]:
            q=min(rows,key=key);extremes.append(dict(case=label,**q));wanted[scene,seed].add(q['job'])
    table(OUT/'all_pairs_extreme_jobs.csv',extremes)
    for c in load(RUN/'matrix_ledger.json')['cells']:
        if c['status']!='COMPLETE_PASS' or (c['scenario'],c['seed']) not in wanted:continue
        raw=R/c['output'];path=raw/'events.jsonl.gz';rawhash[c['output']+'/events.jsonl.gz']=sha(path);jobs=wanted[c['scenario'],c['seed']];stats=defaultdict(Counter);shapes=defaultdict(Counter);types=defaultdict(Counter);batches=defaultdict(set);nodes=defaultdict(set)
        with gzip.open(path,'rt',encoding='utf8') as f,gzip.open(OUT/f"all_pairs_trajectories_{c['scenario']}_seed{c['seed']}_{c['method']}.jsonl.gz",'wt',encoding='utf8') as out:
            for line in complete_lines(f,load(raw/'termination.json')):
                r=json.loads(line);trans={q['job']:q for q in r['transitions']}
                for e in r['executions']:
                    job=e['job']
                    if job not in jobs:continue
                    out.write(json.dumps(dict(method=c['method'],round=r['round'],time=r['time'],GPU_batch_contract=r['plan'].get(job),selection=r['selection']['selected'],P_status=r['selection'].get('P_status'),transition=trans.get(job),execution=e),ensure_ascii=False)+'\n')
                    s=stats[job]
                    for k in ('waiting','training','recovery'):s[k]+=e[k]
                    a=e['allocation']
                    if a:
                        s['allocation_rounds']+=1;nodes[job].add(a['node']);shapes[job][str(a['gpus'])]+=e['training'];types[job][a['gpu_type']]+=e['training']
                        for k in ('cpu','ram','rho'):s[k+'_training_integral']+=e['training']*a[k]
                    for seg in e['segments']:
                        batches[job].add((seg['atomic_bsz'],seg['accum_steps']))
                    if trans.get(job):s['transition_'+trans[job]['kind']]+=1
        per={q['job']:q for q in read(raw/'per_job.csv')}
        for job,s in stats.items():
            for k in ('waiting','training','recovery'):assert abs(s[k]-float(per[job][k]))<1e-6,(c['index'],job,k)
            summaries.append(dict(index=c['index'],scenario=c['scenario'],seed=c['seed'],method=c['method'],job=job,application=per[job]['application'],jct=float(per[job]['jct']),**dict(s),training_GPU_type_seconds=json.dumps(types[job],sort_keys=True),training_GPU_count_seconds=json.dumps(shapes[job],sort_keys=True),physical_nodes=json.dumps(sorted(nodes[job])),actual_atomic_accum_pairs=json.dumps(sorted(batches[job])),mean_cpu_during_training=s['cpu_training_integral']/s['training'] if s['training'] else None,mean_host_RAM_during_training=s['ram_training_integral']/s['training'] if s['training'] else None,mean_rho_during_training=s['rho_training_integral']/s['training'] if s['training'] else None))
        assert rawhash[c['output']+'/events.jsonl.gz']==sha(path)
    table(OUT/'all_pairs_extreme_job_trajectory_summary.csv',summaries)
    receipt=dict(status='PASS',qualified_pairs=len(groups),extreme_rows=len(extremes),trajectory_summaries=len(summaries),wall_seconds=time.monotonic()-began,raw_files_sha256=rawhash,rule='Within every fully audited80-job pair: min/max method-minus-baseline JCT; tie by job ID. All pairs and both extremes retained, including negative outcomes. Pure posthoc extraction from original execution frames, not a new experiment or causal attribution.')
    (OUT/'all_pairs_extremes_receipt.json').write_text(json.dumps(receipt,ensure_ascii=False,indent=2)+'\n',encoding='utf8');own=RUN/'analysis_tools';own.mkdir(exist_ok=True);shutil.copyfile(__file__,own/Path(__file__).name);print(json.dumps({k:v for k,v in receipt.items() if k not in ('raw_files_sha256','rule')}),flush=True)
if __name__=='__main__':main()
