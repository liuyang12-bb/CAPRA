"""Read sealed evidence only; no new candidates, layout search, training or MIP."""
from pathlib import Path
from collections import Counter,defaultdict
import sys,json,csv,gzip,time
import numpy as np
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
from capra.protocol_direct_guard_r7 import *
from capra.audit_direct_r5 import complete_better,node_better

def table(path,rows,fields=None):
    names=fields or sorted({k for row in rows for k in row}) or ['status']
    with Path(path).open('w',encoding='utf8',newline='') as f:w=csv.DictWriter(f,names,extrasaction='ignore');w.writeheader();w.writerows(rows)
def events(path):
    with gzip.open(path,'rt',encoding='utf8') as f:
        for line in f:yield json.loads(line)
def dist(values):return dict(n=len(values),median=float(np.quantile(values,.5)),p95=float(np.quantile(values,.95)),p99=float(np.quantile(values,.99)),max=max(values)) if values else None
def raw_parts(c):
    R=sum(a['rho'] for a in c['allocations'].values());L=sum(a['rho']*min(c['score']['jobs'][k]['delay']/180.,1.) for k,a in c['allocations'].items());assert abs(R-L-c['score']['phi'])<1e-7
    return R,L

def analyze(manifest,out):
    m=load(manifest);out=Path(out);out.mkdir(parents=True,exist_ok=False);matrix=load(RUN/'matrix_ledger.json')['cells'];scenarios=list(dict.fromkeys(s for s,_ in ORDER));sources=[];rows=[];summaries={};jobs={};integrity={}
    for c in matrix:sources.append(dict(scenario=c['scenario'],method=c['method'],display_method=c['method'],result_origin='NEW_EXECUTION_R7',output=c.get('output'),state=c['execution_status'],audit_status=c['audit_status'],reason=c['reason'],index=c['index']))
    for scenario in scenarios:
        for method in ('CAPRA-F-Only','CAPRA-Direct','SIA-SMART-P','CAPRA-FK','CAPRA'):
            q=load(RUN/'historical_reuse'/scenario/method/'reuse_eligibility.json');sources.append(dict(scenario=scenario,method=method,display_method='CAPRA-FKR' if method=='CAPRA' else method,result_origin=q.get('result_origin','REUSED_R6' if method in ('CAPRA-F-Only','CAPRA-Direct') else 'REUSED_R4'),output=q.get('source_directory'),state='COMPLETE' if q['state']=='ELIGIBLE' else q['state'],audit_status='PASS' if q['state']=='ELIGIBLE' else 'UNVERIFIED',reason=q.get('reason'),source_commit=q.get('source_commit'),files_sha256=q.get('source_files_sha256',{})))
    for spec in sources:
        ident=spec['scenario']+'/'+spec['method'];row={k:v for k,v in spec.items() if k!='files_sha256'};valid=spec['state']=='COMPLETE' and spec['audit_status']=='PASS';s=None
        if spec['output'] and (ROOT/spec['output']/'summary.json').exists():
            d=ROOT/spec['output'];s=load(d/'summary.json') if spec['result_origin']=='NEW_EXECUTION_R7' else load(RUN/'historical_reuse'/spec['scenario']/spec['method']/'recomputed_summary.json')
            for key in ('completed_count','arrived_count','submitted_count','jobs_loaded_count','censored_count','rounds','expected_job_count'):row[key]=s.get(key)
        if valid:
            assert s['execution_status']=='COMPLETE' and s['audit_status']=='PASS' and s['completed_count']==80;d=ROOT/spec['output']
            seals=load(d/'attempt_closure.json')['files_sha256'] if spec['result_origin']=='NEW_EXECUTION_R7' else spec['files_sha256']
            for name,h in seals.items():assert sha(d/name)==h;integrity[(Path(spec['output'])/name).as_posix()]=h
            per=list(csv.DictReader((d/'per_job.csv').open(encoding='utf8',newline='')));assert len(per)==80
            j={r['job']:dict(application=r['application'],**{k:float(r[k]) for k in ('arrival','completion','jct','waiting','training','recovery','progress')}) for r in per};summaries[ident]=s;jobs[ident]=j
            a=[x['jct'] for x in j.values()]
            for key,value in [('mean_jct',np.mean(a)),('median_jct',np.quantile(a,.5)),('p95_jct',np.quantile(a,.95)),('p99_jct',np.quantile(a,.99)),('makespan',max(x['completion'] for x in j.values())-min(x['arrival'] for x in j.values()))]:assert abs(s[key]-value)<1e-7;row[key]=float(value)
            row.update(total_waiting=s['total_waiting'],total_training=s['total_training'],total_recovery=s['total_recovery'],pure_node_migrations=s['counts'].get('pure_node_migrations',0))
            if spec['result_origin']=='NEW_EXECUTION_R7':row['unit_wall_seconds']=load(d/'process.json')['charged_seconds'];row['audit_seconds']=s['audit_recompute_wall_seconds']
        else:
            for key in ('mean_jct','median_jct','p95_jct','p99_jct','makespan','total_waiting','total_training','total_recovery','pure_node_migrations'):row[key]=None
            for key,value in [('completed_count',0),('submitted_count',0),('arrived_count',0),('jobs_loaded_count',0),('expected_job_count',80),('censored_count',80)]:row.setdefault(key,value)
        rows.append(row)
    comparisons=[];paired=[];worst=[]
    for scenario in scenarios:
        for method in METHODS:
            baselines=['CAPRA-F-Only','CAPRA-Direct','SIA-SMART-P','CAPRA-FK','CAPRA']+(['CAPRA-Direct-G'] if method=='CAPRA-Direct-GL' else [])
            for baseline in baselines:
                ia=scenario+'/'+method;ib=scenario+'/'+baseline;c=dict(scenario=scenario,method=method,baseline=baseline,status='MISSING_OR_NOT_COMPLETE')
                if ia not in summaries or ib not in summaries:comparisons.append(c);continue
                a,b=summaries[ia],summaries[ib];ja,jb=jobs[ia],jobs[ib];assert set(ja)==set(jb);local=[]
                for k in sorted(ja):
                    x,y=ja[k],jb[k];assert x['arrival']==y['arrival'] and x['application']==y['application'];delta=x['jct']-y['jct'];entry=dict(scenario=scenario,method=method,baseline=baseline,job=k,method_jct=x['jct'],baseline_jct=y['jct'],delta_jct=delta,ratio=x['jct']/y['jct'],classification='FAST' if delta<-PAIR_EPS else ('SLOW' if delta>PAIR_EPS else 'TIE'))
                    for key in ('waiting','training','recovery'):entry['delta_'+key]=x[key]-y[key]
                    local.append(entry)
                c.update(status='COMPARED',paired_jobs=80,fast=sum(x['classification']=='FAST' for x in local),tie=sum(x['classification']=='TIE' for x in local),slow=sum(x['classification']=='SLOW' for x in local),ratio_p95=float(np.quantile([x['ratio'] for x in local],.95)),ratio_max=max(x['ratio'] for x in local))
                for key in ('mean_jct','median_jct','p95_jct','p99_jct','makespan'):c[key+'_improvement_percent']=100*(b[key]-a[key])/b[key]
                for key in ('waiting','training','recovery'):c['mean_'+key+'_difference']=(a['total_'+key]-b['total_'+key])/80
                c['pure_migrations_difference']=a['counts'].get('pure_node_migrations',0)-b['counts'].get('pure_node_migrations',0)
                wa=sorted(local,key=lambda x:(-x['delta_jct'],x['job']))[0];wr=sorted(local,key=lambda x:(-x['ratio'],x['job']))[0];c.update(worst_absolute_job=wa['job'],worst_absolute_delta=wa['delta_jct'],worst_ratio_job=wr['job']);worst.append(dict(scenario=scenario,method=method,baseline=baseline,worst_absolute=wa,worst_ratio=wr));paired.extend(local);comparisons.append(c)
    mechanism=[];summary=[];trial_rows=[];overhead=[];stages=[];lb_rows=[];worst_trajectories=[]
    for cell in matrix:
        if cell['execution_status']!='COMPLETE' or cell['audit_status']!='PASS':continue
        ident=cell['scenario']+'/'+cell['method'];s=summaries[ident];counts=Counter();decision=[];placement=[];lb_times=[]
        for r in events(ROOT/cell['output']/'events.jsonl.gz'):
            if not r['plan']:continue
            t=r['selection'];decision.append(r['decision_seconds']);placement.append(t['candidate_seconds']);lb_times.append(t['timing'].get('LB_nested',0.));counts['nonempty_rounds']+=1;counts['winner_'+t['selected']]+=1;counts['outcome_'+t['outcome']]+=1;counts['C_'+t['candidates'][2].get('reason','APPLICABLE')]+=1;counts['placement_above_5s']+=t['candidate_seconds']>5;counts['decision_above_5s']+=r['decision_seconds']>5
            f,k,c,d=t['candidates'];guard=next(x for x in t['candidates'] if x['label']==t['best_guard']);fd=f
            if cell['method']=='CAPRA-Direct-G' and d['feasible'] and complete_better(d['score'],f['score']):fd=d
            for candidate in t['candidates']:
                counts[candidate['label']+('_COMPLETE' if candidate['feasible'] else '_UNAVAILABLE')]+=1
                item=dict(scenario=cell['scenario'],method=cell['method'],round=r['round'],time=r['time'],label='D_L' if candidate['label']=='D' and cell['method']=='CAPRA-Direct-GL' else candidate['label'],feasible=candidate['feasible'],reason=candidate.get('reason'),selected=candidate['label']==t['selected'],direct_variant=t['direct_variant'])
                if candidate['feasible']:R,L=raw_parts(candidate);item.update(raw_sumrho=R,recovery_weighted_loss=L,Phi=candidate['score']['phi'],total_delay=candidate['score']['total_delay'],new_cost=candidate['score']['total_new_cost'],changes=candidate['score']['changes'])
                mechanism.append(item)
            if cell['method']=='CAPRA-Direct-G':
                if guard['score']['phi']>fd['score']['phi']+EPS:counts['GUARD_STRICT_PHI_OVER_ORIGINAL_F_D']+=1
                elif complete_better(guard['score'],fd['score']):counts['GUARD_DELAY_CHANGES_OVER_ORIGINAL_F_D']+=1
                elif not complete_better(fd['score'],guard['score']):counts['GUARD_FINAL_TIE_WITH_ORIGINAL_F_D']+=1
            if d['feasible']:
                if guard['score']['phi']>d['score']['phi']+EPS:counts['GUARD_STRICT_PHI_OVER_DIRECT']+=1
                elif complete_better(guard['score'],d['score']):counts['GUARD_DELAY_CHANGES_OVER_DIRECT']+=1
                elif not complete_better(d['score'],guard['score']):counts['GUARD_FINAL_TIE_WITH_DIRECT']+=1
            for step in t['steps']:
                options=[x for x in step['candidates'] if 'lookahead' in x]
                if not options:continue
                raw_best=options[0]
                for option in options[1:]:
                    if node_better(option,raw_best):raw_best=option
                if step['complete']:counts['Q_CHANGED_NODE_FROM_RAW_DELTA']+=step['chosen_node']!=raw_best['node']
                for option in options:
                    loss=option['lookahead'];counts['LB_CALLS']+=1;counts['LB_NONZERO']+=loss['loss_lower_bound']>EPS;counts['DP_STATES_VISITED']+=loss['dp_states_visited']
                    lr=dict(scenario=cell['scenario'],method=cell['method'],round=r['round'],job=step['job'],node=option['node'],remaining_jobs=len(loss['remaining_jobs']),LB=loss['loss_lower_bound'],Q=option['Q'],delta=option['delta'],dp_states=loss['dp_states_visited'],seconds=loss['seconds'],chosen=step['complete'] and option['node']==step['chosen_node']);lb_rows.append(lr)
                if step['complete']:trial_rows.append(dict(scenario=cell['scenario'],method=cell['method'],round=r['round'],job=step['job'],raw_delta_node=raw_best['node'],Q_node=step['chosen_node'],changed=step['chosen_node']!=raw_best['node']))
        summary.append(dict(scenario=cell['scenario'],method=cell['method'],counts=dict(counts),decision=dist(decision),placement=dist(placement),LB_nested=dist(lb_times)))
        overhead.append(dict(scenario=cell['scenario'],method=cell['method'],unit_wall_seconds=load(ROOT/cell['output']/'process.json')['charged_seconds'],audit_seconds=s['audit_recompute_wall_seconds'],decision=dist(decision),placement=dist(placement),LB_nested=dist(lb_times)))
        for stage,values in s['component_times'].items():
            if values:stages.append(dict(scenario=cell['scenario'],method=cell['method'],stage=stage,**values))
    # Whole trajectories are explanatory evidence, not causal single-action estimates.
    for hit in worst:
        if hit['method']!='CAPRA-Direct-GL' or hit['baseline']!='CAPRA-Direct-G' or hit['worst_absolute']['delta_jct']<=PAIR_EPS:continue
        job=hit['worst_absolute']['job'];paths={}
        for method in METHODS:
            cell=next(c for c in matrix if c['scenario']==hit['scenario'] and c['method']==method);paths[method]=[dict(round=r['round'],time=r['time'],plan=r['plan'].get(job),allocation=r['allocations'].get(job),prediction=r['commit_predictions'].get(job),selected=r['selection']['selected'],execution=next((e for e in r['executions'] if e['job']==job),None)) for r in events(ROOT/cell['output']/'events.jsonl.gz') if job in r['plan'] or any(e['job']==job for e in r['executions'])]
        worst_trajectories.append(dict(comparison=hit,trajectories=paths,scope='Divergent full GPU/batch/training trajectories; no single-round causal attribution'))
    for name,data in [('results',rows),('comparisons',comparisons),('paired_jobs',paired),('candidate_mechanisms',mechanism),('trial_node_changes',trial_rows),('loss_lower_bounds',lb_rows),('stage_overhead',stages)]:table(out/(name+'.csv'),data)
    for name,data in [('results',rows),('comparisons',comparisons),('sources',sources),('metrics',summaries),('worst_jobs',worst),('mechanism_summary',summary),('overhead',overhead),('worst_trajectories',worst_trajectories)]:dump(out/(name+'.json'),data)
    dump(out/'raw_integrity.json',dict(status='PASS',files_sha256=integrity,no_new_layout_or_training_calls=True))
    return dict(results=rows,comparisons=comparisons,mechanism_summary=summary,overhead=overhead,LB_rows=lb_rows,output=out)
