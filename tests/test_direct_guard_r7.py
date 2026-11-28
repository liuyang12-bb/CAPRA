"""Finite R7 integration/math checks; no complete smoke, GPU MIP or training loop."""
from pathlib import Path
import unittest,time,os,json,gzip,csv,itertools,copy,sys
from types import SimpleNamespace
from dataclasses import asdict,replace
from unittest import mock
from capra.protocol_direct_guard_r7 import ROOT,RUN,load,dump,StopTracker
from capra.contracts import Node,JobGpuPlan,Allocation,serialized
from capra.response_v2 import V2Responses
from capra.placement_direct_r5 import DirectPlacement,better_complete,better_node
from capra.placement_direct_guard_r7 import select_guard,current_candidate
from capra.placement_r4 import create_placement
from capra.remaining_loss_direct_r7 import remaining_loss
from capra.feasibility_direct_r5 import can_finish
from capra.audit_loss_direct_r7 import independent_cost,pure_transition,verify_loss
from capra.audit_direct_r5 import possible
from capra.audit_guard_selection_r7 import audit_guard
from capra.runtime_direct_guard_r7 import decide
from test_direct_eval_r6 import fake_job
OUT=Path(os.environ['R7_VALIDATION_ARTIFACTS'])

def fixture(state='running'):
    nodes=[Node('dgx-ext:0','dgx-ext',8,24.,500.),Node('dgx-ext:1','dgx-ext',8,24.,500.)];r=V2Responses(ROOT/'data/scenarios_r1/responses_cm.json');p={'c':JobGpuPlan('c','dgx-ext',1,'dgx-ext:1',1,0)};apps={'c':'cifar10'};cpu=6. if state=='locked' else 3.;a=Allocation('dgx-ext:1','dgx-ext',1,cpu,62.5,r.rho('cifar10',1,cpu,62.5));cur={} if state=='new' else {'c':a};locks={'c':a} if state=='locked' else {};rem={'c':30.} if locks else {};pre={} if not cur else {'c':dict(current_cluster='dgx-ext',placement=[1],atomic_bsz=1,accum_steps=0)}
    return p,nodes,apps,r,cur,locks,rem,{'cifar10':{'dgx-ext':50.}},set(cur),pre

def diagnostics():
    fixed=[('saturn8_dense05_cm',107),('saturn7_dense05_original',9),('saturn7_dense05_cm',9),('saturn8_dense05_original',5),('saturn8_dense05_cm',5),('saturn7_dense05_original',144),('saturn7_dense05_cm',31),('saturn8_dense05_cm',18)];saved={};results=[]
    for scenario in dict.fromkeys(s for s,_ in fixed):
        d=ROOT/'runs/direct_eval_r6/CAPRA_V2_DIRECT_EVAL_R6'/scenario/'CAPRA-Direct/attempt01';wanted={v for s,v in fixed if s==scenario};previous=None
        with gzip.open(d/'events.jsonl.gz','rt',encoding='utf8') as f:
            for line in f:
                record=json.loads(line)
                if record['round'] in wanted:saved[scenario,record['round']]=(record,previous,load(d/'start.json'))
                previous=record
                if record['round']>=max(wanted):break
    for scenario,rid in fixed:
        rec,previous,start=saved[scenario,rid];nodes=[Node(**x) for x in load(ROOT/start['inputs']['cluster']['relative'])];nm={n.id:asdict(n) for n in nodes};response=V2Responses(ROOT/start['inputs']['responses']['relative']);rows=list(csv.DictReader((ROOT/start['inputs']['workload']['relative']).open(encoding='utf8',newline='')));apps={r['name']:r['application'] for r in rows};witness={k:JobGpuPlan(**x) for k,x in rec['plan'].items()};cur={k:Allocation(**x) for k,x in rec['current'].items()};locks={k:Allocation(**x) for k,x in rec['locks'].items()};rem=rec['lock_remaining'];seen=set(rec['started']);pre={}
        ex={e['job']:e for e in previous['executions']}
        for k,a in cur.items():
            assert previous['allocations'][k]==rec['current'][k] and ex[k]['batch_after']==rec['batch_before'][k]
            pre[k]=dict(current_cluster=previous['plan'][k]['gpu_type'],placement=[previous['plan'][k]['gpus']],**ex[k]['batch_after'])
        args=(witness,nodes,apps,response,cur,locks,rem,start['costs'],seen)
        original=DirectPlacement(*args);_,old=original.select();historical=rec['selection']['candidates'][-1]
        assert old['candidates'][-1]['allocations']==historical['allocations']
        result=dict(scenario=scenario,round=rid,status='PASS',phase='DIAGNOSTIC_PLACEMENT_ONLY',pre_snapshot_origin='Reconstructed from R6 batch_before and previous actual commit/execution; no live Job restored',input_record=rec,pre_gpu=pre,methods={})
        for method,variant in [('CAPRA-Direct-G','R5'),('CAPRA-Direct-GL','REMAINING_LOSS_LB_V1')]:
            a,s=select_guard(*args,pre,variant)
            raw=dict(method=method,plan=rec['plan'],allocations=serialized(a),current=rec['current'],locks=rec['locks'],lock_remaining=rem,started=rec['started'],selection=s,pre_gpu=pre,pre_snapshot_seconds=0.,live_before_fingerprint='PLACEMENT_RECONSTRUCTION_ONLY',live_after_candidate_fingerprint='PLACEMENT_RECONSTRUCTION_ONLY')
            audit_guard(raw,nm,apps,response,start['costs']);result['methods'][method]=s
        gs=result['methods']['CAPRA-Direct-G'];gl=result['methods']['CAPRA-Direct-GL']
        assert gs['order']==old['order'] and gs['candidates'][-1]['allocations']==historical['allocations']
        if (scenario,rid)==('saturn8_dense05_cm',107):
            assert len(witness)==19 and not locks
            for s in (gs,gl):
                c=s['candidates'][2];assert c['feasible'];assert abs(c['score']['phi']-21.59008)<1e-7 and c['score']['total_delay']==0
                assert abs(sum(x['rho'] for x in c['allocations'].values())-21.59008)<1e-7 and s['phi']>=c['score']['phi']-1e-9
            for variant in ('R5','REMAINING_LOSS_LB_V1'):
                _,fallback=select_guard(*args,pre,variant,budget_seconds=0.)
                assert fallback['selected']==fallback['best_guard'] and fallback['selected'] in ('K','C') and fallback['D_status']=='D_NOT_STARTED_BUDGET'
            prefix={k:x['node'] for k,x in rec['locks'].items()};target=next(x for x in old['steps'] if x['job']=='cifar10-80');index=target['index']
            for step in old['steps'][:index]:prefix[step['job']]=step['chosen_node']
            U=old['order'][index+1:];assert set(U)=={'cifar10-83','cifar10-84','cifar10-86'};fixed_options=[]
            for option in target['candidates']:
                trial=dict(prefix,**{'cifar10-80':option['node']});lb=remaining_loss(original.contract,nodes,apps,response,cur,locks,rem,start['costs'],seen,option['can_finish'],U)
                verify_loss(lb,option['can_finish'],original.contract,nm,apps,response,rec['current'],rec['locks'],rem,start['costs'],seen,trial,U)
                fixed_options.append(dict(node=option['node'],delta=option['delta'],LB=lb['loss_lower_bound'],Q=option['delta']-lb['loss_lower_bound'],details=lb))
            left,right=sorted(fixed_options,key=lambda x:x['node']);assert abs(left['delta']-.1)<1e-7 and abs(left['LB'])<1e-9
            assert abs(right['delta']-.1638888888888889)<1e-7 and abs(right['LB']-50/180)<1e-7 and left['Q']>right['Q']+1e-9
            assert next(g for g in left['details']['groups'] if g['gpu_type']=='dgx-ext')['effective_capacities']=={'dgx-ext:0':0,'dgx-ext:1':3}
            assert next(g for g in right['details']['groups'] if g['gpu_type']=='dgx-ext')['effective_capacities']=={'dgx-ext:0':1,'dgx-ext:1':2}
            result['R107']=dict(A_guard='PASS',B_fixed_prefix='PASS',fixed_prefix_options=fixed_options,C_full_D_L='RECORDED_WITHOUT_REQUIRED_OPTIMUM',original_current_phi=21.59008,original_D_phi=historical['score']['phi'],full_D_L_phi=gl['candidates'][-1]['score']['phi'],G_winner=gs['selected'],GL_winner=gl['selected'],G_phi=gs['phi'],GL_phi=gl['phi'])
        dump(OUT/'diagnostics'/f'{scenario}_r{rid}.json',result);results.append(dict(scenario=scenario,round=rid,status='PASS',output=(OUT/'diagnostics'/f'{scenario}_r{rid}.json').relative_to(ROOT).as_posix(),R107=result.get('R107')))
    dump(OUT/'diagnostics_index.json',results)

class R7Tests(unittest.TestCase):
    def test_01_shared_guards_and_original_D_equivalence(self):
        for state in ('new','running','locked'):
            args=fixture(state);w,n,a,r,c,l,rem,cost,seen,pre=args;original=DirectPlacement(*args[:-1]);_,old=original.select();reference={k:JobGpuPlan(**x) for k,x in old['f_reference']['output_plan'].items()};legacy=create_placement(reference,n,a,r,c,l,rem,cost,seen,method='CAPRA-FK',allocator_mode='ram_slack_v1');expectedK=legacy.retained();traces=[]
            for variant in ('R5','REMAINING_LOSS_LB_V1'):
                with mock.patch('capra.placement.Placement.select',side_effect=AssertionError('SELECT_FORBIDDEN')),mock.patch('capra.placement.Placement.reordered',side_effect=AssertionError('R_FORBIDDEN')),mock.patch.object(DirectPlacement,'select',side_effect=AssertionError('OLD_SELECT_FORBIDDEN')):
                    alloc,s=select_guard(*args[:-1],pre,variant)
                self.assertEqual(s['candidates'][0]['allocations'],old['candidates'][0]['allocations']);self.assertEqual(s['candidates'][1]['allocations'],serialized(expectedK['allocations']));self.assertEqual(s['candidates'][1]['mapping'],expectedK['mapping']);traces.append(s)
            def semantic(value):
                if isinstance(value,dict):return {k:semantic(v) for k,v in value.items() if not k.endswith('seconds')}
                if isinstance(value,list):return [semantic(v) for v in value]
                return value
            self.assertEqual(semantic(traces[0]['candidates'][:3]),semantic(traces[1]['candidates'][:3]));self.assertEqual(traces[0]['order'],old['order']);self.assertEqual(traces[0]['candidates'][-1]['allocations'],old['candidates'][-1]['allocations'])
            with mock.patch.object(DirectPlacement,'construct_d',side_effect=AssertionError('ORIGINAL_D_ONLINE_FORBIDDEN')):select_guard(*args[:-1],pre,'REMAINING_LOSS_LB_V1')
        z=list(fixture());z[7]={'cifar10':{'dgx-ext':0.}};g=select_guard(*z[:-1],z[-1],'R5')[1];gl=select_guard(*z[:-1],z[-1],'REMAINING_LOSS_LB_V1')[1];self.assertEqual(g['candidates'][-1]['allocations'],gl['candidates'][-1]['allocations'])

    def test_02_C_exact_and_no_allocator_identity(self):
        for state in ('running','locked'):
            args=fixture(state)
            with mock.patch('capra.ram_slack.RepairAllocator.solve',side_effect=AssertionError('C_ALLOCATOR')),mock.patch('capra.identity.reference',side_effect=AssertionError('C_REFERENCE')),mock.patch('capra.identity.stabilize',side_effect=AssertionError('C_IDENTITY')):c,a=current_candidate(*args)
            self.assertEqual(a,args[4]);self.assertEqual(c['score']['total_delay'],30. if state=='locked' else 0.)
        args=list(fixture());args[0]={'c':replace(args[0]['c'],atomic_bsz=2)};self.assertEqual(current_candidate(*args)[0]['reason'],'C_BATCH_CHANGED')
        args=list(fixture());args[4]=dict(args[4],other=args[4]['c']);self.assertEqual(current_candidate(*args)[0]['reason'],'C_JOB_SET_CHANGED')
        args=list(fixture());args[4]={'c':replace(args[4]['c'],rho=99.)}
        with self.assertRaisesRegex(AssertionError,'C_RHO'):current_candidate(*args)
        args=list(fixture());args[4]={'c':replace(args[4]['c'],cpu=999.)}
        with self.assertRaisesRegex(AssertionError,'NODE_CAPACITY'):current_candidate(*args)
        args=list(fixture('locked'));args[4]={'c':replace(args[4]['c'],cpu=5.)}
        with self.assertRaisesRegex(AssertionError,'CHECKPOINT_LOCK'):current_candidate(*args)

    def test_03_real_calls_once_and_budget_guard(self):
        for method in ('CAPRA-Direct-G','CAPRA-Direct-GL'):
            w,n,a,r,c,l,rem,cost,seen,pre=fixture();job=fake_job('running');stage=SimpleNamespace(choose=mock.Mock(return_value=(w,dict(original_sia_plan={k:asdict(p) for k,p in w.items()}))))
            from capra.execution import commit_v2
            with mock.patch('capra.runtime_direct_guard_r7.commit_v2',wraps=commit_v2) as commit:allocation,record=decide(stage,[job],0.,c,l,rem,a,n,r,cost,seen,method)
            self.assertEqual(stage.choose.call_count,1);self.assertEqual(commit.call_count,1);self.assertEqual(record['live_before_fingerprint'],record['live_after_candidate_fingerprint'])
        args=fixture();_,s=select_guard(*args[:-1],args[-1],'R5',budget_seconds=0.)
        self.assertEqual(s['D_status'],'D_NOT_STARTED_BUDGET');self.assertEqual(s['selected'],s['best_guard']);self.assertIn(s['selected'],('F','K','C'))
        tick=SimpleNamespace(value=0.);original=DirectPlacement.construct_d
        def expire(p):tick.value=6.;return original(p)
        with mock.patch.object(DirectPlacement,'construct_d',expire):
            _,s=select_guard(*args[:-1],args[-1],'R5',clock=lambda:tick.value)
        self.assertEqual(s['D_status'],'D_BUDGET');self.assertEqual(s['selected'],s['best_guard'])

    def test_04_cost_DP_32_small_states_bruteforce(self):
        receipts=[]
        for index in range(32):
            response=V2Responses(ROOT/'data/scenarios_r1/responses_cm.json');nodes=[Node('dgx-ext:0','dgx-ext',4 if index%3==0 else 8,12. if index%3==0 else 24.,250. if index%3==0 else 500.)]
            if index%4:nodes.append(Node('dgx-ext:1','dgx-ext',8,32.,400.))
            if index==28:nodes.append(Node('aws:0','aws',4,12.,250.))
            count=0 if index==0 else 1+index%6;U=[f'j{k}' for k in range(count)];p={k:JobGpuPlan(k,'aws' if index==28 and i==count-1 else 'dgx-ext',8 if index%7==0 and i==0 else 1+(i%2),'',1,0) for i,k in enumerate(U)};apps={k:'cifar10' for k in p};cur={};locks={};rem={};layout={};cost={'cifar10':{'dgx-ext':0. if index==31 else (240. if index%5==0 else 50.),'aws':70.}};seen=set()
            for i,k in enumerate(U):
                if i%3!=0:
                    typ='aws' if index==28 and i==1 else p[k].gpu_type;g=p[k].gpus if index%2 else 1;old_node=next(n for n in reversed(nodes) if n.gpu_type==typ);cpu=old_node.cpu*g/old_node.gpus;ram=old_node.ram*g/old_node.gpus;cur[k]=Allocation(old_node.id,typ,g,cpu,ram,response.rho(apps[k],g,cpu,ram));seen.add(k)
                elif index%2:seen.add(k)
            if index%5==2 or index in (29,30):
                n=nodes[0];g=n.gpus if index in (29,30) else 1;cpu=n.cpu if index in (29,30) else 6.;ram=n.ram if index in (29,30) else 125.;k='lock';p[k]=JobGpuPlan(k,n.gpu_type,g,n.id,1,0);apps[k]='cifar10';locks[k]=Allocation(n.id,n.gpu_type,g,cpu,ram,response.rho('cifar10',g,cpu,ram));cur[k]=locks[k];rem[k]=25.;layout[k]=n.id;seen.add(k)
            contract={k:{f:getattr(x,f) for f in ('name','gpu_type','gpus','nodes','atomic_bsz','accum_steps')} for k,x in p.items()};nm={n.id:asdict(n) for n in nodes};cs=serialized(cur);ls=serialized(locks);legal=can_finish(contract,nodes,apps,response,locks,layout,U);brute=[]
            for assignment in itertools.product([n.id for n in nodes],repeat=len(U)):
                full=dict(layout,**dict(zip(U,assignment)));ok,_=possible(contract,nm,ls,response,full,[])
                if not ok:continue
                value=0.
                for k,nid in zip(U,assignment):
                    n=nm[nid];g=p[k].gpus;c=g*n['cpu']/n['gpus'];m=g*n['ram']/n['gpus'];rho=response.rho(apps[k],g,c,m);a=dict(node=nid,gpu_type=p[k].gpu_type,gpus=g,cpu=c,ram=m,rho=rho);value+=rho*min(pure_transition(k,a,cs,ls,rem,apps,cost,seen)['delay']/180.,1.)
                brute.append(value)
            self.assertEqual(legal['feasible'],bool(brute),(index,legal))
            if brute:
                log=remaining_loss(contract,nodes,apps,response,cur,locks,rem,cost,seen,legal,U);self.assertAlmostEqual(log['loss_lower_bound'],min(brute),places=8);verify_loss(log,legal,contract,nm,apps,response,cs,ls,rem,cost,seen,layout,U)
            receipts.append(dict(index=index,phase='SYNTHETIC_VALIDATION',jobs=len(U),layouts_examined=len(nodes)**len(U),feasible=legal['feasible'],bruteforce_min=min(brute) if brute else None))
        dump(OUT/'cost_dp_microstates.json',receipts)

    def test_05_fixed_eight_diagnostics_and_R107_ABC(self):diagnostics()

    def test_06_control_and_progress(self):
        from budget_direct_guard_r7 import Budget,BP
        before=load(BP)
        with self.assertRaisesRegex(AssertionError,'EXPLICIT_RESUME'):Budget(resume=False)
        self.assertEqual(before,load(BP));tracker=StopTracker()
        for i in range(40):self.assertIsNone(tracker.update(True,[dict(progress_before=i,progress_after=i+1)],.1))
        for i in range(29):self.assertIsNone(tracker.update(True,[],.1))
        self.assertEqual(tracker.update(True,[],.1),'NO_PROGRESS_30_ROUNDS')
        from scenario_control import Owned,env
        OUT.mkdir(parents=True,exist_ok=True)
        with (OUT/'owned_tree.log').open('w',encoding='utf8') as f:
            job=Owned([sys.executable,'-u','-c',"import subprocess,sys,time;subprocess.Popen([sys.executable,'-c','import time;time.sleep(10)']);print('READY',flush=True);time.sleep(10)"],f,env())
            try:
                end=time.monotonic()+3
                while 'READY' not in (OUT/'owned_tree.log').read_text() and time.monotonic()<end:time.sleep(.02)
                self.assertGreaterEqual(job.active(),2)
            finally:cleanup=job.close()
        self.assertEqual(cleanup['active_after_cleanup'],0);dump(OUT/'owned_cleanup.json',cleanup)
