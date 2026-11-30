from .common import *
from .opportunity import measure
import copy,math,platform,argparse
from collections import Counter
import numpy as np,scipy,cvxpy
from capra.contracts import Node,serialized
from capra.response_v2 import V2Responses
from capra.upstream import APPLICATIONS,Job,import_audit
from capra.gpu_stage import GpuStage
from capra.gpu_stage_r3 import SmartGpuStage
from capra.runner_direct_r5 import live_snapshot
def validate_inputs():
    info=[]
    for scene,spec in SCENARIOS.items():
        cfg=load(ROOT/cluster(scene));base=load(ROOT/'configs/cluster.json');assert len(cfg)==6 and sum(n['gpus'] for n in cfg)==40
        for a,b in zip(cfg,base):assert all(a[k]==b[k] for k in ('id','gpu_type','gpus')) and a['cpu']==a['gpus']*spec['CPU_per_GPU'] and a['ram']==a['gpus']*spec['RAM_per_GPU']
        for seed in spec['seeds']:
            rs=read_csv(ROOT/workload(scene,seed));assert len(rs)==len({q['name'] for q in rs})==80;assert Counter(q['application'] for q in rs)==Counter({spec['sensitive']:spec['sensitive_count'],'bert':80-spec['sensitive_count']})
            for q in rs:assert int(q['num_replicas'])==2 and int(q['batch_size'])==BATCH[q['application']]
            times=sorted({int(q['time']) for q in rs});assert times==([i*2400 for i in range(20)] if scene=='E6' else [i*600 for i in range(8)])
            for t in times:
                batch=[q for q in rs if int(q['time'])==t];size=4 if scene=='E6' else 24 if t==0 else 8;count=size//4 if spec['sensitive_count']==20 else size//2;assert len(batch)==size and Counter(q['application'] for q in batch)==Counter({spec['sensitive']:count,'bert':size-count})
            info.append(dict(scenario=scene,seed=seed,path=workload(scene,seed),sha256=sha(ROOT/workload(scene,seed)),composition=dict(Counter(q['application'] for q in rs)),cluster_sha256=sha(ROOT/cluster(scene))))
    assert workload('E5',0)==workload('E1',0)
    one={q['name']:q for q in read_csv(ROOT/workload('E1',0))};six={q['name']:q for q in read_csv(ROOT/workload('E6',0))};assert set(one)==set(six)
    for k in one:assert all(one[k][f]==six[k][f] for f in ('name','application','num_replicas','batch_size'))
    return info
def main():
    parser=argparse.ArgumentParser();parser.add_argument('--attempt',type=int,default=1);args=parser.parse_args();began=time.monotonic();out=RUN/'preflight'/f'attempt{args.attempt:02d}';assert not out.exists();out.mkdir(parents=True);assert {k:os.environ.get(k) for k in NUMERIC}==NUMERIC;imports=import_audit();response=V2Responses(ROOT/RESPONSE,neutral=False);d=response.data
    assert d['cpu_axis']==[1,2,3,4,5,6,9,12,24] and d['ram_axis']==[20.83,62.5,125,187.5,250]
    matrix={a:[dict(cpu=c,ram=m,rho=response.rho(a,1,c,m)) for c in d['cpu_axis'] for m in d['ram_axis']] for a in BATCH}
    assert abs(response.rho('cifar10',1,3,62.5)-1)<1e-9 and response.rho('cifar10',1,9,62.5)>1 and abs(response.rho('cifar10',1,9,62.5)-response.rho('cifar10',1,24,62.5))<1e-9
    assert all(abs(q['rho']-1)<1e-9 for q in matrix['bert']);assert response.rho('deepspeech2',1,3,20.83)<response.rho('deepspeech2',1,3,62.5) and abs(response.rho('deepspeech2',1,3,62.5)-response.rho('deepspeech2',1,24,62.5))<1e-9
    nodes=[Node(**n) for n in load(ROOT/'configs/cluster.json')];contracts=[];errors=[]
    # Actual application/Job batch path. No Job.step, commit or profile training.
    for typ in dict.fromkeys(n.gpu_type for n in nodes):
        for app,bs in BATCH.items():
            for g in (2,4):
                try:
                    a=APPLICATIONS[typ][app];assert a.min_local_bsz>0 and bs<=a.max_batch_size;job=Job(f'preflight-{typ}-{app}-{g}',{t:APPLICATIONS[t][app] for t in dict.fromkeys(n.gpu_type for n in nodes)},0,target_num_replicas=2,target_batch_size=bs);job.current_cluster=typ;job.placement=(g,);job.update_local_bsz((g,));step,sync=a.get_throughput((g,),job.atomic_bsz);assert np.isfinite(step).all() and float(np.asarray(step).reshape(-1)[0])>0;actual=g*int(job.atomic_bsz)*(int(job.accum_steps)+1);assert 0<actual<=a.max_batch_size;contracts.append(dict(gpu_type=typ,application=app,gpus=g,request_batch=bs,max_batch=a.max_batch_size,atomic_bsz=int(job.atomic_bsz),accum_steps=int(job.accum_steps),effective_batch=actual,step_time=float(np.asarray(step).reshape(-1)[0]),legal=True))
                except Exception as e:errors.append(dict(gpu_type=typ,application=app,gpus=g,requested_batch=bs,error=repr(e)))
    inputs=validate_inputs();manual=[]
    for name,cpu,ram,es,em in [('M2-A',24,500,4.,5.06),('M2-B',24,375,3.325,5.06),('M2-C',72,375,5.075,6.8),('M2-D',72,500,6.8,6.8)]:
        sep=[dict(application='cifar10',gpus=4,cpu=cpu/2,ram=ram/2)]*2+[dict(application='bert',gpus=4,cpu=4.,ram=83.32)]*2;mix=[dict(application='cifar10',gpus=4,cpu=min(36.,cpu-4.),ram=250.)]*2+[dict(application='bert',gpus=4,cpu=4.,ram=83.32)]*2
        for label,alloc,expected in [('separated',sep,es),('mixed',mix,em)]:
            for q in alloc:q['rho']=response.rho(q['application'],q['gpus'],q['cpu'],q['ram'])
            value=sum(q['rho'] for q in alloc);assert round(value,3)==expected,(name,label,value,expected);manual.append(dict(condition=name,node_cpu=cpu,node_ram=ram,layout=label,actual_response_sumrho=value,prompt_three_decimal_check=expected,difference_from_rounded_prompt=value-expected,note='Original lower RAM axis is20.83, not exact20.833333; compare prompt witness at its stated three-decimal precision, retain full interpolation value.',allocations=alloc,meaning='Feasible manual witness; not RepairAllocator result or JCT'))
    dry=[]
    if not errors:
        for scene in ('E1','E2','E3','E4'):
            nd=[Node(**n) for n in load(ROOT/cluster(scene))];rs=read_csv(ROOT/workload(scene,0))
            for engine,cls in [('smart',SmartGpuStage),('copack_fast',GpuStage)]:
                jobs=make_jobs(rs,nd);apps={j.name:j.app_name for j in jobs};stage=cls(nd,60,uniform_costs=True);valid={v[2] for v in stage.policy.idx_to_config_map.values() if v[1]==1};assert {2,4}<=valid
                before=live_snapshot(jobs);t=time.monotonic();plan,record=stage.choose(jobs,0.,{},{},response);assert live_snapshot(jobs)==before;op=measure(plan,nd,apps,response,{},{});entry=dict(scenario=scene,engine=engine,choose_calls=1,commit_calls=0,Job_step_calls=0,selected_count=len(plan),plan=serialized(plan),gpu_stage=record,opportunity=op,wall_seconds=time.monotonic()-t);dump(out/f'{scene}_{engine}_dryrun.json',entry);dry.append(dict(scenario=scene,engine=engine,selected=len(plan),selected_apps={q['gpu_type']:q['applications'] for q in op},complementary_pair_count=sum(len(q['profile_complementary_free_pairs']) for q in op),complete_group_opportunity_count=sum(q['complete_groups_with_resource_complementarity'] for q in op)));print(json.dumps(dict(event='R10_DRYRUN',**dry[-1])),flush=True)
    gate={scene:any(q['complementary_pair_count']>0 and q['complete_group_opportunity_count']>0 for q in dry if q['scenario']==scene) for scene in ('E1','E2','E3','E4')};passed=not errors and all(gate.values());protected=load(RUN/'protected_baseline_sha256.json')
    for p,h in protected.items():assert sha(ROOT/p)==h,('BASELINE_CHANGED',p)
    inspect=['configs/cluster.json',RESPONSE,'src/capra/response_v2.py','src/capra/node_allocator.py','src/capra/ram_slack.py','src/capra/costs.py','src/capra/pool_copack_r8.py','src/capra/proxy_copack_r8.py','src/capra/placement_copack_r8.py','src/capra/runtime_copack_r8.py','src/capra/runtime_copack_eval_r9.py','src/capra/runner_copack_eval_r9.py','src/capra/audit_copack_eval_r9.py','configs/experiment_manifest_copack_eval_r9_phase1.json','docs/CAPRA_COPACK_EVAL_R9_PHASE1_INTERPRETATION.md'];result=dict(version=VERSION,status='PASS' if passed else 'PREFLIGHT_BLOCKED',contracts_pass=not errors,contract_errors=errors,contracts=contracts,main_scene_opportunity_gate=gate,formal_gate=passed,dryruns=dry,manual_M2_response_witnesses=manual,actual_response_grid=matrix,input_validation=inputs,baseline_files_unchanged=len(protected),inspected_source_sha256={p:sha(ROOT/p) for p in inspect},imports=imports,environment=dict(python=platform.python_version(),numpy=np.__version__,scipy=scipy.__version__,cvxpy=cvxpy.__version__,numeric=NUMERIC,solver='CVXPY SCIPY/HiGHS; inherited10s mip_rel_gap1e-4 threads1'),wall_seconds=time.monotonic()-began,claim='Controlled synthetic mechanism evaluation under frozen Original template mapping; no new hardware measurements, no strict holdout, CPU/RAM quota not hardware utilization')
    result['attempt_output']=out.relative_to(ROOT).as_posix();dump(out/'preflight.json',result);dump(RUN/'preflight/preflight.json',result)
    text='# CAPRA-CoPack R10 预检\n\n'+f'状态：{result["status"]}。固定R9起点{BASE}；R8算法{ALGORITHM}。历史文件{len(protected)}个逐字节保持。\n\n'+f'合约/请求batch检查：{len(contracts)}通过，错误={errors}。2 GPU仅请求字段，实际闭环由Sia选择；固定合约机制使用真实合法2/4 GPU batch路径。\n\n'+f'首批机会门槛：{gate}。GPU dry-run每个场景每种引擎只choose一次，无commit/Job.step：\n\n'+json.dumps(dry,ensure_ascii=False,indent=2)+'\n\n实际response插值核对的M2可行手算见证（非allocator输出、非JCT）：\n\n'+json.dumps(manual,ensure_ascii=False,indent=2)+'\n\nOriginal公开模板/映射为模型假设；归一化锚点始终3 CPU/GPU、62.5 GB主机RAM/GPU。低RAM容量46.875不重新归一化。源SHA、全部插值值、应用合法配置、真实GPU合约和逐类型机会见机器可读preflight目录。输入独立核验覆盖所有13份CSV，E5复用E1 seed0，E6保留同一作业集合只改arrival。若formal_gate失败，不得为了胜出改GPU请求、MIP、画像或数据。\n'
    (ROOT/'docs/CAPRA_COPACK_R10_PREFLIGHT.md').write_text(text,encoding='utf8');print(json.dumps(dict(event='R10_PREFLIGHT_END',status=result['status'],contracts=len(contracts),contract_errors=len(errors),opportunity_gate=gate,formal_gate=passed,seconds=result['wall_seconds'])),flush=True)
if __name__=='__main__':main()
