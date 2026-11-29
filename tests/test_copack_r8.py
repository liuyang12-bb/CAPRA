"""Only bounded new R8 risks; no GPU MIP, Job.step or closed-loop smoke."""
import unittest,time,os,json,gzip,csv,itertools,copy
from pathlib import Path
from types import SimpleNamespace
from unittest import mock
from dataclasses import asdict,replace
from capra.protocol_copack_r8 import ROOT,RUN,load,dump,StopTracker
from capra.contracts import Node,JobGpuPlan,Allocation,serialized
from capra.response_v2 import V2Responses
from capra.placement_copack_r8 import Packing,select_copack,RecordingClock,sealed_hash
from capra.placement_direct_guard_r7 import select_guard
from capra.placement_direct_r5 import better_complete
from capra.pool_copack_r8 import build_type
from capra.audit_pool_copack_r8 import reconstruct,wire
from capra.audit_selection_copack_r8 import audit_selection
from capra.audit_direct_r5 import complete_better
from capra.audit_copack_r8 import AuditResponses
from capra.costs import evaluate
from capra.ram_slack import RepairAllocator
from capra.runtime_copack_r8 import decide
from test_direct_eval_r6 import fake_job
OUT=Path(os.environ['R8_VALIDATION_ARTIFACTS']);OUT.mkdir(parents=True,exist_ok=True)
ENUM_NODE_REQUESTS=0
def response():return V2Responses(ROOT/'data/scenarios_r1/responses_cm.json')
def fixture(sizes=(4,4,2,2,4),apps=None):
    ns=[Node('dgx-ext:0','dgx-ext',8,24.,500.),Node('dgx-ext:1','dgx-ext',8,24.,500.)];names=[f'j{i:02d}' for i in range(len(sizes))];r=response();apps=apps or ['cifar10']*len(names);am=dict(zip(names,apps));p={};use=[0,0]
    # A valid witness is supplied; the P producer is independent of its direction.
    for k,g in zip(names,sizes):
        ni=0 if use[0]+g<=8 else 1;use[ni]+=g;p[k]=JobGpuPlan(k,'dgx-ext',g,ns[ni].id,1,0)
    assert max(use)<=8
    costs={a:{'dgx-ext':{'bert':120.,'cifar10':50.,'ncf':25.}.get(a,50.)} for a in apps}
    return p,ns,am,r,{}, {},{},costs,set(),{}
def pack(args,method='CAPRA-CoPack',clock=lambda:0.,deadline=5.):return Packing(*args[:-1],deadline,clock,method)
def raw(args,result,method):
    w,ns,apps,r,cur,locks,rem,costs,seen,pre=args;s=copy.deepcopy(result.trace);s['contract_checks'].append(dict(s['contract_checks'][0],where='BEFORE_COMMIT'));s['commit_qualification_time']=s['placement_start']
    return json.loads(json.dumps(dict(method=method,selection=s,plan=serialized(w),allocations=serialized(result.allocations),current=serialized(cur),locks=serialized(locks),lock_remaining=rem,started=sorted(seen),pre_gpu=pre,pre_snapshot_seconds=0.,live_before_fingerprint='PURE_INPUT',live_after_candidate_fingerprint='PURE_INPUT',decision_seconds=100.)))
def checked(args,method):
    result=select_copack(*args,method,clock=lambda:0.);r=raw(args,result,method);audit_selection(r,{n.id:asdict(n) for n in args[1]},args[2],args[3],args[7]);return result
def semantic(x):
    if isinstance(x,dict):return {k:semantic(v) for k,v in x.items() if not k.endswith('seconds')}
    if isinstance(x,(list,tuple)):return [semantic(v) for v in x]
    return x
def enumerate_fixture(label,args):
    global ENUM_NODE_REQUESTS
    results={m:checked(args,m) for m in ('CAPRA-CoPack','CAPRA-CoPack-Shape')};x=reconstruct(results['CAPRA-CoPack'].trace['contract'],{n.id:asdict(n) for n in args[1]}, {},args[2],args[3],'dgx-ext');assert len(x['pool'])==x['count']<256;w,ns,apps,r,cur,locks,rem,costs,seen,pre=args;blank={k:replace(p,node='') for k,p in w.items()};allocator=RepairAllocator(blank,ns,apps,r,cur,locks);best=None;bestmask=None;rows=[]
    # Include actual G allocations: its quotas need not be reproduced from layout alone.
    ga=results['CAPRA-CoPack'].guard_allocations;best=evaluate(ga,cur,locks,rem,apps,costs,seen,180.);bestmask='ACTUAL_G'
    for item in x['pool']:
        a={}
        for nid,ids in item['canonical']:
            if ids:
                ENUM_NODE_REQUESTS+=1;assert ENUM_NODE_REQUESTS<=256
                a.update(allocator.solve(nid,ids)[0])
        a={k:a[k] for k in sorted(a)};s=evaluate(a,cur,locks,rem,apps,costs,seen,180.);rows.append(dict(mask=item['mask'],canonical=item['canonical'],score=s,allocations=serialized(a)))
        if better_complete(s,best):best=s;bestmask=item['mask']
    receipt=dict(status='ORACLE_COMPLETE',label=label,scope='All ordered legal proportional-start layouts evaluated by original heuristic allocator, plus actual G; not global CPU/RAM optimum',input=dict(plan=serialized(w),nodes=[asdict(n) for n in ns],apps=apps,costs=costs),pool_count=x['count'],pool_full=True,pool_covers_all_layouts=True,exact_node_requests=allocator.requests,best_score=best,best_mask=bestmask,all_layouts=rows,methods={})
    for m,result in results.items():
        s=result.trace;receipt['methods'][m]=dict(selection=s,oracle_phi_gap=best['phi']-s['phi'],top4_covers_best_mask=bestmask in s['P']['types'][0]['top_masks'] if isinstance(bestmask,int) else None)
    dump(OUT/f'enumeration_{label}.json',receipt);return receipt

class R8Tests(unittest.TestCase):
    def test_01_fragmentation_and_only_two_small_enumerations(self):
        a=enumerate_fixture('A_fragmentation',fixture());b=enumerate_fixture('B_multimember',fixture((4,4,2,2,2,2),['bert','cifar10','cifar10','cifar10','cifar10','cifar10']))
        for x in (a,b):
            groups=[tuple(sorted(len(z) for _,z in row['canonical'])) for row in x['all_layouts']];self.assertTrue(groups)
        # A contains 4+4 and 4+2+2; B includes N4+C2+C2 and C4+C2+C2.
        self.assertTrue(any(sorted(sum(a['input']['plan'][k]['gpus'] for k in ids) for _,ids in row['canonical'])==[8,8] and sorted(len(ids) for _,ids in row['canonical'])==[2,3] for row in a['all_layouts']))
        self.assertTrue(any(all(len(ids)==3 for _,ids in row['canonical']) and all(sum(b['input']['plan'][k]['gpus'] for k in ids)==8 for _,ids in row['canonical']) for row in b['all_layouts']))
        self.assertTrue(any(sorted(len(ids) for _,ids in row['canonical'])==[2,4] for row in b['all_layouts']));dump(OUT/'small_enumeration_receipt.json',dict(status='PASS',enumerations=2,combined_node_requests=ENUM_NODE_REQUESTS,cap=256))
    def test_02_pool_profile_blind_shape_same_pool(self):
        args=fixture((2,2,2,2,2,2));one=checked(args,'CAPRA-CoPack');two=checked(args,'CAPRA-CoPack-Shape')
        self.assertEqual(one.trace['P']['types'][0]['pool_hash'],two.trace['P']['types'][0]['pool_hash']);self.assertEqual(one.trace['P']['types'][0]['pool'],two.trace['P']['types'][0]['pool']);self.assertFalse(two.trace['P']['proxy_groups']);self.assertTrue(all('grid' not in d for d in two.trace['P']['job_node'].values()))
        changed=list(args);changed[2]={k:'bert' for k in args[2]};changed[7]={'bert':{'dgx-ext':120.}};q=pack(changed);build_type(q,'dgx-ext');self.assertEqual(q.trace['types'][0]['pool_hash'],one.trace['P']['types'][0]['pool_hash'])
        dump(OUT/'same_input_pool_control.json',dict(status='PASS',pool_hash=one.trace['P']['types'][0]['pool_hash'],CoPack=one.trace['P'],Shape=two.trace['P']))
    def test_03_joint_q0_no_cross_product_minima_and_no_allocator(self):
        path=OUT/'joint_test_only.json';dump(path,dict(cpu_axis=[4.,8.,12.],ram_axis=[4.,8.,12.],profiles={'x':dict(reference=1.,table=[[.5,.8,1.],[.8,1.,1.1],[1.,1.1,1.2]])}))
        r=V2Responses(path);n=Node('dgx-ext:0','dgx-ext',2,16.,16.);w={'u':JobGpuPlan('u','dgx-ext',1,n.id,1,0)};args=(w,[n],{'u':'x'},r,{}, {},{}, {'x':{'dgx-ext':200.}},set(),{})
        p=pack(args);build_type(p,'dgx-ext')
        with mock.patch.object(RepairAllocator,'solve',side_effect=AssertionError('ALLOCATOR_IN_PROXY')),mock.patch('capra.node_allocator.NodeAllocator.pairs',side_effect=AssertionError('PAIRS_IN_PROXY')):
            g=p.proxy.group(n.id,['u']);d=p.trace['job_node']['u|'+n.id];q=d['grid'][d['chain'][0]];self.assertGreaterEqual(q['rho'],1.-1e-9);self.assertNotEqual((q['cpu'],q['ram']),(4.,4.));self.assertEqual(g['steps'],[]);self.assertEqual(d['alpha'],0.)
        a=Allocation(n.id,'dgx-ext',1,12.,4.,1.);locked=list(args);locked[4]={'u':a};locked[5]={'u':a};locked[6]={'u':200.};locked[8]={'u'};p=pack(locked);build_type(p,'dgx-ext');g=p.proxy.group(n.id,['u']);self.assertEqual(g['used_cpu'],12.);self.assertEqual(g['used_ram'],4.);self.assertEqual(g['steps'],[]);self.assertEqual(p.trace['job_node']['u|'+n.id]['alpha'],0.)
        dump(OUT/'joint_q0_receipt.json',dict(status='PASS',joint_q0=q,groups=p.trace,synthetic_only=True,formal_profiles_unchanged=True))
    def test_04_exact_allocator_equivalence_and_G_seal(self):
        args=fixture((4,4,4,4),['bert','cifar10','bert','cifar10']);result=checked(args,'CAPRA-CoPack');s=result.trace;ga,g=select_guard(*args[:-1],args[-1],'R5',clock=lambda:0.);self.assertEqual(serialized(ga),s['G_allocations']);self.assertEqual(semantic(g['candidates']),semantic(s['g_trace']['candidates']));self.assertEqual(sealed_hash(s['g_trace']),s['g_trace_hash'])
        p=pack(args);alloc=RepairAllocator(p.plan,p.nodes,p.apps,p.response,p.current,p.locks)
        for req in s['P']['exact_requests']:
            actual,meta=alloc.solve(req['node'],req['jobs']);t=s['P']['allocator']['ram_traces'][req['ram_trace_id']];self.assertEqual(serialized(actual),t['final']);self.assertEqual(semantic(alloc.traces[meta['ram_trace_id']]),semantic(t))
        dump(OUT/'allocator_guard_equivalence.json',dict(status='PASS',G_seal=s['g_trace_hash'],exact_requests=len(s['P']['exact_requests'])))
    def test_05_recording_clock_actual_first_and_budget_each_stage(self):
        args=fixture((1,));values=iter([41.,42.]);clock=RecordingClock(lambda:next(values));self.assertIsNone(clock.first);self.assertEqual(clock(),41.);self.assertEqual(clock(),42.);self.assertEqual(clock.first,41.)
        first=SimpleNamespace(n=0)
        def base():first.n+=1;return 7.+first.n*1e-6
        result=select_copack(*args,'CAPRA-CoPack',clock=base);self.assertAlmostEqual(result.trace['placement_start'],7.000002)
        receipts=[]
        for phase in ('enumeration','proxy','exact','merge'):
            tick=SimpleNamespace(t=0.);p=pack(args,clock=lambda:tick.t);original=p.check
            def check(ph,boundary):
                if ph==phase:tick.t=6.
                return original(ph,boundary)
            p.check=check;a,score=p.execute();self.assertIsNone(a);self.assertFalse(p.trace['online_eligible']);self.assertEqual(p.trace['status'],'P_'+phase.upper()+'_BUDGET');receipts.append(p.trace)
        p=pack(args,clock=lambda:6.);self.assertEqual(p.execute(),(None,None));self.assertEqual(p.trace['status'],'P_NOT_STARTED_BUDGET')
        p=pack(args);original=p.check
        def end(ph,boundary):
            if boundary=='final_qualification':p.deadline=0.
            original(ph,boundary)
        p.check=end;self.assertEqual(p.execute(),(None,None));self.assertEqual(p.trace['status'],'P_MERGE_BUDGET');dump(OUT/'budgets.json',dict(status='PASS',stage_fallbacks=receipts,late_qualification=p.trace))
    def test_06_empty_single_node_locks_unsupported_and_pool_truncation(self):
        args=list(fixture((1,)));args[0]={};args[2]={};p=pack(args);self.assertEqual(p.execute(),(None,None));self.assertEqual(p.trace['status'],'P_EMPTY_PLAN')
        args=list(fixture((1,)));args[1]=args[1][:1];p=pack(args);p.execute();self.assertEqual(p.trace['types'][0]['pool_count'],1)
        args=list(fixture((1,)));args[0]={k:replace(v,nodes=2) for k,v in args[0].items()};p=pack(args);p.execute();self.assertEqual(p.trace['status'],'P_UNSUPPORTED_SCOPE')
        # Sixteen one-GPU jobs fill two nodes; 12,870 legal masks, deterministic min256.
        args=fixture((1,)*16);p=pack(args);build_type(p,'dgx-ext');x=reconstruct(p.contract,{n.id:asdict(n) for n in args[1]}, {},args[2],args[3],'dgx-ext');self.assertEqual(wire(p.trace['types'][0]['pool']),wire(x['pool']));self.assertEqual(x['count'],12870);self.assertTrue(p.trace['types'][0]['pool_limit_hit']);dump(OUT/'truncated_pool.json',dict(status='PASS',pool=p.trace['types'][0]))
    def test_07_three_types_24_requests_64_combinations_and_EPS_fold(self):
        nodes=[];w={};apps={};costs={}
        for typ in ('aws','dgx-ext','rtx'):
            for i in range(2):nodes.append(Node(typ+':'+str(i),typ,8,24.,500.))
            for j in range(2):k=typ+str(j);w[k]=JobGpuPlan(k,typ,1,typ+':0',1,0);apps[k]='cifar10'
            costs.setdefault('cifar10',{})[typ]=50.
        args=(w,nodes,apps,response(),{}, {},{},costs,set(),{});result=checked(args,'CAPRA-CoPack');p=result.trace['P'];self.assertEqual(len(p['combinations']),64);self.assertLessEqual(len(p['exact_requests']),24)
        seq=[dict(phi=3.+i*0.6e-9,total_delay=5.-i,total_new_cost=0.,changes=0) for i in range(4)];left=seq[0];right=seq[0]
        for value in seq[1:]:
            if better_complete(value,left):left=value
            if complete_better(value,right):right=value
        self.assertEqual(left,right);dump(OUT/'cross_type_fold.json',dict(status='PASS',requests=len(p['exact_requests']),combinations=len(p['combinations']),sequence=seq,winner=left))
    def test_08_runtime_choose_commit_once(self):
        receipts=[]
        for method in ('CAPRA-CoPack','CAPRA-CoPack-Shape'):
            for state in ('new','running','locked'):
                args=list(fixture((1,)));w={ 'c':JobGpuPlan('c','dgx-ext',1,'dgx-ext:1',1,0)};nodes=args[1];r=args[3];a=Allocation('dgx-ext:1','dgx-ext',1,6. if state=='locked' else 3.,62.5,r.rho('cifar10',1,6. if state=='locked' else 3.,62.5));cur={} if state=='new' else {'c':a};locks={'c':a} if state=='locked' else {};rem={'c':30.} if locks else {};apps={'c':'cifar10'};stage=SimpleNamespace(choose=mock.Mock(return_value=(w,dict(original_sia_plan=serialized(w)))))
                from capra.execution import commit_v2
                with mock.patch('capra.runtime_copack_r8.commit_v2',wraps=commit_v2) as c:actual,rec=decide(stage,[fake_job(state)],0.,cur,locks,rem,apps,nodes,r,{'cifar10':{'dgx-ext':50.}},set(cur),method)
                self.assertEqual(stage.choose.call_count,1);self.assertEqual(c.call_count,1);self.assertEqual(rec['live_before_fingerprint'],rec['live_after_candidate_fingerprint']);self.assertEqual(sealed_hash(rec['selection']['g_trace']),rec['selection']['g_trace_hash']);receipts.append(dict(method=method,state=state,record=rec,allocations=serialized(actual)))
        dump(OUT/'runtime_once.json',dict(status='PASS',cases=receipts))
    def test_09_stop_uses_training_growth(self):
        t=StopTracker()
        for _ in range(40):self.assertIsNone(t.update(True,[dict(progress_after=1.,progress_before=0.)],.1))
        for _ in range(29):self.assertIsNone(t.update(True,[dict(progress_after=0.,progress_before=0.)],.1))
        self.assertEqual(t.update(True,[],.1),'NO_PROGRESS_30_ROUNDS')
    def test_10_exactly_three_R7_G_placement_diagnostics(self):
        fixed=[('saturn7_dense05_cm',83),('saturn8_dense05_cm',105),('saturn8_dense05_cm',108)];index=[]
        for scenario,rid in fixed:
            d=ROOT/'runs/direct_guard_r7/CAPRA_V2_DIRECT_GUARD_R7'/scenario/'CAPRA-Direct-G/attempt01';previous=None;found=None
            with gzip.open(d/'events.jsonl.gz','rt',encoding='utf8') as f:
                for line in f:
                    rec=json.loads(line)
                    if rec['round']==rid:found=rec;break
                    previous=rec
            if found is None or 'pre_gpu' not in found:index.append(dict(scenario=scenario,round=rid,status='NOT_REPLAYABLE',reason='Missing actual pre_gpu'));continue
            rec=found;start=load(d/'start.json');nodes=[Node(**n) for n in load(ROOT/start['inputs']['cluster']['relative'])];nm={n.id:asdict(n) for n in nodes};r=V2Responses(ROOT/start['inputs']['responses']['relative']);apps={x['name']:x['application'] for x in csv.DictReader((ROOT/start['inputs']['workload']['relative']).open(encoding='utf8',newline=''))};w={k:JobGpuPlan(**x) for k,x in rec['plan'].items()};cur={k:Allocation(**x) for k,x in rec['current'].items()};locks={k:Allocation(**x) for k,x in rec['locks'].items()};ex={e['job']:e for e in previous['executions']}
            for k in cur:self.assertEqual(previous['allocations'][k],rec['current'][k]);self.assertEqual(ex[k]['batch_after'],rec['batch_before'][k]);self.assertEqual({f:rec['pre_gpu'][k][f] for f in ('atomic_bsz','accum_steps')},rec['batch_before'][k])
            args=(w,nodes,apps,r,cur,locks,rec['lock_remaining'],start['costs'],set(rec['started']),rec['pre_gpu']);entry=dict(scenario=scenario,round=rid,status='PASS',source=d.relative_to(ROOT).as_posix(),source_execution_head=start['actual_execution_head'],input_record=rec,previous_execution_evidence=previous,phase='PLACEMENT_ONLY_NO_JOB_RESTORATION',methods={})
            for m in ('CAPRA-CoPack','CAPRA-CoPack-Shape'):
                result=select_copack(*args,m);rawrec=raw(args,result,m);audit_selection(rawrec,nm,apps,r,start['costs']);equal=serialized(result.guard_allocations)==rec['allocations'];entry['methods'][m]=dict(selection=result.trace,archived_G_equal=equal,explanation='Identical actual G allocation' if equal else 'Same fixed version and recorded pure input; timing-dependent original D budget can change G. Archived evidence is retained unchanged.')
            path=OUT/'diagnostics'/f'{scenario}_r{rid}.json';dump(path,entry);index.append(dict(scenario=scenario,round=rid,status='PASS',output=path.relative_to(ROOT).as_posix(),G_equal={m:v['archived_G_equal'] for m,v in entry['methods'].items()}))
        dump(OUT/'diagnostics_index.json',index)
