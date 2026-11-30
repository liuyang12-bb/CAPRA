"""Independent recorded arithmetic only; no production selector/allocator calls."""
from .common import *
import argparse,gzip,itertools,math
from collections import defaultdict
from capra.audit_copack_r8 import AuditResponses,check_alloc
from capra.audit_r4 import score,app_costs,close
from capra.audit_direct_r5 import same_score,complete_better
from capra.audit_ram_r2 import verify_trace
from capra.audit_pool_copack_r8 import verify_pool,h,canon
from capra.audit_proxy_copack_r8 import verify_proxy
from capra.audit_guard_selection_r7 import audit_guard
def check_record(q,response,costs):
    nodes={n['id']:n for n in q['nodes']};p=q['plan'];a=q['allocations'];assert set(p)==set(a)==set(q['layout'])==set(q['apps'])
    for app,v in q['costs'].items():assert all(c==costs[app] for c in v.values())
    check_alloc(p,a,nodes,q['apps'],response,{})
    for k,x in a.items():
        assert x['node']==q['layout'][k];n=nodes[x['node']];g=x['gpus'];floor=response.rho(q['apps'][k],g,g*n['cpu']/n['gpus'],g*n['ram']/n['gpus']);assert x['rho']>=floor-1e-9
    expected=score(a,q['current'],{}, {},q['apps'],costs,set(q['started']));same_score(expected,q['score']);close(q['sumrho'],math.fsum(x['rho'] for x in a.values()));close(q['sumrho']-expected['phi'],q['recovery_weighted_loss']);check_alloc(p,q['proportional_allocations'],nodes,q['apps'],response,{})
    for k,x in q['proportional_allocations'].items():
        n=nodes[x['node']];close(x['cpu'],x['gpus']*n['cpu']/n['gpus']);close(x['ram'],x['gpus']*n['ram']/n['gpus'])
    same_score(score(q['proportional_allocations'],q['current'],{}, {},q['apps'],costs,set(q['started'])),q['proportional_score']);traces=q['allocator']['ram_traces']
    for i,t in enumerate(traces):assert t['trace_id']==i;verify_trace(t,nodes[t['node']],q['apps'],response,{})
    for nid,meta in q['allocation_meta'].items():assert traces[meta['ram_trace_id']]['final']=={k:x for k,x in a.items() if x['node']==nid}
    return expected
def mechanism():
    began=time.monotonic();d=RUN/'mechanism';response=AuditResponses(ROOT/RESPONSE);costs=app_costs();groups=defaultdict(list);count=0
    for name in ('M1_layout_records.jsonl.gz','M2_layout_records.jsonl.gz'):
        with gzip.open(d/name,'rt',encoding='utf8') as f:
            for line in f:q=json.loads(line);check_record(q,response,costs);groups[q['condition']].append(q);count+=1
    assert count==94 and len(groups['M1'])==70
    for label,qs in groups.items():
        ids=sorted(qs[0]['plan']);first=sorted(n['id'] for n in qs[0]['nodes'])[0];n=4 if label=='M1' else 2;expected={tuple(c) for c in itertools.combinations(ids,n)};actual={tuple(sorted(k for k,v in q['layout'].items() if v==first)) for q in qs};assert actual==expected and len(qs)==len(expected)
        for q in qs:
            assert all(sum(x['gpus'] for x in q['allocations'].values() if x['node']==nd['id'])==8 for nd in q['nodes'])
    assert set(groups)=={'M1','M2-A','M2-B','M2-C','M2-D'};summary=load(d/'summary.json');assert summary['Job_step_calls']==summary['commit_calls']==summary['GPU_stage_calls']==0
    for q in summary['manual_witnesses']:
        actual=math.fsum(response.rho(x['application'],x['gpus'],x['cpu'],x['ram']) for x in q['allocations']);close(actual,q['actual_response_sumrho']);assert round(actual,3)==q['prompt_three_decimal_check']
    m3=[]
    with gzip.open(d/'M3_transition_records.jsonl.gz','rt',encoding='utf8') as f:
        for line in f:q=json.loads(line);check_record(q,response,costs);m3.append(q)
    assert len(m3)==24 and {(q['condition'],q['state'],q['target']) for q in m3}=={(c,s,t) for c in groups if c!='M1' for s in ('new','stable_separated','stable_mixed') for t in ('separated','mixed')}
    csv=read_csv(d/'M3_transition_costs.csv');assert len(csv)==96
    for row in csv:
        q=next(q for q in m3 if (q['condition'],q['state'],q['target'])==(row['condition'],row['state'],row['target']));tr=q['score']['jobs'][row['job']];assert row['kind']==tr['kind'];close(float(row['delay']),tr['delay']);close(float(row['candidate_Phi']),q['score']['phi'])
    with gzip.open(d/'M1_copack_search.json.gz','rt',encoding='utf8') as f:r=json.load(f)
    assert r['no_commit'] and r['no_Job_step'];s=r['selection'];nodes={n['id']:n for n in r['nodes']};checks=s['contract_checks'];assert [q['where'] for q in checks]==['BEFORE_G','AFTER_G','AFTER_P'];snapshot=dict(witness=r['plan'],current={},locks={},remaining={},started=[],nodes=r['nodes'],apps=r['apps'],response=response.data,pre_gpu={},costs=r['costs']);assert all(q['state']==digest(snapshot) for q in checks);assert h(s['g_trace'])==s['g_trace_hash']
    # Pure G audit signature is adapted from recorded immutable contract snapshots;
    # no artificial commit event or production optimizer is introduced.
    view=dict(r,method='CAPRA-Direct-G',selection=s['g_trace'],allocations=s['G_allocations'],lock_remaining=r['remaining'],live_before_fingerprint=checks[0]['state'],live_after_candidate_fingerprint=checks[-1]['state'],pre_snapshot_seconds=0.);ga=audit_guard(view,nodes,r['apps'],response,r['costs']);same_score(score(ga,{}, {}, {},r['apps'],costs,set()),s['G_score']);p=s['P'];outer=dict(r,method='CAPRA-CoPack',lock_remaining=r['remaining'])
    for typ in p['types']:verify_pool(typ,s['contract'],nodes,{},r['apps'],response)
    verify_proxy(p,outer,nodes,r['apps'],response,r['costs'],'CAPRA-CoPack');traces=p['allocator']['ram_traces'] if p.get('allocator') else []
    for t in traces:verify_trace(t,nodes[t['node']],r['apps'],response,{})
    candidates=[]
    for typ in p['types']:
        for exact in typ.get('exact',[]):
            if exact['complete']:
                check_alloc(r['plan'],exact['allocations'],nodes,r['apps'],response,{});es=score(exact['allocations'],{}, {}, {},r['apps'],costs,set());same_score(es,exact['score']);candidates.append((es,exact['allocations']))
    selected=ga
    if p['status']=='P_COMPLETE':
        assert len(p['types'])==1 and len(candidates)==4;bp,ba=candidates[0]
        for v,a in candidates[1:]:
            if complete_better(v,bp):bp,ba=v,a
        same_score(bp,p['score']);assert p['allocations']==ba
        if complete_better(bp,s['G_score']):selected=ba
    assert selected==r['allocations'] and s['selected']==('P' if selected!=ga else 'G');value=score(selected,{}, {}, {},r['apps'],costs,set());coverage=load(d/'M1_copack_coverage.json');oracle=max(q['score']['phi'] for q in groups['M1']);close(value['phi'],coverage['selected_phi']);close(oracle,coverage['exhaustive_best_phi']);close(oracle-value['phi'],coverage['gap_phi']);assert len(p['types'][0]['pool'])==coverage['pool_count']==70 and len(candidates)==coverage['top4_complete_count']==4
    files={q.relative_to(ROOT).as_posix():sha(q) for q in d.rglob('*') if q.is_file() and q.name!='independent_audit.json'};rec=dict(status='PASS',layout_records=94,M1_labeled_layouts=70,M2_labeled_layouts=24,M3_candidates=24,M3_per_job_rows=96,CoPack_original_pool_proxy_allocator_traces_verified=True,no_production_selector_or_allocator_calls=True,files_sha256=files,wall_seconds=time.monotonic()-began);dump(d/'independent_audit.json',rec);print(json.dumps(dict(event='R10_MECHANISM_AUDIT_PASS',records=94,transitions=96,seconds=rec['wall_seconds'])),flush=True)
def formal(directory,output):
    import capra.audit_copack_eval_r9 as library
    d=Path(directory).resolve();out=Path(output).resolve();assert d.is_relative_to(RUN) and out.is_relative_to(d) and not out.exists();out.mkdir();start=load(d/'start.json');assert start['version']==VERSION and start['r9_baseline']==BASE;manifest=load(ROOT/start['manifest_path']);assert sha(ROOT/start['manifest_path'])==start['manifest_sha256'];spec=next(c for c in manifest['cells'] if c['index']==start['cell_index']);assert start['workload_seed']==spec['seed'] and start['runtime_seed']==0 and start['method']==spec['method'];assert all(start['inputs'][k]['sha256']==spec[k+'_sha256'] for k in ('workload','cluster','responses'))
    library.VERSION=VERSION;library.BASE=ALGORITHM;s,j,n,ch=library.audit_records(d);s.update(result_origin='NEW_EXECUTION_R10',workload_seed=start['workload_seed'],r9_baseline=BASE,scenario=spec['scenario']);ch.update(r10_method_contracts=True,seed_definition='workload seed only; runtime0',no_production_scheduler_calls=True);table(out/'per_job.csv',j);table(out/'node_resources.csv',n,['round','time','node','gpus','cpu','ram']);dump(out/'summary.json',s);dump(out/'independent_audit.json',ch)
    from .opportunity_log import derive
    derive(d,out);dump(out/'audit_complete.json',dict(status='AUDIT_EXECUTED',files_sha256={p.name:sha(p) for p in out.iterdir() if p.is_file()}));print(json.dumps(dict(event='R10_FORMAL_AUDIT_END',status=ch['status'],completed=s['completed_count'],expected=s['expected_job_count'])),flush=True)
def main():
    p=argparse.ArgumentParser();p.add_argument('--mechanism',action='store_true');p.add_argument('--directory');p.add_argument('--output');a=p.parse_args()
    if a.mechanism:mechanism()
    else:formal(a.directory,a.output)
if __name__=='__main__':main()
