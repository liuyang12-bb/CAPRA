"""Only input/adapter/dynamic-N risks; smoke runs are three separate bounded commands."""
from pathlib import Path
import unittest,os,sys,json,csv,io,hashlib,gzip,copy,random,time
from decimal import Decimal
from dataclasses import asdict,replace
from collections import Counter
from types import SimpleNamespace
from unittest import mock
import numpy as np
from capra.protocol_copack_eval_r9 import *
from capra.contracts import Node,JobGpuPlan,Allocation,serialized
from capra.response_v2 import V2Responses
from capra.runtime_copack_eval_r9 import decide
from capra.execution import commit_v2
from capra.costs import application_costs
from capra.upstream import Job,APPLICATIONS
from capra.gpu_stage_r3 import SmartGpuStage
from capra.metrics_copack_eval_r9 import metrics
from capra.audit_copack_eval_r9 import audit_records
from test_direct_eval_r6 import fake_job
OUT=Path(os.environ['R9_VALIDATION_ARTIFACTS']);OUT.mkdir(parents=True,exist_ok=True)
def semantic(x):
    if isinstance(x,dict):return {k:semantic(v) for k,v in x.items() if not k.endswith('seconds')}
    if isinstance(x,(list,tuple)):return [semantic(v) for v in x]
    return x
def ns():return [Node(**n) for n in load(ROOT/CLUSTER)]
def real_jobs(rows):return [Job(r['name'],{t:APPLICATIONS[t][r['application']] for t in ('aws','dgx-ext','rtx')},float(r['time']),target_num_replicas=int(r['num_replicas']),target_batch_size=int(r['batch_size'])) for r in rows]
class R9Tests(unittest.TestCase):
    def test_01_independent_blob_rows_indices_fields_and_support(self):
        reports=[];response=load(ROOT/RESPONSE)
        for key,s in SOURCES.items():
            blob=git('show',BASE+':'+s['source']);self.assertEqual(hashlib.sha256(blob).hexdigest(),s['source_sha256']);matrix=list(csv.reader(io.StringIO(blob.decode('utf8'),newline='')));self.assertEqual(matrix[0],['name','time','application','num_replicas','batch_size']);eligible=[];filtered=[]
            for index,row in enumerate(matrix[1:]):
                good=row[2] in response['profiles'] and row[2] in {'cifar10','imagenet','bert','deepspeech2'} and Decimal(row[3])==Decimal(row[3]).to_integral_value() and Decimal(1)<=Decimal(row[3])<=Decimal(8)
                if good:eligible.append(index)
                else:filtered.append(index)
            self.assertEqual(len(matrix)-1,s['source_rows']);self.assertEqual(len(eligible),s['eligible']);ordered=sorted(eligible,key=lambda index:(Decimal(matrix[index+1][1]),index));indices=ordered[:s['expected']];self.assertEqual(hashlib.sha256(json.dumps(indices,ensure_ascii=False,separators=(',',':')).encode()).hexdigest(),s['retained_indices_sha256'])
            target=list(csv.reader((ROOT/s['input']).open(encoding='utf8',newline='')));self.assertEqual(target[0],matrix[0]);self.assertEqual(target[1:],[matrix[index+1] for index in indices]);self.assertEqual(Counter(r[2] for r in target[1:]),Counter(s['composition']));self.assertNotIn('imagenet',Counter(r[2] for r in target[1:]));provenance=load(DATA/f'{key}.provenance.json');self.assertEqual(provenance['retained_zero_based_indices'],indices);self.assertEqual([x['row'] for x in provenance['filtered']],filtered)
            for r in target[1:]:
                for typ in ('aws','dgx-ext','rtx'):self.assertIn(r[2],APPLICATIONS[typ])
            reports.append(dict(instance=key,status='PASS',count=len(indices),first_time=target[1][1],input_sha256=sha(ROOT/s['input']),source_sha256=s['source_sha256'],index_sha256=s['retained_indices_sha256']))
        dump(OUT/'independent_input_validation.json',reports)
    def test_02_frozen_old_files_environment_and_topology(self):
        protected={}
        for p,oid in load(RUN/'base_git_blobs.json')['objects'].items():
            b=(ROOT/p).read_bytes();self.assertEqual(hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest(),oid,p);protected[p]=hashlib.sha256(b).hexdigest()
        self.assertEqual(sha(ROOT/RESPONSE),'23fa463408b32d2697b84d2ea8a562e547222832b9d38a9117a79cfcdfde07b3');nodes=ns();self.assertEqual(len(nodes),6);self.assertEqual(sum(n.gpus for n in nodes),40);self.assertTrue(all(n.cpu/n.gpus==3 and n.ram/n.gpus==62.5 for n in nodes));self.assertEqual({k:os.environ.get(k) for k in NUMERIC},NUMERIC);dump(RUN/'protected_base_sha256.json',protected)
        import platform,scipy,cvxpy
        from scipy.optimize._highs import _highs_wrapper
        self.assertEqual((platform.python_version(),np.__version__,scipy.__version__,cvxpy.__version__),('3.10.10','1.26.4','1.13.1','1.6.5'))
        dump(RUN/'environment.json',dict(python=platform.python_version(),versions=dict(numpy=np.__version__,scipy=scipy.__version__,cvxpy=cvxpy.__version__),numeric_environment=NUMERIC,solver='CVXPY SCIPY/HiGHS time_limit10 mip_rel_gap1e-4 threads1',highs_wrapper_sha256=sha(_highs_wrapper.__file__),dependency_lock_sha256=sha(ROOT/'requirements_v2.lock.txt'),base_commit=BASE))
    def test_03_real_smart_same_state_reference_AUX_and_once(self):
        rows=input_rows(ROOT/'data/pressure_r4/saturn7_dense05.csv')[:2];nodes=ns();initial=real_jobs(rows);apps={j.name:j.app_name for j in initial};costs=application_costs(initial);now=max(j.submission_time for j in initial)+60;results=[]
        for method in ('SIA-SMART-P','SIA-SMART-AUX'):
            random.seed(0);np.random.seed(0);jobs=copy.deepcopy(initial);stage=SmartGpuStage(nodes,60,True);r=V2Responses(ROOT/RESPONSE)
            target='capra.runtime_copack_eval_r9.commit_v2' if method=='SIA-SMART-P' else 'capra.runtime_direct_eval_r6.commit_v2'
            with mock.patch(target,wraps=commit_v2) as c:a,rec=decide(stage,jobs,now,{}, {},{},apps,nodes,r,costs,set(),method)
            self.assertEqual(c.call_count,1);self.assertEqual(rec['actual_stage_choose_calls'],1);self.assertEqual(rec['gpu_stage']['placement_engine'],'sia_smart_adapted_v1');results.append((a,rec,jobs,stage))
        left,right=results;self.assertEqual(semantic(left[1]['gpu_stage']),semantic(right[1]['gpu_stage']));self.assertEqual(left[1]['lock_repaired_gpu_plan'],right[1]['lock_repaired_gpu_plan']);self.assertEqual(left[1]['plan'],right[1]['selection']['f_reference']['output_plan']);self.assertTrue(all(a.node==right[1]['selection']['f_reference']['output_plan'][k]['node'] for k,a in right[0].items()))
        # Real recovering state, no Job.step or extra closed-loop experiment.
        recovering=left[2];cur=left[0]
        for j in recovering:
            if j.name in cur:j.rescale_time=15.
        locked_results=[]
        for method in ('SIA-SMART-P','SIA-SMART-AUX'):
            jobs=copy.deepcopy(recovering);stage=copy.deepcopy(left[3]);a,rec=decide(stage,jobs,now+60,cur,cur,{k:15. for k in cur},apps,nodes,V2Responses(ROOT/RESPONSE),costs,set(cur),method);self.assertEqual(a,cur);self.assertTrue(all(x['delay']==15. and x['new_cost']==0 for k,x in rec['commit_predictions'].items() if k in cur));locked_results.append(rec)
        self.assertEqual(semantic(locked_results[0]['gpu_stage']),semantic(locked_results[1]['gpu_stage']));dump(OUT/'same_state_smart_aux.json',dict(status='PASS',new=[x[1] for x in results],locked=locked_results))
    def test_04_proportional_forbids_optimizer_AUX_forbids_replacement(self):
        nodes=ns();nid='dgx-ext:1';response=V2Responses(ROOT/RESPONSE);w={'c':JobGpuPlan('c','dgx-ext',1,nid,1,0)};a=Allocation(nid,'dgx-ext',1,6.,62.5,response.rho('cifar10',1,6.,62.5));apps={'c':'cifar10'};cost={'cifar10':{'dgx-ext':50.}};stage=lambda:SimpleNamespace(choose=mock.Mock(return_value=(w,dict(original_sia_plan=serialized(w),placement_engine='sia_smart_adapted_v1'))))
        with mock.patch('capra.ram_slack.RepairAllocator.solve',side_effect=AssertionError('SMART_P_OPTIMIZER')),mock.patch('capra.node_allocator.NodeAllocator.solve',side_effect=AssertionError('SMART_P_SOLVE')),mock.patch('capra.placement.Placement.retained',side_effect=AssertionError('SMART_P_K')),mock.patch('capra.placement.Placement.reordered',side_effect=AssertionError('SMART_P_R')):
            out,r=decide(stage(),[fake_job('running')],0.,{'c':a},{},{},apps,nodes,response,cost,{'c'},'SIA-SMART-P');self.assertEqual(out['c'].cpu,3.);self.assertEqual(out['c'].ram,62.5);self.assertEqual(r['selection']['selected'],'P')
        with mock.patch('capra.placement_direct_r5.DirectPlacement.construct_d',side_effect=AssertionError('AUX_D')),mock.patch('capra.placement.Placement.retained',side_effect=AssertionError('AUX_K')),mock.patch('capra.placement.Placement.reordered',side_effect=AssertionError('AUX_R')):
            out,r=decide(stage(),[fake_job('running')],0.,{'c':a},{},{},apps,nodes,V2Responses(ROOT/RESPONSE),cost,{'c'},'SIA-SMART-AUX');self.assertEqual(r['selection']['candidate_labels'],['F']);self.assertEqual(out['c'].node,r['selection']['f_reference']['output_plan']['c']['node']);self.assertEqual(r['commit_predictions']['c']['new_cost'],0.)
        j=fake_job('running');new=replace(a,node='dgx-ext:0');events,use,pred=commit_v2([j],{'c':replace(w['c'],node=new.node)},{'c':new},nodes,{'c':a},{},0.,{},apps,cost,{'c'});self.assertEqual(pred['c']['kind'],'migration');self.assertEqual(pred['c']['new_cost'],50.);self.assertEqual(j.rescale_time,50.)
    def test_05_copack_is_original_runtime(self):
        from capra.runtime_copack_r8 import decide as inherited
        nodes=ns();nid='dgx-ext:1';w={'c':JobGpuPlan('c','dgx-ext',1,nid,1,0)};r=V2Responses(ROOT/RESPONSE);a=Allocation(nid,'dgx-ext',1,3.,62.5,r.rho('cifar10',1,3.,62.5));stage=SimpleNamespace(choose=mock.Mock(return_value=(w,dict(original_sia_plan=serialized(w)))))
        with mock.patch('capra.runtime_copack_eval_r9.original_copack',wraps=inherited) as call,mock.patch('capra.runtime_copack_r8.commit_v2',wraps=commit_v2) as c:out,rec=decide(stage,[fake_job('running')],0.,{'c':a},{},{},{'c':'cifar10'},nodes,r,{'cifar10':{'dgx-ext':50.}},{'c'},'CAPRA-CoPack')
        self.assertEqual(call.call_count,1);self.assertEqual(stage.choose.call_count,1);self.assertEqual(c.call_count,1);self.assertEqual(rec['gpu_stage']['placement_engine'],'sia_fast_original')
    def test_06_dynamic_N_complete_partial_and_audit_fail_metrics(self):
        for n in (75,78,80):
            rows=[dict(job=f'opaque{i}',arrival=.25,completion=100.75,waiting=10.,training=70.,recovery=20.5) for i in range(n)];out=metrics(rows,n,'ALL_COMPLETE');self.assertEqual(out['completed_count'],n);self.assertEqual(out['censored_count'],0)
            for key in ('mean_jct','median_jct','p95_jct','p99_jct','makespan'):self.assertEqual(out[key],100.5)
            bad=metrics(rows,n,'ALL_COMPLETE',False);self.assertIsNone(bad['mean_jct']);rows[-1]['completion']=None;partial=metrics(rows,n,'CELL_TIMEOUT');self.assertEqual(partial['censored_count'],1);self.assertTrue(all(partial[k] is None for k in ('mean_jct','median_jct','p95_jct','p99_jct','makespan','total_waiting','total_training','total_recovery')))
        dump(OUT/'dynamic_N_metrics.json',dict(status='PASS',N=[75,78,80],complete_and_partial_and_audit_fail=True,no_closed_loop_runs=True))
    def test_07_new_reader_one_old_completed_log_regression(self):
        d=ROOT/'runs/copack_r8/CAPRA_V2_COPACK_R8/saturn7_dense05_original/CAPRA-CoPack/attempt01';s,j,n,ch=audit_records(d);old=load(d/'summary.json');self.assertEqual(s['completed_count'],80)
        for key in ('mean_jct','median_jct','p95_jct','p99_jct','makespan','total_waiting','total_training','total_recovery'):self.assertAlmostEqual(s[key],old[key],places=7)
        dump(OUT/'one_old_log_reader_regression.json',dict(status='PASS',source=d.relative_to(ROOT).as_posix(),summary=s,checks=ch,no_scheduler_or_Job_step_calls=True))
