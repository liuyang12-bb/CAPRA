"""Versioned dynamic-N raw-log audit. No production choices/allocator/GPU reruns."""
from pathlib import Path
from collections import Counter,defaultdict
import csv,gzip,json,time,math
import numpy as np
from .protocol_copack_eval_r9 import *
from .audit_copack_r8 import AuditResponses,check_alloc,reference_check,distribution,write_table
from .audit_direct_eval_r6 import check_f_only
from .audit_selection_copack_r8 import audit_selection as audit_copack_selection
from .audit_smart_eval_r9 import check_round as smart_round
from .audit_direct_r5 import same_score
from .audit_r4 import score,prediction,stable,app_costs,close
from .metrics_copack_eval_r9 import metrics
def complete_lines(f,term):
    while True:
        try:line=f.readline()
        except (EOFError,gzip.BadGzipFile):
            assert term['status']!='ALL_COMPLETE';return
        if not line:return
        if not line.endswith('\n'):
            assert term['status']!='ALL_COMPLETE';return
        yield line
def check_smart_proportional(r,nodes,apps,response,costs):
    s=r['selection'];p=r['plan'];w=r['lock_repaired_gpu_plan'];cur=r['current'];locks=r['locks'];rem=r['lock_remaining'];seen=set(r['started'])
    expected=reference_check(w,r['reference'],nodes,apps,response,cur,locks,rem,costs,seen)
    assert all(x['node']==expected[k]['node'] for k,x in p.items())
    assert len(s['candidates'])==1 and s['selected']=='P' and s['r_calls']==s['gpu_dp_checks']==0 and s['r_skipped']
    assert s['allocator']['node_calls']==s['allocator']['generated_pairs']==s['allocator']['upgrades']==0
    assert s['method_spec']==dict(candidate_labels=['P'],quota_mode='proportional',allocator_mode='none',ram_repair_enabled=False)
    c=s['candidates'][0];assert c['label']=='P' and c['feasible'] and c['quota']=={} and c['mapping_before']==expected
    assert c['allocations']==expected==r['allocations'];same_score(score(expected,cur,locks,rem,apps,costs,seen),c['score']);close(s['phi'],c['score']['phi'])
    return expected
def audit_records(directory,historical=False):
    """No writes: independently derive all values from sealed or unsealed records."""
    began=time.perf_counter();d=Path(directory);start=load(d/'start.json');term=load(d/'termination.json')
    legacy=start['version']=='CAPRA_V2_COPACK_R8'
    assert legacy or start['version']==VERSION
    assert start['method'] in METHODS and start['phase'] in ('FORMAL','SMOKE','UNIT_RECORDS')
    N=int(start['expected_job_count']);assert N==start['jobs_loaded_count']
    assert 1<=N<=80 and 1<=start['max_rounds']<=6000
    assert start['algorithm_base_commit']==('ef89576c224aeeaeaea71428f1c368697009b6f6' if legacy else BASE)
    assert start['max_jobs'] is None;assert start['max_rounds']==6000 if start['phase']=='FORMAL' else 1<=start['max_rounds']<=30
    assert start['max_jobs'] is None and start['interval']==60 and start['horizon']==180 and start['seed']==0 and not start['neutral']
    assert start['numeric_environment']==NUMERIC
    assert (start['python'],start['numpy'],start['scipy'],start['cvxpy'])==('3.10.10','1.26.4','1.13.1','1.6.5')
    paths={}
    for kind,entry in start['inputs'].items():
        p=(ROOT/entry['relative']).resolve();assert p.is_relative_to(ROOT) and sha(p)==entry['sha256'];paths[kind]=p
    rows=input_rows(paths['workload'],N);nodes={n['id']:n for n in load(paths['cluster'])};response=AuditResponses(paths['responses'])
    apps={r['name']:r['application'] for r in rows};costs=app_costs()
    for app,v in start['costs'].items():assert all(c==costs[app] for c in v.values())
    stats={r['name']:dict(job=r['name'],application=r['application'],arrival=float(r['time']),completion=None,waiting=0.,training=0.,recovery=0.,progress=0.,segments=0) for r in rows}
    node_rows=[];integrals={n:[0.,0.,0.] for n in nodes};last={};remaining={};seen=set();complete=set();last_end={};batches={};restore_kinds={};counts=Counter();selection=Counter();selection_nonempty=Counter();transitions=Counter();recovery_by_kind=Counter();times=[];times_all=[];components=defaultdict(list);aux=Counter();segment_checks=0;round_count=0
    with gzip.open(d/'events.jsonl.gz','rt',encoding='utf8') as f:
        for line in complete_lines(f,term):
            r=json.loads(line);assert r['round']==round_count and r['time']==60*round_count and r['version']==start['version'] and r['method']==start['method'];round_count+=1
            cur={k:a for k,a in last.items() if k not in complete};assert cur==r['current'] and set(r['started'])==seen
            locks={k:a for k,a in cur.items() if remaining.get(k,0)>EPS};assert locks==r['locks'] and r['lock_remaining']=={k:remaining[k] for k in locks}
            p=r['plan'];witness=r['lock_repaired_gpu_plan'];raw=r['raw_sia_plan'];assert set(p)==set(witness)==set(raw)
            for k,x in p.items():
                assert all(x[f]==witness[k][f] for f in ('name','gpu_type','gpus','nodes','atomic_bsz','accum_steps'))
                assert all(x[f]==raw[k][f] for f in ('gpu_type','gpus'))
            assert r['phase']==start['phase'] and r['gpu_stage_calls']==r['commit_calls']==1 and r['provenance_fingerprint']==start['provenance_fingerprint']
            if not legacy:assert r['actual_stage_choose_calls']==1
            for k in cur:
                pre=r['pre_gpu'][k];assert pre['current_cluster']==cur[k]['gpu_type'] and pre['placement']==[cur[k]['gpus']]
                assert {f:pre[f] for f in ('atomic_bsz','accum_steps')}==batches[k]
            if start['method']=='CAPRA-CoPack':
                assert p==witness
                a=audit_copack_selection(r,nodes,apps,response,start['costs'])
            else:
                smart_round(r,start,nodes)
                if start['method']=='SIA-SMART-AUX':
                    assert p==witness;a=check_f_only(r,nodes,apps,response,costs)
                    assert all(x['node']==snode for k,x in a.items() for snode in [r['selection']['f_reference']['output_plan'][k]['node']]),'AUX_CHANGED_STABLE_NODE'
                else:a=check_smart_proportional(r,nodes,apps,response,costs)
            assert a==r['allocations']
            use=check_alloc(p,a,nodes,apps,response,locks);assert use==r['node_usage']
            s=r['selection'];selection[s['selected']]+=1;counts[s.get('P_status','NOT_COPACK')]+=1;times_all.append(r['decision_seconds'])
            if p:
                times.append(r['decision_seconds']);selection_nonempty[s['selected']]+=1;counts['nonempty_rounds']+=1
                counts['nonempty_P_'+s.get('P_status','LEGACY')]+=1
                if 'timing' in s:
                    for k,v in s['timing'].items():components[k].append(v)
                for k in ('gpu_stage_seconds','commit_seconds'):components[k].append(r[k])
            events={e['job']:e for e in r['transitions']};assert len(events)==len(r['transitions'])
            for k in set(cur)|set(p):
                x=a.get(k);old=cur.get(k);t=prediction(k,x,cur,locks,r['lock_remaining'],apps,costs,seen)
                if k in p:
                    assert r['commit_predictions'][k]==t;close(r['post_commit_remaining'][k],t['delay'])
                if t['kind'] not in ('unchanged','locked'):
                    e=events.pop(k);assert e['old']==old and e['new']==x and e['kind']==t['kind'];close(e['cost'],t['new_cost']);transitions[t['kind']]+=1
                if x is not None and t['gpu_change']:
                    remaining[k]=t['new_cost'];seen.add(k);counts['new_transition_cost_seconds']+=t['new_cost']
                    batch_equal=k in batches and batches[k]=={f:p[k][f] for f in ('atomic_bsz','accum_steps')}
                    if t['kind']=='start':category='first_start'
                    elif t['kind']=='resume':category='resume'
                    elif t['kind']=='migration' and old['gpu_type']==x['gpu_type'] and old['gpus']==x['gpus'] and batch_equal:category='pure_node_migration';counts['pure_node_migrations']+=1
                    else:category='GPU_type_shape_or_batch_with_node_change';counts['configuration_or_combined_changes']+=1
                    restore_kinds[k]=category
            assert not events
            for e in r['executions']:
                k=e['job'];st=stats[k];assert k not in complete and st['completion'] is None
                close(e['start'],last_end.get(k,st['arrival']));close(st['progress'],e['progress_before']);assert e['allocation']==a.get(k)
                close(e['end']-e['start'],e['waiting']+e['training']+e['recovery'])
                restore=min(remaining.get(k,0),e['end']-e['start']) if e['allocation'] else 0.;close(restore,e['recovery'])
                if e['allocation']:remaining[k]=max(0.,remaining.get(k,0)-restore)
                close(e['rescale_remaining'],remaining.get(k,0));recovery_by_kind[restore_kinds.get(k,'none')]+=restore
                close(sum(seg['seconds'] for seg in e['segments']),e['training']);last_progress=e['progress_before']
                if e['segments']:close(e['segments'][0]['start'],e['start']+restore)
                for seg in e['segments']:
                    x=e['allocation'];assert x is not None;close(seg['before'],last_progress)
                    expected=response.rho(apps[k],x['gpus'],x['cpu'],x['ram']);assert abs(seg['rho']-expected)<1e-9 and abs(x['rho']-expected)<1e-9
                    residual=seg['after']-seg['before']-seg['raw_rate']*seg['rho']*seg['seconds'];tolerance=.500001*seg['raw_rate']*seg['rho'] if seg['rounding'] else 1e-6
                    assert abs(residual)<=tolerance+1e-6,'RHO_ONCE_PROGRESS';last_progress=seg['after'];segment_checks+=1
                close(last_progress,e['progress_after']);assert e['progress_after']+1e-9>=e['progress_before']
                if e['allocation'] is None:assert e['training']==e['recovery']==0
                for name in ('waiting','training','recovery'):st[name]+=e[name]
                st.update(progress=e['progress_after'],completion=e['completion_time'],segments=st['segments']+len(e['segments']))
                if e['allocation']:
                    x=e['allocation'];duration=e['end']-e['start']
                    for i,name in enumerate(('gpus','cpu','ram')):integrals[x['node']][i]+=x[name]*duration
                    n=nodes[x['node']];g=x['gpus'];cp=n['cpu']*g/n['gpus'];mp=n['ram']*g/n['gpus'];train=e['training']
                    aux['training_seconds']+=train;aux['rho_seconds']+=train*x['rho'];aux['above_proportion_seconds']+=train*(x['rho']>response.rho(apps[k],g,cp,mp)+EPS)
                    cd=x['rho']-response.rho(apps[k],g,cp,x['ram']);md=x['rho']-response.rho(apps[k],g,x['cpu'],mp)
                    aux['CPU_conditional_rho_seconds']+=train*cd;aux['RAM_conditional_rho_seconds']+=train*md;aux['CPU_positive_training_seconds']+=train*(cd>EPS);aux['RAM_positive_training_seconds']+=train*(md>EPS)
                if e['completion_time'] is not None:complete.add(k)
                last_end[k]=e['end'];batches[k]=e['batch_after']
            assert r['completed']==len(complete) and r['total']==N
            if not historical:assert r['gpu_stage_seconds']+s['candidate_seconds']+r['commit_seconds']<=r['decision_seconds']+1e-6
            node_rows.extend(dict(round=r['round'],time=r['time'],node=n,gpus=use[n][0],cpu=use[n][1],ram=use[n][2]) for n in nodes);last=a
    assert term.get('rounds') in (None,round_count) and term.get('completed') in (None,len(complete))
    all_done=len(complete)==N;valid=term['status']=='ALL_COMPLETE' and all_done;failed=term['status'] in ('IMPLEMENTATION_ERROR','AUDIT_ERROR')
    for k,st in stats.items():
        st['submitted']=st['arrival']<=(term.get('simulated_seconds') if term.get('simulated_seconds') is not None else round_count*60);st['completed']=st['completion'] is not None;st['censored']=not st['completed'];st['jct']=st['completion']-st['arrival'] if st['completed'] else None
        if st['jct'] is not None:close(st['jct'],st['waiting']+st['training']+st['recovery'])
    jcts=[st['jct'] for st in stats.values()] if valid else []
    submitted=sum(st['submitted'] for st in stats.values());totals={k:sum(st[k] for st in stats.values()) for k in ('waiting','training','recovery')}
    training=aux['training_seconds'];summary=dict(version=start['version'],phase=start['phase'],method=start['method'],scenario=start.get('scenario',start.get('scenario_id')),execution_status='FAILED' if failed else ('COMPLETE' if valid else 'PARTIAL'),audit_status='FAIL' if failed else 'PASS',formal_performance_experiment='FAILED' if failed else ('COMPLETE' if valid else 'PARTIAL'),termination_reason=term['status'],expected_job_count=N,jobs_loaded_count=N,submitted_count=submitted,arrived_count=submitted,completed_count=len(complete),censored_count=N-len(complete),mean_jct=float(np.mean(jcts)) if jcts else None,median_jct=float(np.quantile(jcts,.5)) if jcts else None,p95_jct=float(np.quantile(jcts,.95)) if jcts else None,p99_jct=float(np.quantile(jcts,.99)) if jcts else None,makespan=max(st['completion'] for st in stats.values())-min(st['arrival'] for st in stats.values()) if valid else None,total_waiting=totals['waiting'] if valid else None,total_training=totals['training'] if valid else None,total_recovery=totals['recovery'] if valid else None,observed_prefix_totals=totals,rounds=round_count,decision_distribution=distribution(times),decision_all_rounds=distribution(times_all),component_times={k:distribution(v) for k,v in components.items()},selection_all_rounds=dict(selection),selection_nonempty_rounds=dict(selection_nonempty),counts=dict(counts),transitions=dict(transitions),actual_recovery_by_last_transition=dict(recovery_by_kind),node_allocated_resource_seconds=integrals,segment_checks=segment_checks,training_auxiliary_metrics={k:v/training for k,v in aux.items() if k!='training_seconds'} if training else {},actual_training_seconds=training,decision_wall_charged_to_JCT=False,quantile_definition='numpy.quantile(method=linear), q=.5/.95/.99',runner_body_wall_seconds=term['wall_seconds'],audit_recompute_wall_seconds=time.perf_counter()-began,result_origin='READ_ONLY_R8_REGRESSION' if legacy else 'NEW_EXECUTION_R9',algorithm_base_commit=start.get('algorithm_base_commit'),actual_execution_head=start.get('actual_execution_head'))
    summary.update(metrics(list(stats.values()),N,term['status'],not failed))
    checks=dict(status='PASS' if not failed else 'FAIL',raw_rounds=round_count,segment_checks=segment_checks,method=start['method'],pure_selection_checks='REAL_R9_METHODS_DYNAMIC_N_SMART_AUX_COPACK_AND_EXECUTION_LEDGER',no_production_scheduler_calls=True,sealed_source_unchanged=True)
    return summary,list(stats.values()),node_rows,checks

def derive_and_write(directory):
    d=Path(directory).resolve();assert d.is_relative_to(RUN) and not (d/'evidence_hashes.json').exists()
    s,j,n,ch=audit_records(d);write_table(d/'per_job.csv',j,list(j[0]));write_table(d/'node_resources.csv',n,['round','time','node','gpus','cpu','ram']);dump(d/'summary.json',s);dump(d/'independent_audit.json',ch)
    dump(d/'evidence_hashes.json',{p:sha(d/p) for p in ('start.json','events.jsonl.gz','termination.json','summary.json','per_job.csv','node_resources.csv','independent_audit.json')});return s
