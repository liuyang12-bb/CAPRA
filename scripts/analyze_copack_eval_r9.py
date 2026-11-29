"""R9 descriptive paired analysis; reads actual logs, never runs an optimizer."""
from pathlib import Path
import sys,csv,json,gzip,time,math
from collections import Counter,defaultdict
import numpy as np
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
from capra.protocol_copack_eval_r9 import *
FIELDS=('mean_jct','median_jct','p95_jct','p99_jct','makespan','total_waiting','total_training','total_recovery')
def tab(p,rows,keys=None):
    p.parent.mkdir(parents=True,exist_ok=True);keys=keys or list(dict.fromkeys(k for r in rows for k in r))
    with p.open('w',encoding='utf8',newline='') as f:w=csv.DictWriter(f,keys);w.writeheader();w.writerows(rows)
def md(rows,fields):
    def f(x):return '—' if x is None else f'{x:.4f}' if isinstance(x,float) else str(x)
    return '| '+' | '.join(fields)+' |\n| '+' | '.join('---' for _ in fields)+' |\n'+''.join('| '+' | '.join(f(r.get(k)) for k in fields)+' |\n' for r in rows)
def stream(p):
    if not p.exists():return
    with gzip.open(p,'rt',encoding='utf8') as f:
        while True:
            try:line=f.readline()
            except (EOFError,gzip.BadGzipFile):return
            if not line or not line.endswith('\n'):return
            yield json.loads(line)
def dist(xs):return dict(n=len(xs),p50=float(np.quantile(xs,.5)),p95=float(np.quantile(xs,.95)),p99=float(np.quantile(xs,.99)),max=max(xs)) if xs else None
def extract(c):
    d=ROOT/c['output'];counts=Counter();selected=Counter();inner=Counter();timing=defaultdict(list);apps=defaultdict(Counter);pool=Counter();composition=[];node=[]
    for r in stream(d/'events.jsonl.gz'):
        s=r['selection'];counts['rounds']+=1;counts['nonempty_rounds']+=bool(r['plan']);selected[s['selected']]+=1
        for key in ('gpu_stage_seconds','reference_seconds','commit_seconds','decision_seconds'):
            if key in r:timing[key].append(r[key])
        timing['decision_fraction_of_60s'].append(r['decision_seconds']/60);timing['non_GPU_or_commit_including_snapshots'].append(r['decision_seconds']-r['gpu_stage_seconds']-r['commit_seconds'])
        if 'candidate_seconds' in s:timing['candidate_seconds'].append(s['candidate_seconds'])
        if c['method']=='CAPRA-CoPack':
            p=s['P'];counts[p['status']]+=1;counts['P_wins']+=s['selected']=='P';counts['G_wins']+=s['selected']=='G';inner[s['G_internal_winner']]+=1;counts['P_requests']+=len(p['exact_requests']);counts['P_combinations']+=len(p['combinations']);counts['P_max_requests']=max(counts['P_max_requests'],len(p['exact_requests']));counts['P_max_combinations']=max(counts['P_max_combinations'],len(p['combinations']))
            for t in p['types']:pool['scanned_masks']+=t['scanned'];pool['feasible_layouts']+=t['feasible_count'];pool['retained_layouts']+=t.get('pool_count',0);pool['truncated_type_rounds']+=bool(t['pool_limit_hit']);pool['top4_exact_layouts']+=len(t.get('exact',[]))
            for k,v in s['timing'].items():timing['CoPack_'+k].append(v)
        counts['full_decision_over_5s']+=r['decision_seconds']>5
        for typ,q in r.get('selected_by_gpu_type',{}).items():composition.append(dict(cell=c['index'],instance=c['instance'],method=c['method'],round=r['round'],time=r['time'],gpu_type=typ,eligible_active_count=r['eligible_active_count_by_gpu_type'][typ],selected_count=q['count'],selected_applications=json.dumps(q['applications'],sort_keys=True)))
        for nid,u in r['node_usage'].items():node.append(dict(cell=c['index'],instance=c['instance'],method=c['method'],round=r['round'],time=r['time'],node=nid,gpu_quota=u[0],cpu_quota=u[1],host_RAM_quota_GB=u[2]))
        for k,a in r['allocations'].items():
            app=next(x['application'] for x in input_rows_cache[c['instance']] if x['name']==k);refc=3*a['gpus'];refm=62.5*a['gpus'];apps[app]['allocation_samples']+=1;apps[app]['cpu_below_reference']+=a['cpu']<refc-EPS;apps[app]['cpu_above_reference']+=a['cpu']>refc+EPS;apps[app]['RAM_below_reference']+=a['ram']<refm-EPS;apps[app]['RAM_above_reference']+=a['ram']>refm+EPS
    tab(OUT/f'composition_{c["index"]:02d}.csv',composition,['cell','instance','method','round','time','gpu_type','eligible_active_count','selected_count','selected_applications']);tab(OUT/f'node_quotas_{c["index"]:02d}.csv',node,['cell','instance','method','round','time','node','gpu_quota','cpu_quota','host_RAM_quota_GB'])
    return dict(index=c['index'],instance=c['instance'],method=c['method'],qualification=c['status'],counts=dict(counts),selection=dict(selected),G_internal=dict(inner),pool=dict(pool),quota_relative_reference_by_application={a:dict(q) for a,q in apps.items()},timing={k:dist(v) for k,v in timing.items()},timing_nested_note='CoPack proxy/exact are inside P, P is inside complete decision; do not add nested values twice',quota_not_hardware_utilization=True)
OUT=RUN/'analysis';input_rows_cache={}
def main():
    began=time.monotonic();OUT.mkdir(parents=True,exist_ok=True);m=load(ROOT/'configs/experiment_manifest_copack_eval_r9_phase1.json');matrix=load(RUN/'matrix_ledger.json')['cells'];result=[];good={};mechs=[]
    for key,s in SOURCES.items():input_rows_cache[key]=input_rows(ROOT/s['input'],s['expected'])
    for c in matrix:
        s=load(ROOT/c['output']/'summary.json') if c.get('output') and (ROOT/c['output']/'summary.json').exists() else {};valid=c['status']=='COMPLETE_PASS';r=dict(index=c['index'],instance=c['instance'],family=SOURCES[c['instance']]['family'],method=c['method'],status=c['status'],reason=c.get('reason'),expected=c['expected_job_count'],jobs_loaded=s.get('jobs_loaded_count'),arrived=c.get('arrived_count',0),completed=c.get('completed_count',0),censored=c['expected_job_count']-c.get('completed_count',0),audit=s.get('audit_status'),source_directory=c.get('output'),result_origin='NEW_EXECUTION_R9' if c.get('attempts') else 'NOT_STARTED',input_sha256=sha(ROOT/c['workload']),frozen_code_head=m['actual_execution_head'],simulation_seconds=c.get('simulation_seconds'),audit_seconds=c.get('audit_seconds'))
        for k in FIELDS:r[k]=s.get(k) if valid else None
        if valid:
            good[c['instance'],c['method']]=(s,ROOT/c['output'],c);r['decision_P50']=s['decision_all_rounds']['median'];r['decision_P95']=s['decision_all_rounds']['p95'];r['decision_P99']=s['decision_all_rounds']['p99'];r['decision_max']=s['decision_all_rounds']['max'];r['pure_node_migrations']=s['counts'].get('pure_node_migrations',0);r['aux_updates']=s['transitions'].get('aux_update',0)
        result.append(r)
        if c.get('output') and (ROOT/c['output']/'events.jsonl.gz').exists():mechs.append(extract(c))
    tab(OUT/'main_results.csv',result);dump(OUT/'mechanisms.json',mechs);tab(OUT/'timing.csv',[dict(instance=q['instance'],method=q['method'],component=k,**v) for q in mechs for k,v in q['timing'].items() if v])
    compare=[];perjob=[];cases=[];groups=defaultdict(list)
    for key in IDS:
        a=good.get((key,'SIA-SMART-P'));b=good.get((key,'CAPRA-CoPack'));r=dict(instance=key,family=SOURCES[key]['family'],expected=SOURCES[key]['expected'],pair_status='COMPLETE_PASS' if a and b else 'INCOMPLETE_PAIR')
        for label,item in (('Sia',a),('CoPack',b)):
            for k in ('mean_jct','p95_jct','p99_jct'):r[label+'_'+k]=item[0][k] if item else None
        r.update(improvement_pct=100*(a[0]['mean_jct']-b[0]['mean_jct'])/a[0]['mean_jct'] if a and b else None,speedup=a[0]['mean_jct']/b[0]['mean_jct'] if a and b else None,delta_mean_seconds=b[0]['mean_jct']-a[0]['mean_jct'] if a and b else None)
        r['outcome']=('TIE' if abs(r['delta_mean_seconds'])<=1e-7 else 'WIN' if r['delta_mean_seconds']<0 else 'LOSS') if a and b else 'UNQUALIFIED';compare.append(r)
        if a and b:
            jj=[{q['job']:q for q in csv.DictReader((item[1]/'per_job.csv').open(encoding='utf8',newline=''))} for item in (a,b)];pairrows=[]
            for req in input_rows_cache[key]:
                k=req['name'];left,right=jj[0][k],jj[1][k];q=dict(instance=key,family=SOURCES[key]['family'],job=k,application=req['application'],requested_GPUs=req['num_replicas'],original_submission=req['time'],Sia_JCT=float(left['jct']),CoPack_JCT=float(right['jct']),CoPack_over_Sia=float(right['jct'])/float(left['jct']),delta_JCT=float(right['jct'])-float(left['jct']))
                for field in ('waiting','training','recovery'):q['delta_'+field]=float(right[field])-float(left[field])
                assert abs(q['delta_JCT']-sum(q['delta_'+f] for f in ('waiting','training','recovery')))<1e-7;perjob.append(q);pairrows.append(q);groups['application',req['application']].append(q);groups['requested_GPUs',req['num_replicas']].append(q)
            worst=min(pairrows,key=lambda q:(-q['delta_JCT'],q['job']));best=min(pairrows,key=lambda q:(q['delta_JCT'],q['job']));wanted={worst['job'],best['job']};trajectory=[]
            for method,item in (('SIA-SMART-P',a),('CAPRA-CoPack',b)):
                for event in stream(item[1]/'events.jsonl.gz'):
                    for e in event['executions']:
                        if e['job'] in wanted:trajectory.append(dict(method=method,round=event['round'],selection=event['selection']['selected'],P_status=event['selection'].get('P_status'),GPU_contract=event['plan'].get(e['job']),execution=e))
            dump(OUT/f'worst_cases/{key}_trajectories.json',trajectory);cases.extend([dict(case='worst',**worst),dict(case='best',**best)])
    tab(OUT/'comparisons_vs_sia.csv',compare);tab(OUT/'per_job_comparisons.csv',perjob,['instance','family','job','application','requested_GPUs','original_submission','Sia_JCT','CoPack_JCT','CoPack_over_Sia','delta_JCT','delta_waiting','delta_training','delta_recovery']);tab(OUT/'worst_cases.csv',cases,['case','instance','family','job','application','requested_GPUs','original_submission','Sia_JCT','CoPack_JCT','CoPack_over_Sia','delta_JCT','delta_waiting','delta_training','delta_recovery']);tab(OUT/'descriptive_groups.csv',[dict(group=k[0],value=k[1],n=len(rs),mean_CoPack_over_Sia=float(np.mean([q['CoPack_over_Sia'] for q in rs])),mean_delta_JCT=float(np.mean([q['delta_JCT'] for q in rs]))) for k,rs in groups.items()],['group','value','n','mean_CoPack_over_Sia','mean_delta_JCT'])
    aux=[]
    for key in ('N1','N2','P1','P2'):
        items=[good.get((key,x)) for x in ('SIA-SMART-P','SIA-SMART-AUX','CAPRA-CoPack')];r=dict(instance=key,status='COMPLETE_PASS' if all(items) else 'INCOMPLETE_TRIPLE')
        for label,item in zip(('Sia','AUX','CoPack'),items):r[label+'_mean_JCT']=item[0]['mean_jct'] if item else None
        for label,i,j in (('Sia_to_AUX',0,1),('Sia_to_CoPack',0,2),('AUX_to_CoPack',1,2)):r[label+'_improvement_pct']=100*(items[i][0]['mean_jct']-items[j][0]['mean_jct'])/items[i][0]['mean_jct'] if items[i] and items[j] else None
        aux.append(r)
    tab(OUT/'aux_comparisons.csv',aux)
    pairs=[r for r in compare if r['pair_status']=='COMPLETE_PASS'];stat=dict(pair_coverage=len(pairs),planned_pairs=10,wins=sum(r['outcome']=='WIN' for r in pairs),ties=sum(r['outcome']=='TIE' for r in pairs),losses=sum(r['outcome']=='LOSS' for r in pairs),worst_improvement_pct=min((r['improvement_pct'] for r in pairs),default=None),planned_ten_instance_geometric_speedup=None,planned_ten_instance_reduction_pct=None,conditional_completed_subset_geometric_speedup=float(np.exp(np.mean(np.log([r['speedup'] for r in pairs])))) if pairs else None,families={},bootstrap=None)
    for family,n in (('newtrace',6),('philly',4)):
        rs=[r for r in pairs if r['family']==family];gm=float(np.exp(np.mean(np.log([r['speedup'] for r in rs])))) if rs else None;stat['families'][family]=dict(complete_pairs=len(rs),planned=n,geometric_speedup=gm,reduction_pct=100*(1-1/gm) if gm else None,conditional=len(rs)!=n)
    if len(pairs)==10:
        gm=float(np.exp(np.mean(np.log([r['speedup'] for r in pairs]))));stat.update(planned_ten_instance_geometric_speedup=gm,planned_ten_instance_reduction_pct=100*(1-1/gm));rng=np.random.default_rng(20261129);n=np.log([r['speedup'] for r in pairs if r['family']=='newtrace']);p=np.log([r['speedup'] for r in pairs if r['family']=='philly']);samples=(rng.choice(n,(10000,6)).sum(axis=1)+rng.choice(p,(10000,4)).sum(axis=1))/10;gs=np.exp(samples);reduction=100*(1-1/gs);stat['bootstrap']=dict(seed=20261129,replicates=10000,unit='Complete workload instance, stratified by family',geometric_speedup_95_interval=np.quantile(gs,[.025,.975]).tolist(),reduction_pct_95_interval=np.quantile(reduction,[.025,.975]).tolist(),interpretation='Descriptive variation of these derived instances; not independent production-cluster generalization')
    dump(OUT/'aggregate_statistics.json',stat)
    import matplotlib;matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    plt.rcParams.update({'font.family':'DejaVu Sans','font.size':8,'svg.fonttype':'none','pdf.fonttype':42});figdir=RUN/'figures';figdir.mkdir(exist_ok=True)
    def finish(fig,name):
        fig.tight_layout()
        for ext in ('png','svg','pdf'):fig.savefig(figdir/f'{name}.{ext}',dpi=170)
        plt.close(fig)
    def bars(ax,keys,methods,metric,label):
        x=np.arange(len(keys));width=.8/len(methods)
        for i,method in enumerate(methods):ys=[good[k,method][0][metric] if (k,method) in good else np.nan for k in keys];ax.bar(x+(i-(len(methods)-1)/2)*width,ys,width=width*.95,label=method)
        ax.set_xticks(x,keys);ax.set_ylabel(label);ax.grid(axis='y',alpha=.2);ax.set_axisbelow(True);ax.legend(fontsize=7)
        for j,k in enumerate(keys):
            if any((k,m) not in good for m in methods):ax.text(j,.02,'missing',transform=ax.get_xaxis_transform(),rotation=90,ha='center',color='darkred')
    fig,axs=plt.subplots(2,1,figsize=(12,7));bars(axs[0],IDS,METHODS[:2],'mean_jct','Mean JCT (s)');axs[0].set_title('Frozen additional evaluation workloads; runtime seed=0; no per-instance error bars');ys=[r['improvement_pct'] if r['improvement_pct'] is not None else np.nan for r in compare];axs[1].bar(np.arange(10),ys,color=['tab:blue' if y>=0 else 'tab:red' for y in ys]);axs[1].set_xticks(np.arange(10),IDS);axs[1].set_ylabel('JCT reduction vs Smart-P (%)');axs[1].axhline(0,color='black',lw=.7)
    for ax in axs:ax.axvline(5.5,color='gray',ls='--');ax.grid(axis='y',alpha=.2)
    finish(fig,'main_JCT_and_improvement');fig,ax=plt.subplots(figsize=(10,4.8));bars(ax,['N1','N2','P1','P2'],['SIA-SMART-P','SIA-SMART-AUX','CAPRA-CoPack'],'mean_jct','Mean JCT (s)');ax.set_title('Only the four preregistered AUX controls');finish(fig,'AUX_ablation')
    fig,axs=plt.subplots(2,2,figsize=(14,8));bars(axs[0,0],IDS,METHODS[:2],'p95_jct','P95 JCT (s)');bars(axs[0,1],IDS,METHODS[:2],'p99_jct','P99 JCT (s)');bars(axs[1,1],IDS,METHODS[:2],'total_recovery','Actual recovery total (s)')
    for method in METHODS[:2]:axs[1,0].plot(IDS,[good[k,method][0]['decision_all_rounds']['p95'] if (k,method) in good else np.nan for k in IDS],marker='o',label=method)
    axs[1,0].set_ylabel('Full decision P95 (s)');axs[1,0].legend(fontsize=7);axs[1,0].grid(alpha=.2);finish(fig,'tails_overhead_actual_recovery')
    valid=sum(c['status']=='COMPLETE_PASS' for c in matrix);states=dict(Counter(c['status'] for c in matrix));budget=load(RUN/'budget_ledger.json');timing_report=dict(preparation_elapsed_seconds=budget.get('preparation_elapsed_seconds'),validation_controlled_seconds=sum(a.get('charged_seconds',0) for a in budget['attempts'] if a['kind'].startswith('validation')),simulation_controlled_seconds=sum(a.get('charged_seconds',0) for a in budget['attempts'] if a['kind']=='formal_simulation'),audit_controlled_seconds=sum(a.get('charged_seconds',0) for a in budget['attempts'] if a['kind']=='formal_audit'),formal_elapsed_seconds=time.monotonic()-budget['formal_start_monotonic'],task_elapsed_seconds=time.monotonic()-budget['task_start_monotonic'],analysis_worker_elapsed_seconds=time.monotonic()-began);dump(OUT/'time_accounting.json',timing_report)
    text=f'# CAPRA-CoPack R9 首批整体效果：实际结果\n\n正式24格中COMPLETE_PASS={valid}；状态={states}。仅全部24格通过时才称首批全部完成。主配对{len(pairs)}/10，AUX三方完整{sum(r["status"]=="COMPLETE_PASS" for r in aux)}/4。缺失指标是空值，未将部分完成均值用作总体。\n\n'
    text+='## 十个主实例\n\n'+md(compare,['instance','family','pair_status','Sia_mean_jct','CoPack_mean_jct','improvement_pct','Sia_p95_jct','CoPack_p95_jct','Sia_p99_jct','CoPack_p99_jct'])+'\n'
    text+=f'实例等权几何汇总：{json.dumps(stat,ensure_ascii=False)}。正百分比为降低；单格runtime seed均为0，十个输入不是十次随机种子重复。容差1e-7秒，实际秒差/百分比完整列出，数值胜负不自动称实质收益。bootstrap仅完整十对时生成，按6个newtrace/4个Philly分层抽完整实例10000次；不按作业/调度轮自举。\n\n'
    text+='## 四例AUX\n\n'+md(aux,['instance','status','Sia_mean_JCT','AUX_mean_JCT','CoPack_mean_JCT','Sia_to_AUX_improvement_pct','Sia_to_CoPack_improvement_pct','AUX_to_CoPack_improvement_pct'])+'\n'
    text+='AUX为真实SmartGpuStage+唯一F节点内优化，固定本轮stable reference节点；不是fast F-only改名。仅四例提供受控解释，差值不强行当精确组件因果比例，不外推其余六例。若AUX接近CoPack，节点内优化可能解释主要收益；否则还需结合GPU/放置/恢复轨迹。\n\n'
    text+='## 全24格状态\n\n'+md(result,['index','instance','method','expected','arrived','completed','censored','status','reason','mean_jct','decision_P95','total_recovery'])+'\n'
    text+='## 机制和个体\n\n'+md([dict(instance=q['instance'],method=q['method'],nonempty=q['counts'].get('nonempty_rounds'),P_COMPLETE=q['counts'].get('P_COMPLETE'),P_wins=q['counts'].get('P_wins'),G_wins=q['counts'].get('G_wins'),P_max_requests=q['counts'].get('P_max_requests'),P_max_combinations=q['counts'].get('P_max_combinations'),decision_P95=q['timing'].get('decision_seconds',{}).get('p95'),decision_max=q['timing'].get('decision_seconds',{}).get('max')) for q in mechs],['instance','method','nonempty','P_COMPLETE','P_wins','G_wins','P_max_requests','P_max_combinations','decision_P95','decision_max'])+'\n'+md(cases,['instance','case','job','application','requested_GPUs','Sia_JCT','CoPack_JCT','delta_JCT','delta_waiting','delta_training','delta_recovery'])+'\n'
    text+='每类GPU的同轮候选活跃/被选数及应用组成在composition_*.csv；活跃计数指可在该GPU训练的候选池，同一作业可同时属于三类型候选池，不能相加为独立作业。实际成员/节点配额在原始日志和node_quotas_*.csv。quota相对比例变化按应用、池/精评/预算状态、G内层赢家及嵌套耗时见mechanisms.json。GPU/CPU/RAM占用是模拟分配额度，不是硬件GPU/SM/CPU利用率；RAM是主机内存。sumrho不称samples/s。真实恢复总量来自执行片段，未累计候选预测delay冒充恢复。完整decision包含必要快照，proxy/exact属于P内嵌，不能重复相加；另给占60秒周期比。每个完整配对仅按预定差值选最好和最差作业，轨迹仅查已有日志。75–80作业的P99由少数最慢作业主导，不宣称稳定尾部优化。\n\n'
    text+='## 可信范围与下一步\n\n固定R8算法完整系统与适配Smart-P比较；收益不全部归因于R8画像分组。R8保护同状态Phi比较，不保证未来GPU、batch、等待或JCT不退化。Original是公开模板映射与假设，不是新硬件测量；所有输入保留原时间和名称，仅含三类实际应用，ImageNet=0。无法证明全部未参与过设计，称算法冻结后的新增评估负载，不宣称严格holdout或独立生产观测。\n\n'
    if len(pairs)==10:text+=f'主比较数值胜/平/负为{stat["wins"]}/{stat["ties"]}/{stat["losses"]}，最差改善{stat["worst_improvement_pct"]:.4f}%。先查明显退化作业与AUX差距、恢复/训练账本，再决定后续计划；不能把本轮结果当投稿保证。\n\n'
    else:text+='主比较不足十对，计划十例总体指标与bootstrap留空；条件性已完成子集不能代替完整计划。优先按未启动清单在原预算内显式resume；部分/超时格不自动重试。\n\n'
    text+=f'时间账本（秒）：{json.dumps(timing_report,ensure_ascii=False)}。准备及验证/正式/逐格审计/分析分别记录，validation是准备的子集；正式包含sim/audit/分析，不能重复相加。执行源码提交{m["actual_execution_head"]}；算法起点{BASE}；交付提交另见Git与推送回执，防止循环哈希。旧版本保留。\n\n'
    text+='复现/检查：`.venv/Scripts/python.exe -X utf8 -B scripts/prepare_copack_eval_r9.py --check`；`.venv/Scripts/python.exe -X utf8 -B scripts/freeze_copack_eval_r9.py --check`。正式入口：`.venv/Scripts/python.exe -X utf8 -B scripts/run_copack_eval_r9.py --manifest configs/experiment_manifest_copack_eval_r9_phase1.json`；续批加`--resume`，仅未启动格且原预算未过期，不能从round恢复或开启第二个6小时。只读核验：`.venv/Scripts/python.exe -X utf8 -B scripts/verify_copack_eval_r9.py`。本次封账后未启动格和部分格详见remaining_cells.json；失败/超时新尝试需后续明确政策。\n'
    (ROOT/'docs/CAPRA_COPACK_EVAL_R9_PHASE1_RESULTS.md').write_bytes(text.encode('utf8'));dump(OUT/'remaining_cells.json',[dict(index=c['index'],instance=c['instance'],method=c['method'],status=c['status'],reason=c.get('reason'),attempted=bool(c['attempts'])) for c in matrix if c['status']!='COMPLETE_PASS'])
    (ROOT/'docs/CAPRA_COPACK_EVAL_R9_NEXT_PLAN.md').write_bytes('# R9后续计划：均未运行\n\n- 容量实验16格：NOT_RUN\n- 到达压力8格：NOT_RUN\n- 长序列160/320作业8格：NOT_RUN\n- 画像误差、实机测量、外部Synergy-TUNE：NOT_RUN\n\n本轮不生成这些结果，不因当前收益自动调算法。先核对主配对覆盖、AUX和退化轨迹再决定。\n'.encode('utf8'))
    entry='# CAPRA-CoPack R9 Phase1 总入口\n\n'+f'固定算法起点：{BASE}；执行源码提交：{m["actual_execution_head"]}。COMPLETE_PASS {valid}/24；主配对{len(pairs)}/10。\n\n- [中文设计](docs/CAPRA_COPACK_EVAL_R9_PHASE1_DESIGN.md)\n- [实际结果报告](docs/CAPRA_COPACK_EVAL_R9_PHASE1_RESULTS.md)\n- [未执行后续计划](docs/CAPRA_COPACK_EVAL_R9_NEXT_PLAN.md)\n- [24格矩阵](runs/copack_eval_r9_phase1/matrix_ledger.json)\n- [预算与attempt](runs/copack_eval_r9_phase1/budget_ledger.json)\n- [全部分析](runs/copack_eval_r9_phase1/analysis/)\n- [原始执行](runs/copack_eval_r9_phase1/'+VERSION+'/)\n- [输入与溯源](data/copack_eval_r9_phase1/)\n- [冻结manifest](configs/experiment_manifest_copack_eval_r9_phase1.json)\n- [任务原文](runs/copack_eval_r9_phase1/USER_TASK_R9.txt)\n- [图PNG/SVG/PDF](runs/copack_eval_r9_phase1/figures/)\n\n新增实验入口src/capra/runtime_copack_eval_r9.py、runner_copack_eval_r9.py；动态N审计audit_copack_eval_r9.py；原R8文件保持。实际复现/只读核验/原预算内resume命令见结果报告。提交与推送仅本次新分支capra/copack-evaluation-r9。\n'
    (ROOT/'CAPRA_COPACK_EVAL_R9_PHASE1_START_HERE.md').write_bytes(entry.encode('utf8'));dump(OUT/'analysis_receipt.json',dict(status='PASS',valid_cells=valid,paired_instances=len(pairs),state_counts=states,actual_inputs=10,main_table_rows=len(result),wall_seconds=time.monotonic()-began,no_optimizer_or_training_runs=True));print(json.dumps(dict(event='R9_ANALYSIS_FINISHED',valid_cells=valid,pairs=len(pairs),geometric=stat['planned_ten_instance_geometric_speedup'],wall_seconds=time.monotonic()-began)),flush=True)
if __name__=='__main__':main()
