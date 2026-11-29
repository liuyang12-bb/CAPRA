"""Complete R8 read-only analysis and local evidence seal inside the original window."""
from pathlib import Path
import sys,time,json,csv,gzip,shutil
from collections import Counter,defaultdict
R=Path('D:/科研启航/CAPRA-copack-r8');sys.path[:0]=[str(R/'src'),str(R/'scripts')]
from capra.protocol_copack_r8 import *
from capra.audit_direct_r5 import complete_better
from budget_copack_r8 import Budget,assert_window
def table(rows,fields):
    def fmt(v):return '—' if v is None else f'{v:.4f}' if isinstance(v,float) else str(v)
    return '| '+' | '.join(fields)+' |\n| '+' | '.join('---' for _ in fields)+' |\n'+''.join('| '+' | '.join(fmt(r.get(f)) for f in fields)+' |\n' for r in rows)
def supplement():
    m=load(R/'configs/experiment_manifest_copack_r8.json');art=R/m['validation_output']/'artifacts';enumrows=[];diagrows=[];fullcost=[]
    for name in ('A_fragmentation','B_multimember'):
        v=load(art/f'enumeration_{name}.json')
        for method,x in v['methods'].items():
            s=x['selection'];enumrows.append(dict(fixture=name,method=method,layouts=v['pool_count'],node_requests=v['exact_node_requests'],oracle_best=v['best_score']['phi'],G_phi=s['G_score']['phi'],P_phi=s['P'].get('score',{}).get('phi'),actual_phi=s['phi'],gap=x['oracle_phi_gap'],winner=s['selected']));fullcost.append(dict(fixture=name,method=method,G_main_requests=s['g_trace']['allocator']['ram_requests'],G_K_requests=s['g_trace']['k_trace']['allocator']['ram_requests'],P_requests=s['P']['allocator']['ram_requests']))
    for name in ('saturn7_dense05_cm_r83','saturn8_dense05_cm_r105','saturn8_dense05_cm_r108'):
        v=load(art/'diagnostics'/f'{name}.json')
        for method,x in v['methods'].items():
            s=x['selection'];p=s['P'];gr=sum(a['rho'] for a in s['G_allocations'].values());pr=sum(a['rho'] for a in p.get('allocations',{}).values());dp=p.get('score',{}).get('phi');diagrows.append(dict(state=name,method=method,G_archived_equal=x['archived_G_equal'],status=p['status'],winner=s['selected'],G_phi=s['G_score']['phi'],P_phi=dp,delta_phi=dp-s['G_score']['phi'] if dp is not None else None,delta_sumrho=pr-gr if dp is not None else None,requests=len(p['exact_requests'])))
    text='# CAPRA-CoPack R8：机制、验证与证据补充\n\n'
    text+='## 两个有限小枚举\n\n'+table(enumrows,['fixture','method','layouts','node_requests','oracle_best','G_phi','P_phi','actual_phi','gap','winner'])
    allrequests=40+sum(x['G_main_requests']+x['G_K_requests']+x['P_requests'] for x in fullcost);assert allrequests<=256;dump(RUN/'analysis/small_enumeration_full_cost.json',dict(status='PASS',oracle_requests=40,related_method_requests=fullcost,all_related_node_requests_including_hits=allrequests,cap=256,scope='Two fixture enumerations plus both complete G+P selectors on each fixture; explicit G includes main and K allocator',no_new_allocator_calls=True))
    text+=f'\nA枚举6个完整有序可启动布局，B枚举14个；布局枚举本身40个节点请求，加上两fixture中CoPack/Shape的完整G（含K）与P执行，全部相关请求（含命中）共{allrequests}次，低于256上限。原tests_receipt中的40专指枚举计数，完整调用账见analysis/small_enumeration_full_cost.json。两个诊断都把实际G配额加入已知候选，原分配器穷举布局的最好Phi未超过G；CoPack/Shape也都达到该已见最好值。这验证覆盖与流程，不证明所有状态没有机会，也不是全局CPU/RAM最优性或完整JCT实验。具体多成员与碎片布局保留每一项原始分配。\n\n'
    text+='## 三个固定历史状态\n\n'+table(diagrows,['state','method','G_archived_equal','status','winner','G_phi','P_phi','delta_phi','delta_sumrho','requests'])
    text+='\n这里只重建纯放置输入，未恢复完整Job或计算这些状态的整体JCT。若两种方法得到相同候选，不能把该状态的收益归因于画像预筛；S8 CM105说明完整分组确有实际净评分机会，同时需要正式闭环来判断收益能否兑现。其余状态以及小枚举没有额外收益也照常保留。\n\n'
    matrix=load(RUN/'matrix_ledger.json')['cells'];rankrows=[];residualrows=[];phase_rows=[]
    for c in matrix:
        if not c.get('output') or c['audit_status']!='PASS':continue
        counts=Counter();residual=[];phases=defaultdict(list)
        with gzip.open(R/c['output']/'events.jsonl.gz','rt',encoding='utf8') as f:
            for line in f:
                r=json.loads(line);s=r['selection'];p=s['P'];rest=r['decision_seconds']-r['gpu_stage_seconds']-s['timing']['G']-s['timing']['P']-r['commit_seconds']-r['pre_snapshot_seconds'];assert rest>=-1e-6;residual.append(max(0.,rest))
                for name,seconds in p['phase_times'].items():phases[name].append(seconds)
                if p['status']!='P_COMPLETE':continue
                counts['P_complete']+=1
                gr=sum(a['rho'] for a in s['G_allocations'].values());pr=sum(a['rho'] for a in p['allocations'].values());dp=p['score']['phi']-s['G_score']['phi'];dr=pr-gr;dl=dr-dp;assert abs(dp-(dr-dl))<1e-7
                counts['positive_deltaPhi']+=dp>EPS;counts['raw_gain_not_net_gain']+=dr>EPS and dp<=EPS;counts['P_selected']+=s['selected']=='P'
                for t in p['types']:
                    xs=t['exact'];best=xs[0]
                    for x in xs[1:]:
                        if complete_better(x['score'],best['score']):best=x
                    counts['type_top4_states']+=1;counts['proxy_first_not_exact_best']+=best['index']!=0
        rankrows.append(dict(scenario=c['scenario'],method=c['method'],**counts))
        import numpy as np
        residualrows.append(dict(scenario=c['scenario'],method=c['method'],rounds=len(residual),other_checks_and_packaging_median=float(np.quantile(residual,.5)),other_checks_and_packaging_P95=float(np.quantile(residual,.95)),other_checks_and_packaging_max=max(residual)))
        for name,seconds in phases.items():phase_rows.append(dict(scenario=c['scenario'],method=c['method'],phase=name,rounds=len(seconds),median=float(np.quantile(seconds,.5)),P95=float(np.quantile(seconds,.95)),P99=float(np.quantile(seconds,.99)),max=max(seconds)))
    dump(RUN/'analysis/proxy_exact_and_loss_diagnostics.json',rankrows);text+='## 代理与精评以及恢复成本\n\n'+table(rankrows,['scenario','method','P_complete','positive_deltaPhi','P_selected','type_top4_states','proxy_first_not_exact_best','raw_gain_not_net_gain'])
    text+='\n“proxy_first_not_exact_best”是在已精评top4内按原完整比较规则折叠所得最好者与代理首位不同的次数，不能解释为池内其余候选的精评排名。代理不是精评下界。raw_gain_not_net_gain表示原始sumrho增加但净Phi没有增加的状态；该状态提示恢复费用可能抵消当前收益，不等于已证明长期JCT原因。完整三层损失和实际新增恢复费用差见逐轮CSV，实际经过恢复秒数见完整训练账本。\n\n'
    dump(RUN/'analysis/component_accounting_residuals.json',residualrows);text+='## 完整决策墙钟的剩余开销\n\n'+table(residualrows,['scenario','method','rounds','other_checks_and_packaging_median','other_checks_and_packaging_P95','other_checks_and_packaging_max'])+'\n剩余开销=完整decision−GPU−G−P−commit−初始必要快照，包含其余状态指纹、资格校验和封装等，逐轮核对非负。完整墙钟没有因为分项计时遗漏而删去这些成本。proxy/exact/扫描/合并均在P内嵌，不能再与P叠加。初始快照分项不冒称包含全部后续指纹操作。\n\n'
    dump(RUN/'analysis/P_phase_times.json',phase_rows);text+='## P内部阶段耗时（秒）\n\n'+table(phase_rows,['scenario','method','phase','rounds','median','P95','P99','max'])+'\n该表为实际每轮P内嵌阶段值，含空计划的零值；P实例和校验等剩余少量成本仍包含于P总计时。它们不与P重复计费。\n\n'
    poolpairs=[]
    for scenario in dict.fromkeys(s for s,_ in ORDER):
        cells=[next(c for c in matrix if (c['scenario'],c['method'])==(scenario,method)) for method in METHODS]
        if not all(c['audit_status']=='PASS' and c['execution_status']=='COMPLETE' for c in cells):continue
        counts=Counter()
        with gzip.open(R/cells[0]['output']/'events.jsonl.gz','rt',encoding='utf8') as f,gzip.open(R/cells[1]['output']/'events.jsonl.gz','rt',encoding='utf8') as g:
            for left,right in zip(f,g):
                a=json.loads(left);z=json.loads(right);assert a['round']==z['round'];sa=a['selection'];sz=z['selection']
                if sa['contract_checks'][0]['state']!=sz['contract_checks'][0]['state']:counts['divergent_input_rounds']+=1;continue
                counts['same_input_rounds']+=1;counts['different_actual_given_same_input']+=a['allocations']!=z['allocations']
                ta={t['gpu_type']:t for t in sa['P']['types'] if t['enumeration_complete']};tz={t['gpu_type']:t for t in sz['P']['types'] if t['enumeration_complete']}
                for typ in ta.keys()&tz.keys():
                    counts['comparable_complete_type_pools']+=1;assert ta[typ]['pool_hash']==tz[typ]['pool_hash'];counts['equal_pool_hashes']+=1
                    if 'top_masks' in ta[typ] and 'top_masks' in tz[typ]:counts['different_top4_order']+=ta[typ]['top_masks']!=tz[typ]['top_masks']
        poolpairs.append(dict(scenario=scenario,**counts))
    dump(RUN/'analysis/same_input_pool_pairs.json',poolpairs);text+='## 正式日志中相同输入的候选池核对\n\n'+table(poolpairs,['scenario','same_input_rounds','divergent_input_rounds','comparable_complete_type_pools','equal_pool_hashes','different_top4_order','different_actual_given_same_input'])+'\n只对真实输入状态指纹相同、双方扫描均完成的类型核对pool hash。状态分叉后不强求同轮同池；此表只是原始日志比较，不新增调度、画像查询或布局优化。\n\n'
    rows=list(csv.DictReader((RUN/'analysis/main_results.csv').open(encoding='utf8',newline='')));pairs=load(RUN/'analysis/mechanisms.json');tail=[]
    for c in matrix:
        row=next(r for r in rows if (r['scenario'],r['method'])==(c['scenario'],c['method']));tail.append(dict(scenario=c['scenario'],method=c['method'],completed=c.get('completed_count',0),audit=c['audit_status'],mean=row['mean_jct'] or None,P95=row['p95_jct'] or None,P99=row['p99_jct'] or None,waiting=row['total_waiting'] or None,training=row['total_training'] or None,recovery=row['total_recovery'] or None))
    text+='## 总量和尾部，不只看平均\n\n'+table(tail,['scenario','method','completed','audit','mean','P95','P99','waiting','training','recovery'])
    text+='\n各场景CoPack/Shape最有利与最不利作业采用固定JCT差规则选择，轨迹见analysis/job_trajectories_*.csv，不能只选成功作业。G/FK/FKR/Smart对照、正负改善完整列于主报告。单轮Phi保护并不保护未来GPU决策、等待或JCT。CPU/RAM条件敏感性可能交互，不能把各条件增益无条件相加。\n\n'
    cases=load(RUN/'analysis/resource_cases_index.json');chosen=next((x for x in cases if x.get('P_candidate_is_actual') and (x.get('has_CPU_below_and_above') or x.get('has_RAM_below_and_above'))),None)
    if chosen:
        resource=list(csv.DictReader((R/chosen['resources']).open(encoding='utf8',newline='')));cap=list(csv.DictReader((R/chosen['capacity']).open(encoding='utf8',newline='')));evidence_nodes=[n['node'] for n in cap if n['below_and_above_cpu']=='True' or n['below_and_above_ram']=='True'];sample=[x for x in resource if x['node'] in evidence_nodes];text+='## 固定案例中的实际互补节点\n\n'
        text+=f'来源：{chosen["record"]}，round={chosen["round"]}，实际winner=P。该表是既定最大deltaPhi案例里的节点，不另搜索布局。\n\n'+table(sample,['job','node','gpu','reference_cpu','reference_ram','q0_cpu','q0_ram','actual_P_cpu','actual_P_ram','rho','delay'])+'\n'+table([x for x in cap if x['node'] in evidence_nodes],['node','gpu','gpu_capacity','cpu','cpu_capacity','ram','ram_capacity'])+'\n'
    else:text+='\n没有在固定案例中找到“P实际胜出且同节点存在参考以下及以上用量”的证据；不能用混放数量冒充互补收益。\n'
    rev=RUN/'tooling_revisions/history_root_adapter_r2/qualification_revision_receipt.json'
    text+='\n## 历史资格适配修订\n\n初次R8资格脚本对R4日志要求了后续版本才有的import_audit.ROOT，导致12行被标缺证据。R1从原始prefix/executable推导并验证同驱动模块归属，继续核验时发现旧摘要用p50_jct和mean_waiting/training/recovery，而新接口使用median_jct和total字段。R2逐项比较等价旧字段，并与R7完整原始重算指标核对。中途一次包装器重复使用控制目录被保护性拒绝，未启动子进程，退出墙钟同样记入资格预算。全部失败凭证、源修订和初始资格表保留，未伪造缺失字段或改写原始日志。所有固定源码与八格正式执行不变，未重跑任何历史性能实验。修订范围、源码和累计<=120秒凭证见runs/copack_r8/tooling_revisions/history_root_adapter_r1/及history_root_adapter_r2/。\n'
    if rev.exists():text+=f'\n修订核验合格 {load(rev)["eligible"]}/16 行。\n'
    text+='\n当前证据只支持本轮双节点/类型、80作业、单种子和既有构造画像的回归结论。算法正确、有限候选覆盖、画像排序贡献、恢复成本与闭环JCT必须分别判断；不承诺显著性、真实机器性能或投稿结论。本轮未改变协议/画像/费用/负载/排序常量，也没有为结果重新运行。\n'
    (R/'docs/CAPRA_COPACK_R8_MECHANISM_EVIDENCE.md').write_bytes(text.encode('utf8'))
    entry=R/'CAPRA_COPACK_R8_START_HERE.md';body=entry.read_text('utf8');body+='\n- [机制与验证证据补充](docs/CAPRA_COPACK_R8_MECHANISM_EVIDENCE.md)\n- [两个小枚举与固定三状态]('+m['validation_output']+'/artifacts/)\n- [历史资格元数据与旧摘要字段修订](runs/copack_r8/tooling_revisions/history_root_adapter_r2/)\n';entry.write_bytes(body.encode('utf8'))
def report():
    b=Budget(resume=True);b.start();assert_window();assert not any(a['state']=='RUNNING' for a in b.data['attempts']);archive=RUN/'tooling_revisions/derived_report_revision0.zip';assert not archive.exists()
    receipt=RUN/'historical_reuse/receipt.json';prior=load(receipt);dump(RUN/'tooling_revisions/history_root_adapter_r2/promotion_receipt_before_accounting.json',prior);attempts=[dict(kind=a['kind'],state=a['state'],seconds=a['charged_seconds'],output=a['output']) for a in b.data['attempts'] if a['kind'].startswith('history_qualification')];total=sum(a['seconds'] for a in attempts);assert total<=120;prior.update(cumulative_controlled_command_seconds=total,cumulative_command_timing='All budget ledger attempts whose kind starts history_qualification, including wrapper failure and R2',qualification_attempts=attempts);dump(receipt,prior)
    import zipfile
    files=[p for p in (RUN/'analysis').rglob('*') if p.is_file()]+[p for p in (RUN/'figures').rglob('*') if p.is_file()]+[R/'docs/CAPRA_COPACK_R8_RESULTS.md',R/'CAPRA_COPACK_R8_START_HERE.md']
    with zipfile.ZipFile(archive,'w',zipfile.ZIP_DEFLATED) as z:
        for p in files:z.write(p,p.relative_to(R).as_posix())
    result=b.run('report_revision',[sys.executable,'-X','utf8','-B','scripts/report_copack_r8.py','--budgeted'],RUN/'development/report_revision/attempt01',75);assert result['state']=='PASS';supplement()
    result=b.run('final_verify_revision',[sys.executable,'-X','utf8','-B','scripts/verify_copack_r8.py','--budgeted'],RUN/'development/final_verify_revision/attempt01',75);assert result['state']=='PASS';b.save()
def seal():
    b=Budget(resume=True);b.start();assert_window();m=load(R/'configs/experiment_manifest_copack_r8.json');latest=load(RUN/'latest_verification_receipt.json');v=load(R/latest['output']/'verification.json');assert latest['status']==v['status']=='PASS' and sha(R/latest['output']/'verification.json')==latest['sha256'];assert not any(a['state']=='RUNNING' for a in b.data['attempts'])
    for p,h in m['source_files_sha256'].items():assert sha(R/p)==h
    for p,h in m['validation_artifacts_sha256'].items():assert sha(R/p)==h
    for p,h in load(RUN/'protected_base_sha256.json').items():assert sha(R/p)==h
    refs=load(RUN/'old_refs.json')
    for ref,oid in refs.items():assert git('rev-parse',ref).decode().strip()==oid
    from verify_direct_eval_r6 import recorded_imports_owned
    for c in load(RUN/'matrix_ledger.json')['cells']:
        assert sum(a['process']['charged_seconds'] for a in c['attempts'])<=600
        for p,h in c.get('sealed_files_sha256',{}).items():assert sha(R/c['output']/p)==h
        if c.get('output'):
            start=load(R/c['output']/'start.json');recorded_imports_owned(start);assert start['actual_execution_head']==m['actual_execution_head'];assert start['max_jobs'] is None and start['jobs_loaded_count']==80 and start['max_rounds']==6000
            for kind,key in (('workload','workload'),('cluster','cluster'),('responses','responses')):assert start['inputs'][kind]['sha256']==INPUTS[c[key]]
    assert sum(a['charged_seconds'] for a in b.data['attempts'] if a['kind'] in ('environment','tests'))<=300;assert sum(a['charged_seconds'] for a in b.data['attempts'] if a['kind'].startswith('history_qualification'))<=120;assert all(a.get('cleanup',{}).get('active_after_cleanup',0)==0 for a in b.data['attempts'])
    qa=load(RUN/'figure_review.json');assert qa['status']=='PASS'
    for p,h in qa['files_sha256'].items():assert sha(R/p)==h
    prep=load(RUN/'preparation_clock.json');dump(RUN/'preparation_time_accounting.json',dict(recorded_code_preparation_seconds=b.data['start_epoch']-prep['first_recorded_code_creation_epoch'],earlier_static_reading_fully_timed=False,first_validation_epoch=b.data['start_epoch'],first_recorded_code_creation_epoch=prep['first_recorded_code_creation_epoch'],preparation_is_separate=True))
    copy=RUN/'delivery_tools/finish_r8.py';copy.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(__file__,copy)
    b.save();final=dict(status='PASS',version=VERSION,source_execution_head=m['actual_execution_head'],algorithm_base_commit=BASE,valid_new_cells=v['valid_new_cells'],expected_new_cells=8,eligible_history=v['eligible_history'],old_files_unchanged=len(load(RUN/'protected_base_sha256.json')),old_refs_unchanged=refs,all_frozen_files_unchanged=True,actual_GPU_and_commit_once_independently_checked=True,all_owned_cleanup_zero=True,latest_verification=latest,figure_review=qa,elapsed_window_seconds=time.monotonic()-b.data['start_monotonic'],remaining_seconds=b.remaining(),validation_seconds=sum(a['charged_seconds'] for a in b.data['attempts'] if a['kind'] in ('environment','tests')),history_qualification_seconds=sum(a['charged_seconds'] for a in b.data['attempts'] if a['kind'].startswith('history_qualification')),no_remote_push=True)
    dump(RUN/'final_verification.json',final)
    files=[p for p in RUN.rglob('*') if p.is_file() and p.name!='final_artifact_manifest.json']+[R/'configs/experiment_manifest_copack_r8.json',R/'CAPRA_COPACK_R8_START_HERE.md']+list((R/'docs').glob('CAPRA_COPACK_R8*.md'))
    dump(RUN/'final_artifact_manifest.json',dict(files_sha256={p.relative_to(R).as_posix():sha(p) for p in sorted(set(files))},self_excluded=True,utc=utc()))
    git('add','--','src/capra/*r8.py','scripts/*r8.py','tests/*r8.py','configs/*copack_r8*.json','docs/CAPRA_COPACK_R8*.md','CAPRA_COPACK_R8_START_HERE.md','runs/copack_r8');assert all(x.startswith('A\t') for x in git('diff','--cached','--name-status',BASE).decode().splitlines());git('diff','--check',BASE,'--','src','scripts','tests');git('commit','-q','-m','CAPRA-CoPack R8: eight controlled cells, independent audits and qualified history');assert not git('status','--porcelain')
    for p,h in load(RUN/'final_artifact_manifest.json')['files_sha256'].items():assert sha(R/p)==h
    assert_window();receipt=dict(status='PASS',branch=git('branch','--show-current').decode().strip(),commit=git('rev-parse','HEAD').decode().strip(),source_execution_head=m['actual_execution_head'],valid_new_cells=v['valid_new_cells'],eligible_history=v['eligible_history'],worktree_clean=True,all_owned_cleanup_zero=True,no_remote_push=True,artifact_manifest_sha256=sha(RUN/'final_artifact_manifest.json'),preparation_seconds=b.data['start_epoch']-prep['first_recorded_code_creation_epoch'],execution_elapsed_seconds=time.monotonic()-b.data['start_monotonic'],remaining_seconds=b.remaining());dump(Path(__file__).with_name('r8_delivery_receipt.json'),receipt);print(json.dumps(receipt,ensure_ascii=False),flush=True)
if __name__=='__main__':report() if '--report' in sys.argv else seal()
