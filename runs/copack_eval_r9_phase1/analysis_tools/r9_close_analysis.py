"""Post-run descriptive evidence extraction only. Never imports a scheduler."""
from pathlib import Path
import csv,json,gzip,time,hashlib,shutil,statistics
from collections import Counter,defaultdict
R=Path('D:/科研启航/CAPRA-copack-evaluation-r9');RUN=R/'runs/copack_eval_r9_phase1';OUT=RUN/'analysis'
def load(p):return json.loads(p.read_text('utf8'))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def dump(p,v):p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(v,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
def tab(p,rows,keys=None):
    keys=keys or list(dict.fromkeys(k for q in rows for k in q));p.parent.mkdir(parents=True,exist_ok=True)
    with p.open('w',encoding='utf8',newline='') as f:w=csv.DictWriter(f,keys);w.writeheader();w.writerows(rows)
def main():
    begin=time.monotonic();budget=load(RUN/'budget_ledger.json');assert not any(a['state']=='RUNNING' for a in budget['attempts']);cells=load(RUN/'matrix_ledger.json')['cells'];assert len(cells)==24 and not any(c['status']=='RUNNING' for c in cells)
    assert min(budget['formal_deadline_monotonic']-time.monotonic(),budget['formal_deadline_epoch']-time.time(),budget['task_deadline_monotonic']-time.monotonic(),budget['task_deadline_epoch']-time.time())>30
    nodes={n['id']:n for n in load(R/'configs/cluster.json')};types=list(dict.fromkeys(n['gpu_type'] for n in nodes.values()));rows=[];usage=[];inputs={};hashes={};stats=defaultdict(lambda:defaultdict(list));counts=Counter();p_wins=defaultdict(Counter)
    for c in cells:
        if not c.get('output'):continue
        raw=R/c['output'];p=raw/'events.jsonl.gz'
        if not p.exists():continue
        hashes[p.relative_to(R).as_posix()]=sha(p)
        if c['instance'] not in inputs:
            with (R/c['workload']).open(encoding='utf8',newline='') as f:inputs[c['instance']]={q['name']:q for q in csv.DictReader(f)}
        apps={k:q['application'] for k,q in inputs[c['instance']].items()}
        with gzip.open(p,'rt',encoding='utf8') as f:
            while True:
                try:line=f.readline()
                except (EOFError,gzip.BadGzipFile):break
                if not line or not line.endswith('\n'):break
                e=json.loads(line)
                if c['method']=='CAPRA-CoPack' and e['selection']['selected']=='P':
                    s=e['selection'];p_score=s['P']['score'];g_score=s['G_score'];category='primary_phi' if p_score['phi']>g_score['phi']+1e-9 else 'secondary_delay' if p_score['total_delay']<g_score['total_delay']-1e-9 else 'tertiary_changes';p_wins[c['instance']][category]+=1
                for typ in types:
                    held={k:a for k,a in e['current'].items() if a['gpu_type']==typ};sel={k:a for k,a in e['plan'].items() if a['gpu_type']==typ};hc=Counter(apps[k] for k in held);sc=Counter(apps[k] for k in sel)
                    rows.append(dict(cell=c['index'],instance=c['instance'],method=c['method'],qualification=c['status'],round=e['round'],time=e['time'],gpu_type=typ,resource_holding_active_before_decision=len(held),recovering_active_before_decision=sum(k in e['locks'] for k in held),selected_after_decision=len(sel),holding_applications=json.dumps(hc,sort_keys=True),selected_applications=json.dumps(sc,sort_keys=True),holding_job_ids=json.dumps(sorted(held)),selected_job_ids=json.dumps(sorted(sel))))
                    key=(c['index'],c['instance'],c['method'],typ);stats[key]['active_counts'].append(len(held));stats[key]['selected_counts'].append(len(sel));stats[key]['selected_nonempty'].append(bool(sel));stats[key]['selected_mixed_apps'].append(len(sc)>=2)
                for nid,u in e['node_usage'].items():
                    n=nodes[nid];usage.append(dict(cell=c['index'],instance=c['instance'],method=c['method'],qualification=c['status'],round=e['round'],time=e['time'],node=nid,gpu_fraction=u[0]/n['gpus'],CPU_quota_fraction=u[1]/n['cpu'],host_RAM_quota_fraction=u[2]/n['ram']))
                counts[c['method']]+=1
        assert hashes[p.relative_to(R).as_posix()]==sha(p),'RAW_CHANGED_DURING_READ'
    tab(OUT/'actual_active_selected_by_gpu_type.csv',rows,['cell','instance','method','qualification','round','time','gpu_type','resource_holding_active_before_decision','recovering_active_before_decision','selected_after_decision','holding_applications','selected_applications','holding_job_ids','selected_job_ids'])
    tab(OUT/'node_quota_fractions.csv',usage,['cell','instance','method','qualification','round','time','node','gpu_fraction','CPU_quota_fraction','host_RAM_quota_fraction'])
    compact=[]
    for (index,instance,method,typ),d in stats.items():
        compact.append(dict(cell=index,instance=instance,method=method,gpu_type=typ,rounds=len(d['active_counts']),holding_max=max(d['active_counts']),holding_mean=statistics.mean(d['active_counts']),selected_max=max(d['selected_counts']),selected_mean=statistics.mean(d['selected_counts']),selected_nonempty_rounds=sum(d['selected_nonempty']),selected_mixed_application_rounds=sum(d['selected_mixed_apps'])))
    tab(OUT/'actual_active_selected_summary.csv',compact,['cell','instance','method','gpu_type','rounds','holding_max','holding_mean','selected_max','selected_mean','selected_nonempty_rounds','selected_mixed_application_rounds'])
    with (OUT/'per_job_comparisons.csv').open(encoding='utf8',newline='') as f:pj=list(csv.DictReader(f))
    grouped=defaultdict(list)
    for q in pj:grouped[q['instance'],q['application']].append(q)
    app=[]
    for (inst,application),qs in grouped.items():
        app.append(dict(instance=inst,application=application,jobs=len(qs),**{'total_'+k:sum(float(q[k]) for q in qs) for k in ('Sia_JCT','CoPack_JCT','delta_JCT','delta_waiting','delta_training','delta_recovery')}))
    tab(OUT/'by_instance_application_costs.csv',app,['instance','application','jobs','total_Sia_JCT','total_CoPack_JCT','total_delta_JCT','total_delta_waiting','total_delta_training','total_delta_recovery'])
    notes=dict(active_definition='Arrived unfinished jobs holding a current allocation immediately before this decision; includes recovering jobs. Not the full compatible eligible queue.',selected_definition='Jobs with a GPU contract in this round final plan, including recovery locks.',mixed_application_note='Two or more applications on the same GPU type in this round; mixed applications alone do not establish complementary response sensitivity.',quota_note='Allocated fractions of simulated capacities, not measured hardware utilization. RAM is host memory.',qualification='Rows retain their cell qualification; partial cells do not supply valid whole-workload JCT.',no_optimizer_or_training_replay=True,raw_files_sha256=hashes,round_counts_by_method=dict(counts),derived_wall_seconds=time.monotonic()-begin)
    notes['P_wins_comparator_by_instance']={k:dict(v) for k,v in p_wins.items()};dump(OUT/'supplemental_mechanism_receipt.json',notes);own=RUN/'analysis_tools';own.mkdir(exist_ok=True);shutil.copyfile(__file__,own/Path(__file__).name)
    print(json.dumps(dict(status='PASS',read_only_raw_files=len(hashes),active_rows=len(rows),node_fraction_rows=len(usage),wall_seconds=time.monotonic()-begin)))
if __name__=='__main__':main()
