"""Descriptive R10 analysis from closed raw/independent evidence. No optimizers."""
from .common import *
import gzip,math
from collections import Counter,defaultdict
import numpy as np
from capra.audit_copack_r8 import AuditResponses
from capra.audit_copack_eval_r9 import complete_lines
FIELDS=('mean_jct','median_jct','p95_jct','p99_jct','makespan','total_waiting','total_training','total_recovery')
def distribution(xs):return dict(n=len(xs),p50=float(np.quantile(xs,.5)),p95=float(np.quantile(xs,.95)),p99=float(np.quantile(xs,.99)),max=max(xs)) if xs else None
def md(rs,fields):
    def f(v):return '—' if v is None or v=='' else f'{v:.4f}' if isinstance(v,float) else str(v)
    return '| '+' | '.join(fields)+' |\n| '+' | '.join('---' for _ in fields)+' |\n'+''.join('| '+' | '.join(f(q.get(k)) for k in fields)+' |\n' for q in rs)
def stream(raw):
    with gzip.open(raw/'events.jsonl.gz','rt',encoding='utf8') as f:
        for line in complete_lines(f,load(raw/'termination.json')):yield json.loads(line)
def extra(c,out):
    raw=ROOT/c['output'];summary=load(raw/'summary.json');start=load(raw/'start.json');apps={q['name']:q['application'] for q in read_csv(ROOT/c['workload'])};nodes={n['id']:n for n in load(ROOT/c['cluster'])};response=AuditResponses(ROOT/c['responses']);app=defaultdict(Counter);timing=defaultdict(list);sel=Counter();pool=Counter();component=Counter();totalframe=0
    with gzip.open(out/f'resources_{c["index"]:02d}.csv.gz','wt',encoding='utf8',newline='') as resource:
        import csv
        writer=csv.DictWriter(resource,['round','time','node','GPU_quota_fraction','CPU_quota_fraction','host_RAM_quota_fraction']);writer.writeheader()
        for r in stream(raw):
            totalframe+=1;s=r['selection'];sel['nonempty']+=bool(r['plan']);sel['selected_'+s['selected']]+=1;sel['status_'+s.get('P_status','NOT_COPACK')]+=1
            for key in ('decision_seconds','gpu_stage_seconds','reference_seconds','commit_seconds'):
                if key in r:timing[key].append(r[key])
            timing['decision_fraction_of_60s'].append(r['decision_seconds']/60)
            if c['method']=='CAPRA-CoPack':
                p=s['P'];sel['P_wins']+=s['selected']=='P';sel['G_wins']+=s['selected']=='G';pool['requests']+=len(p['exact_requests']);pool['combinations']+=len(p['combinations']);pool['max_requests']=max(pool['max_requests'],len(p['exact_requests']));pool['max_combinations']=max(pool['max_combinations'],len(p['combinations']))
                for t in p['types']:
                    for k in ('scanned','feasible_count','pool_count'):pool[k]+=t.get(k,0) or 0
                    pool['pool_truncated_type_rounds']+=t['pool_limit_hit'];pool['exact_candidates']+=len(t.get('exact',[]))
                for k,v in s['timing'].items():timing['CoPack_'+k].append(v)
                sel['G_internal_'+s['G_internal_winner']]+=1
            for k,a in r['allocations'].items():
                q=app[apps[k]];n=nodes[a['node']];g=a['gpus'];q['allocation_samples']+=1
                for f,base in [('cpu',n['cpu']*g/n['gpus']),('ram',n['ram']*g/n['gpus'])]:q[f+'_above_proportion']+=a[f]>base+EPS;q[f+'_below_proportion']+=a[f]<base-EPS
            for e in r['executions']:
                a=e['allocation']
                if not a or not e['training']:continue
                t=e['training'];q=app[apps[e['job']]];n=nodes[a['node']];g=a['gpus'];cp=n['cpu']*g/n['gpus'];mp=n['ram']*g/n['gpus'];q['training_seconds']+=t;q['CPU_per_GPU_training_integral']+=t*a['cpu']/g;q['RAM_per_GPU_training_integral']+=t*a['ram']/g;q['rho_training_integral']+=t*a['rho'];q['proportional_rho_training_integral']+=t*response.rho(apps[e['job']],g,cp,mp);cd=a['rho']-response.rho(apps[e['job']],g,cp,a['ram']);rd=a['rho']-response.rho(apps[e['job']],g,a['cpu'],mp);q['CPU_conditional_delta_rho_integral']+=t*cd;q['RAM_conditional_delta_rho_integral']+=t*rd;q['CPU_positive_actual_training_seconds']+=t*(cd>EPS);q['RAM_positive_actual_training_seconds']+=t*(rd>EPS)
            for nid,use in r['node_usage'].items():n=nodes[nid];writer.writerow(dict(round=r['round'],time=r['time'],node=nid,GPU_quota_fraction=use[0]/n['gpus'],CPU_quota_fraction=use[1]/n['cpu'],host_RAM_quota_fraction=use[2]/n['ram']))
    byapp=[]
    for a,q in app.items():
        t=q['training_seconds'];byapp.append(dict(application=a,**dict(q),mean_CPU_per_GPU_during_training=q['CPU_per_GPU_training_integral']/t if t else None,mean_host_RAM_per_GPU_during_training=q['RAM_per_GPU_training_integral']/t if t else None,mean_rho_during_training=q['rho_training_integral']/t if t else None))
    op=load(raw/'independent_audit_attempt01/opportunity_summary.json') if (raw/'independent_audit_attempt01/opportunity_summary.json').exists() else None;coverage=Counter();oppath=raw/'independent_audit_attempt01/opportunity.jsonl.gz'
    if oppath.exists():
        with gzip.open(oppath,'rt',encoding='utf8') as f:
            for line in f:
                q=json.loads(line);coverage['selected_sensitive_job_rounds']+=sum(n for a,n in q['applications'].items() if a!='bert');coverage['selected_neutral_job_rounds']+=q['applications'].get('bert',0);coverage['selected_type_rounds']+=q['selected_count']>0;coverage['actual_final_mixed_type_rounds']+=any(len({apps[k] for k in group})>1 for group in q['actual_final_groups'].values());coverage['free_complementary_pairs']+=len(q['profile_complementary_free_pairs']);coverage['potential_complementary_type_rounds']+=q['complete_groups_with_resource_complementarity']>0
    denominator=coverage['selected_sensitive_job_rounds'];coverage=dict(coverage);coverage['free_pair_instances_per_selected_sensitive_job_round']=coverage.get('free_complementary_pairs',0)/denominator if denominator else None
    return dict(index=c['index'],scenario=c['scenario'],seed=c['seed'],method=c['method'],qualification=c['status'],frames=totalframe,selection=dict(sel),pool=dict(pool),timing={k:distribution(v) for k,v in timing.items()},by_application=byapp,opportunity=op,coverage_normalized=coverage,quota_not_hardware_utilization=True,predicted_Phi_not_JCT_guarantee=True)
def aggregate(rs,planned):
    ok=[q for q in rs if q['pair_status']=='COMPLETE_PASS'];speed=[q['speedup'] for q in ok];gm=math.exp(sum(math.log(x) for x in speed)/len(speed)) if speed else None;return dict(coverage=len(ok),planned=planned,conditional=len(ok)!=planned,conditional_geometric_speedup=gm,conditional_reduction_pct=100*(1-1/gm) if gm else None,planned_geometric_speedup=gm if len(ok)==planned else None,planned_reduction_pct=100*(1-1/gm) if gm and len(ok)==planned else None,wins=sum(q['outcome']=='WIN' for q in ok),ties=sum(q['outcome']=='TIE' for q in ok),losses=sum(q['outcome']=='LOSS' for q in ok),worst_improvement_pct=min((q['improvement_pct'] for q in ok),default=None))
def main():
    began=time.monotonic();out=RUN/'analysis';out.mkdir(exist_ok=True);cs=load(RUN/'matrix_ledger.json')['cells'];main=[];good={};mechanisms=[]
    for c in cs:
        d=ROOT/c['output'];s=load(d/'summary.json') if (d/'summary.json').exists() else {};ok=c['status']=='COMPLETE_PASS';row=dict(index=c['index'],scenario=c['scenario'],workload_seed=c['seed'],method=c['method'],status=c['status'],reason=c.get('reason'),expected=80,loaded=s.get('jobs_loaded_count',0),arrived=s.get('arrived_count',0),completed=s.get('completed_count',0),censored=80-s.get('completed_count',0),audit=s.get('audit_status'),simulation_seconds=c.get('simulation_seconds'),audit_seconds=c.get('audit_seconds'),logical_wall_seconds=c.get('logical_wall_seconds'),workload_sha256=sha(ROOT/c['workload']))
        for k in FIELDS:row[k]=s.get(k) if ok else None
        if ok:
            good[c['scenario'],c['seed'],c['method']]=(s,d,c)
            for k,v in s['decision_all_rounds'].items():row['decision_'+k]=v
            row.update(pure_node_migrations=s['counts'].get('pure_node_migrations',0),GPU_reconfigurations_or_combined=s['counts'].get('configuration_or_combined_changes',0),aux_updates=s['transitions'].get('aux_update',0))
            aux=s.get('training_auxiliary_metrics',{});train=s.get('actual_training_seconds',0)
            for key in ('CPU_positive_training_seconds','RAM_positive_training_seconds'):row[key.removesuffix('_seconds')+'_actual_seconds']=aux.get(key,0)*train
        main.append(row)
        if (d/'events.jsonl.gz').exists() and (d/'start.json').exists():mechanisms.append(extra(c,out))
    table(out/'main_results.csv',main);dump(out/'mechanisms.json',mechanisms);table(out/'timing.csv',[dict(scenario=q['scenario'],seed=q['seed'],method=q['method'],component=k,**v) for q in mechanisms for k,v in q['timing'].items() if v]);table(out/'application_resource_response.csv',[dict(scenario=q['scenario'],seed=q['seed'],method=q['method'],qualification=q['qualification'],**a) for q in mechanisms for a in q['by_application']]);table(out/'opportunity_summary.csv',[dict(scenario=q['scenario'],seed=q['seed'],method=q['method'],qualification=q['qualification'],**q['opportunity']['counts']) for q in mechanisms if q['opportunity']]);table(out/'opportunity_normalized.csv',[dict(scenario=q['scenario'],seed=q['seed'],method=q['method'],qualification=q['qualification'],**q['coverage_normalized']) for q in mechanisms])
    compare=[];perjob=[];worst=[];byapp=[]
    pairs=[('SIA-SMART-P','SIA-SMART-AUX'),('SIA-SMART-P','CAPRA-CoPack'),('SIA-SMART-AUX','CAPRA-CoPack')]
    instances=[(f'E{i}',s) for i in range(1,5) for s in (0,1,2)]+[('E5',0),('E6',0)]
    for scene,seed in instances:
        for baseline,method in pairs:
            left=good.get((scene,seed,baseline));right=good.get((scene,seed,method));q=dict(scenario=scene,seed=seed,baseline=baseline,method=method,role='MAIN' if int(scene[1:])<=4 else 'BOUNDARY',pair_status='COMPLETE_PASS' if left and right else 'INCOMPLETE_PAIR')
            for label,item in [('baseline',left),('method',right)]:
                for k in ('mean_jct','p95_jct','p99_jct'):q[label+'_'+k]=item[0][k] if item else None
            q.update(speedup=left[0]['mean_jct']/right[0]['mean_jct'] if left and right else None,improvement_pct=100*(left[0]['mean_jct']-right[0]['mean_jct'])/left[0]['mean_jct'] if left and right else None,delta_mean_seconds=right[0]['mean_jct']-left[0]['mean_jct'] if left and right else None);q['outcome']=('TIE' if abs(q['delta_mean_seconds'])<=1e-7 else 'WIN' if q['delta_mean_seconds']<0 else 'LOSS') if left and right else 'UNQUALIFIED';compare.append(q)
            if not left or not right:continue
            ll={j['job']:j for j in read_csv(left[1]/'per_job.csv')};rr={j['job']:j for j in read_csv(right[1]/'per_job.csv')};local=[]
            for name,a in ll.items():
                b=rr[name];p=dict(scenario=scene,seed=seed,baseline=baseline,method=method,job=name,application=a['application'],baseline_JCT=float(a['jct']),method_JCT=float(b['jct']),method_over_baseline=float(b['jct'])/float(a['jct']),delta_JCT=float(b['jct'])-float(a['jct']))
                for f in ('waiting','training','recovery'):p['delta_'+f]=float(b[f])-float(a[f])
                assert abs(p['delta_JCT']-sum(p['delta_'+f] for f in ('waiting','training','recovery')))<1e-7;local.append(p);perjob.append(p)
            for app in sorted({p['application'] for p in local}):xs=[p for p in local if p['application']==app];byapp.append(dict(scenario=scene,seed=seed,baseline=baseline,method=method,application=app,jobs=len(xs),baseline_mean_JCT=float(np.mean([p['baseline_JCT'] for p in xs])),method_mean_JCT=float(np.mean([p['method_JCT'] for p in xs])),mean_delta_JCT=float(np.mean([p['delta_JCT'] for p in xs])),total_delta_waiting=sum(p['delta_waiting'] for p in xs),total_delta_training=sum(p['delta_training'] for p in xs),total_delta_recovery=sum(p['delta_recovery'] for p in xs)))
            if baseline=='SIA-SMART-P' and method=='CAPRA-CoPack':
                bad=min(local,key=lambda p:(-p['delta_JCT'],p['job']));best=min(local,key=lambda p:(p['delta_JCT'],p['job']));worst.extend([dict(case='worst',**bad),dict(case='best',**best)]);wanted={bad['job'],best['job']}
                with gzip.open(out/f'trajectories_{scene}_seed{seed}.jsonl.gz','wt',encoding='utf8') as f:
                    for meth in METHODS:
                        item=good.get((scene,seed,meth))
                        if not item:continue
                        for r in stream(item[1]):
                            for e in r['executions']:
                                if e['job'] in wanted:f.write(json.dumps(dict(method=meth,round=r['round'],time=r['time'],selection=r['selection']['selected'],P_status=r['selection'].get('P_status'),GPU_batch_contract=r['plan'].get(e['job']),transition=next((x for x in r['transitions'] if x['job']==e['job']),None),execution=e),ensure_ascii=False)+'\n')
    table(out/'comparisons.csv',compare);table(out/'per_job_comparisons.csv',perjob,['scenario','seed','baseline','method','job','application','baseline_JCT','method_JCT','method_over_baseline','delta_JCT','delta_waiting','delta_training','delta_recovery']);table(out/'worst_cases.csv',worst,['case','scenario','seed','baseline','method','job','application','baseline_JCT','method_JCT','method_over_baseline','delta_JCT','delta_waiting','delta_training','delta_recovery']);table(out/'application_JCT.csv',byapp,['scenario','seed','baseline','method','application','jobs','baseline_mean_JCT','method_mean_JCT','mean_delta_JCT','total_delta_waiting','total_delta_training','total_delta_recovery'])
    aggregate_rows=[];stats={}
    for baseline,method in pairs:
        mainpairs=[q for q in compare if q['role']=='MAIN' and q['baseline']==baseline and q['method']==method];ag=aggregate(mainpairs,12);ag['bootstrap']=None;all_main=all(c['status']=='COMPLETE_PASS' for c in cs[:36])
        if not all_main:ag.update(planned_geometric_speedup=None,planned_reduction_pct=None,conditional=True,complete_planned_three_method_main_matrix=False)
        if all_main:
            rng=np.random.default_rng(20261130);logs=[]
            for scene in ('E1','E2','E3','E4'):xs=np.log([q['speedup'] for q in mainpairs if q['scenario']==scene]);logs.append(rng.choice(xs,(10000,3)).sum(axis=1))
            speeds=np.exp(sum(logs)/12);ag['bootstrap']=dict(seed=20261130,replicates=10000,unit='paired workload instance, stratified by four scenarios',speedup_95=np.quantile(speeds,[.025,.975]).tolist(),reduction_pct_95=np.quantile(100*(1-1/speeds),[.025,.975]).tolist(),interpretation='Descriptive shuffle/name sensitivity under fixed synthetic scenarios; no job/round independence or hardware/generalization claim')
        stats[baseline+' -> '+method]=ag
        for label,scenes,planned in [('ALL_MAIN',('E1','E2','E3','E4'),12),('CPU_FAMILY',('E1','E2'),6),('RAM_FAMILY',('E3','E4'),6)]+[(e,(e,),3) for e in ('E1','E2','E3','E4')]:
            sub=aggregate([q for q in mainpairs if q['scenario'] in scenes],planned)
            if label=='ALL_MAIN' and not all_main:sub.update(planned_geometric_speedup=None,planned_reduction_pct=None,conditional=True)
            aggregate_rows.append(dict(group=label,baseline=baseline,method=method,**sub))
    dump(out/'aggregate_statistics.json',stats);table(out/'aggregate_by_scenario_family.csv',aggregate_rows);dump(out/'remaining_cells.json',[dict(index=c['index'],scenario=c['scenario'],seed=c['seed'],method=c['method'],status=c['status'],reason=c.get('reason'),attempted=bool(c['attempts'])) for c in cs if c['status']!='COMPLETE_PASS'])
    import matplotlib;matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    plt.rcParams.update({'font.family':'DejaVu Sans','font.size':8,'svg.fonttype':'none','pdf.fonttype':42});figdir=RUN/'figures';figdir.mkdir(exist_ok=True)
    def finish(fig,name):
        fig.tight_layout()
        for ext in ('png','svg','pdf'):fig.savefig(figdir/f'{name}.{ext}',dpi=160)
        plt.close(fig)
    def plotbars(ax,keys,metric,ylabel):
        x=np.arange(len(keys));width=.24
        for i,meth in enumerate(METHODS):ax.bar(x+(i-1)*width,[good[k[0],k[1],meth][0][metric] if (k[0],k[1],meth) in good else np.nan for k in keys],width,label=meth)
        ax.set_xticks(x,[f'{e}/s{s}' for e,s in keys]);ax.set_ylabel(ylabel);ax.grid(axis='y',alpha=.2);ax.legend(fontsize=6)
        for i,k in enumerate(keys):
            if any((k[0],k[1],meth) not in good for meth in METHODS):ax.text(i,.02,'missing',transform=ax.get_xaxis_transform(),rotation=90,ha='center',color='darkred')
    fig,axs=plt.subplots(2,1,figsize=(14,8));plotbars(axs[0],instances[:12],'mean_jct','Mean JCT (s)');axs[0].set_title('Controlled synthetic resource complementarity; seeds shuffle order/names only');imp=[next(q for q in compare if (q['scenario'],q['seed'],q['baseline'],q['method'])==(e,s,'SIA-SMART-P','CAPRA-CoPack'))['improvement_pct'] for e,s in instances[:12]];axs[1].bar(np.arange(12),[v if v is not None else np.nan for v in imp],color=['tab:red' if v is not None and v<0 else 'tab:blue' for v in imp]);axs[1].set_xticks(np.arange(12),[f'{e}/s{s}' for e,s in instances[:12]]);axs[1].set_ylabel('CoPack JCT reduction vs Smart-P (%)');axs[1].axhline(0,color='black',lw=.8)
    for i,v in enumerate(imp):
        if v is None:axs[1].text(i,.02,'missing',transform=axs[1].get_xaxis_transform(),rotation=90,color='darkred',ha='center')
    for ax in axs:ax.axvline(5.5,color='gray',ls='--')
    finish(fig,'main_JCT_improvement');fig,axs=plt.subplots(2,2,figsize=(14,8));plotbars(axs[0,0],instances[:12],'p95_jct','P95 JCT (s)');plotbars(axs[0,1],instances[:12],'p99_jct','P99 JCT (s)');plotbars(axs[1,0],instances[:12],'total_recovery','Actual recovery (job s)')
    for meth in METHODS:axs[1,1].plot([f'{e}/s{s}' for e,s in instances[:12]],[good[e,s,meth][0]['decision_all_rounds']['p95'] if (e,s,meth) in good else np.nan for e,s in instances[:12]],marker='o',label=meth)
    axs[1,1].set_ylabel('Full decision P95 (s)');axs[1,1].legend(fontsize=6);finish(fig,'tails_recovery_overhead');fig,ax=plt.subplots(figsize=(9,5));plotbars(ax,instances[12:],'mean_jct','Mean JCT (s)');ax.set_title('Boundary controls only; do not pool with main scenarios');finish(fig,'boundary_controls');mechanism=load(RUN/'mechanism/summary.json');fig,ax=plt.subplots(figsize=(9,5));x=np.arange(4);vals=mechanism['M2'];ax.bar(x-.18,[q['actual_allocator']['separated']['sumrho'] for q in vals],.36,label='Separated: actual allocator');ax.bar(x+.18,[q['actual_allocator']['mixed']['sumrho'] for q in vals],.36,label='Mixed: actual allocator');ax.set_xticks(x,[q['condition'] for q in vals]);ax.set_ylabel('sumrho (model response; not throughput)');ax.set_title('Fixed4-GPU contracts, no Job.step or commit');ax.legend();finish(fig,'mechanism_M2')
    b=load(RUN/'budget_ledger.json');timing=dict(preparation_elapsed_seconds=b.get('preparation_elapsed_seconds'),phase01_wall_seconds=(b.get('formal_start_monotonic') or time.monotonic())-b['phase01_start_monotonic'],command_seconds_by_kind={k:sum(q['charged_seconds'] for q in b['attempts'] if q['kind']==k) for k in sorted({q['kind'] for q in b['attempts'] if q['state']!='RUNNING'})},analysis_worker_seconds=time.monotonic()-began,task_elapsed_seconds=time.monotonic()-b['task_start_monotonic'],formal_elapsed_seconds=time.monotonic()-b['formal_start_monotonic'] if b['formal_start_monotonic'] is not None else None,nested_time_note='Validation mainly inside preparation; audit inside logical-cell600s and formal window; final analysis/closure inside formal/task. Do not sum nested clocks.');dump(out/'time_accounting.json',timing)
    valid=sum(c['status']=='COMPLETE_PASS' for c in cs);states=dict(Counter(c['status'] for c in cs));text='# CAPRA-CoPack R10：资源互补机会实验实际结果\n\n'+f'COMPLETE_PASS {valid}/42，状态{states}。只有全部完整且审计通过才称42格全部完成；部分格总体指标为null。\n\n## 固定合约机制\n\n'+json.dumps(dict(M1=mechanism['M1'],M2=mechanism['M2']),ensure_ascii=False,indent=2)+'\n\n完整70/24布局及M3真实transition见mechanism与中文机制报告；sumrho和Phi不是JCT、实测吞吐或实际恢复。\n\n## 全42格\n\n'+md(main,['index','scenario','workload_seed','method','status','expected','loaded','arrived','completed','censored','mean_jct','p95_jct','p99_jct','makespan','total_recovery'])+'\n\n## 配对性能\n\n'+md(compare,['scenario','seed','baseline','method','role','pair_status','baseline_mean_jct','method_mean_jct','improvement_pct','baseline_p95_jct','method_p95_jct','baseline_p99_jct','method_p99_jct'])+'\n\n## 场景、资源族和整体\n\n'+md(aggregate_rows,['group','baseline','method','coverage','planned','conditional','conditional_reduction_pct','planned_reduction_pct','wins','ties','losses'])+'\n'+json.dumps(stats,ensure_ascii=False,indent=2)+'\n\n主统计单位为4场景×3批内顺序/命名seed，runtime随机数固定0；同CSV的job/round不是独立重复。仅主36格全部PASS才生成完整12实例bootstrap（场景分层、分析seed20261130、10000次）；否则计划总值留空、子集结果明确条件性。E5/E6不混入主汇总。\n\n## 机会与开销\n\n'+md([dict(scenario=q['scenario'],seed=q['seed'],method=q['method'],qualification=q['qualification'],**(q['opportunity']['counts'] if q['opportunity'] else {}),decision_P95=q['timing'].get('decision_seconds',{}).get('p95'),decision_max=q['timing'].get('decision_seconds',{}).get('max')) for q in mechanisms],['scenario','seed','method','qualification','profile_complementary_type_rounds','profile_complementary_pair_instances','full_complementary_group_instances','P_wins','G_wins','decision_P95','decision_max'])+'\n\n每轮每类型真实selected合约、锁、可行异类对/完整组、画像正响应见各格独立审计下opportunity.jsonl.gz。实际资源持有active与兼容候选队列分开。原G/P成员、物理映射、配额和rho同列保存；资源占用CSV是模拟配额比例，不是硬件CPU/SM利用率。\n\nCPU/RAM条件响应按实际训练片段统计，application_resource_response.csv的*_actual_training_seconds为秒，条件delta_rho积分另列；R9继承summary中同名seconds字段原为训练时间归一化比率，main_results已明确换回实际秒。RAM配额变化不自动代表RAM加速。Original公开模板映射、固定锚点3/62.5；低RAM46.875未重新归一化。\n\n## 归因与个体\n\nSmart-P/AUX使用SmartGpuStage，CoPack保留fast GpuStage，完整系统差异不能全部归于P。固定GPU合约机制负责隔离放置与配额；首次建立互补布局与稳定后迁移的真实代价不同。局部Phi不保证未来GPU/batch、恢复或JCT不退化。\n\n'+md(worst,['case','scenario','seed','job','application','baseline_JCT','method_JCT','delta_JCT','delta_waiting','delta_training','delta_recovery'])+'\n\n每实例仅按预定差值选最好/最差，轨迹来自既有日志，不追加优化回放。P95/P99均完整披露，80作业P99受少数最慢作业影响。\n\n## 边界与限制\n\nE1/E2仅改组成；E3/E4仅改组成。CPU组与RAM组同时改变应用和RAM容量，非单因素比较。E5与E1引用同一CSV，容量提高到9 CPU/GPU；E6保留E1作业集合只变arrival。两者仅边界诊断，各自同输入内比较，E6原始JCT不与E1跨输入比较。按机会强弱、真实直接CPU/RAM收益、纯节点迁移和GPU轨迹解释，不以P采用率或必须赢决定继续。\n\n本轮是受控合成资源互补/算法冻结后的机制评估，非生产trace、严格holdout或新硬件实测。GL、外部新基线、画像改动和算法优化均未运行。\n\n## 版本、预算与复现\n\n'+f'R9基线{BASE}；R8算法{ALGORITHM}；实际执行源码见freeze_receipt，最终交付提交和远端HEAD另记避免自引用。时间账本：{json.dumps(timing,ensure_ascii=False)}。所有attempt保留，正常超时/负收益/低P不重试。\n\n'+'''准备校验：`.venv/Scripts/python.exe -X utf8 -B scripts/prepare_copack_opportunity_r10.py --check`。冻结核对：`.venv/Scripts/python.exe -X utf8 -B scripts/freeze_copack_opportunity_r10.py --check`。实际运行：`.venv/Scripts/python.exe -X utf8 -B scripts/run_copack_opportunity_r10.py --manifest configs/experiment_manifest_copack_opportunity_r10.json`。原预算内续批加`--resume`，只继续未启动格，不从round恢复，不重跑已通过/部分格，不开启新窗口。只读核验：`.venv/Scripts/python.exe -X utf8 -B scripts/verify_copack_opportunity_r10.py`。缺口与原因见remaining_cells.json，后续新尝试须明确政策并保留旧时间。\n''';(ROOT/'docs/CAPRA_COPACK_R10_OPPORTUNITY_RESULTS.md').write_text(text,encoding='utf8')
    entry=f'# CAPRA-CoPack R10 总入口\n\n实际状态：{valid}/42 COMPLETE_PASS；{states}。所有性能仅完整审计合格格；不足12主实例时不冒充全体。\n\n- [设计](docs/CAPRA_COPACK_R10_OPPORTUNITY_DESIGN.md)\n- [预检](docs/CAPRA_COPACK_R10_PREFLIGHT.md)\n- [固定合约机制](docs/CAPRA_COPACK_R10_MECHANISM.md)\n- [实际结果](docs/CAPRA_COPACK_R10_OPPORTUNITY_RESULTS.md)\n- [全部原始与分析](runs/copack_opportunity_r10/)\n- [42格状态](runs/copack_opportunity_r10/matrix_ledger.json)\n- [预算及每次命令](runs/copack_opportunity_r10/budget_ledger.json)\n- [冻结manifest](configs/experiment_manifest_copack_opportunity_r10.json)\n- [输入及溯源](data/copack_opportunity_r10/)\n- [未完成清单](runs/copack_opportunity_r10/analysis/remaining_cells.json)\n- [原始用户任务](runs/copack_opportunity_r10/USER_TASK_R10.txt)\n\nR9基线{BASE}；算法{ALGORITHM}；执行源码提交与快照见freeze_receipt，最终交付与远端验证另见Git及交付回执。复现/核验/续批规则见结果报告。\n';(ROOT/'CAPRA_COPACK_R10_START_HERE.md').write_text(entry,encoding='utf8');dump(out/'analysis_receipt.json',dict(status='PASS',valid_cells=valid,total=42,states=states,no_production_optimizer_or_training=True,wall_seconds=time.monotonic()-began));print(json.dumps(dict(event='R10_ANALYSIS_END',valid=valid,states=states,seconds=time.monotonic()-began)),flush=True)
if __name__=='__main__':main()
