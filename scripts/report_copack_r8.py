"""Read actual sealed evidence; no scheduling, allocator or training calls."""
from pathlib import Path
import sys,argparse,time,csv,gzip,json,math
from collections import Counter,defaultdict
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
from capra.protocol_copack_r8 import *
def table(path,rows):
    path.parent.mkdir(parents=True,exist_ok=True)
    fields=list(dict.fromkeys(k for row in rows for k in row))
    with path.open('w',encoding='utf8',newline='') as f:w=csv.DictWriter(f,fields);w.writeheader();w.writerows(rows)
def records(d):
    with gzip.open(d/'events.jsonl.gz','rt',encoding='utf8') as f:
        for line in f:yield json.loads(line)
def value(x):return '—' if x is None else f'{x:.3f}' if isinstance(x,float) else str(x)
def md(rows,fields):return '| '+' | '.join(fields)+' |\n| '+' | '.join('---' for _ in fields)+' |\n'+''.join('| '+' | '.join(value(r.get(k)) for k in fields)+' |\n' for r in rows)
def dist(values):
    import numpy as np
    return dict(n=len(values),median=float(np.quantile(values,.5)),p95=float(np.quantile(values,.95)),p99=float(np.quantile(values,.99)),max=max(values)) if values else None
def mechanism(d):
    status=Counter();gwin=Counter();winner=Counter();timing=defaultdict(list);pool=Counter();requests=Counter();deltas=[];roundrows=[];caseA=None;caseB=None;pure=0;over=0;maxreq=0;maxcomb=0
    for r in records(d):
        s=r['selection'];p=s['P'];status[p['status']]+=1;gwin[s['G_internal_winner']]+=1;winner[s['selected']]+=1;over+=r['decision_seconds']>5.;timing['decision'].append(r['decision_seconds']);timing['GPU'].append(r['gpu_stage_seconds']);timing['commit'].append(r['commit_seconds']);timing['snapshot'].append(r['pre_snapshot_seconds'])
        for k,v in s['timing'].items():timing[k].append(v)
        # Shared placement budget overrun is distinct from full decision >5s.
        timing['placement'].append(s['candidate_seconds']);requests['P_requests']+=len(p['exact_requests']);maxreq=max(maxreq,len(p['exact_requests']));maxcomb=max(maxcomb,len(p['combinations']))
        if p.get('allocator'):
            requests['P_cold']+=p['allocator']['ram_calls'];requests['P_hits']+=p['allocator']['ram_cache_hits']
        for t in p['types']:
            pool['type_states']+=1;pool['raw_masks_scanned']+=t['scanned'];pool['feasible_layouts']+=t['feasible_count'];pool['retained_layouts']+=t.get('pool_count',0);pool['truncated_type_states']+=bool(t['pool_limit_hit']);pool['enumeration_complete_type_states']+=bool(t['enumeration_complete'])
        for ev in r['transitions']:
            k=ev['job'];a=r['allocations'].get(k);old=r['current'].get(k)
            if a and old and a['node']!=old['node'] and (a['gpu_type'],a['gpus'])==(old['gpu_type'],old['gpus']) and r['batch_before'].get(k)=={f:r['plan'][k][f] for f in ('atomic_bsz','accum_steps')}:pure+=1
        row=dict(round=r['round'],selected=s['selected'],G_internal=s['G_internal_winner'],P_status=p['status'],P_requests=len(p['exact_requests']),combinations=len(p['combinations']),decision_seconds=r['decision_seconds'],G_seconds=s['timing']['G'],P_seconds=s['timing']['P'])
        if p['status']=='P_COMPLETE':
            gr=sum(a['rho'] for a in s['G_allocations'].values());pr=sum(a['rho'] for a in p['allocations'].values());gp=s['G_score']['phi'];pp=p['score']['phi'];dr=pr-gr;dp=pp-gp;dl=(pr-pp)-(gr-gp);assert abs(dp-(dr-dl))<1e-7
            row.update(delta_sumrho=dr,delta_phi=dp,delta_loss=dl,delta_new_cost=p['score']['total_new_cost']-s['G_score']['total_new_cost'],G_sumrho=gr,P_sumrho=pr,G_phi=gp,P_phi=pp);deltas.append({k:row[k] for k in ('round','delta_sumrho','delta_phi','delta_loss','delta_new_cost')})
            key=(-dp,r['round'],json.dumps(p['combinations'][p['chosen_combination']]['canonical'],sort_keys=True))
            if caseA is None or key<caseA[0]:caseA=(key,r)
            if dr>EPS and s['selected']!='P':
                key=(-dr,r['round'],json.dumps(p['combinations'][p['chosen_combination']]['canonical'],sort_keys=True))
                if caseB is None or key<caseB[0]:caseB=(key,r)
        roundrows.append(row)
    return dict(status_counts=dict(status),winner=dict(winner),G_internal_winner=dict(gwin),rounds=len(roundrows),P_complete=status['P_COMPLETE'],P_selected=winner['P'],P_complete_rate=status['P_COMPLETE']/len(roundrows) if roundrows else None,P_selected_rate=winner['P']/len(roundrows) if roundrows else None,pool=dict(pool),requests=dict(requests),P_max_requests=maxreq,max_combinations=maxcomb,pure_node_migrations= pure,full_decision_over5_count=over,placement_over5_count=sum(v>5. for v in timing['placement']),timing={k:dist(v) for k,v in timing.items()},delta_identity_checked_rounds=len(deltas)),roundrows,caseA,caseB
def resource_case(out,name,r,start):
    s=r['selection'];p=s['P'];nodes={n['id']:n for n in load(ROOT/start['inputs']['cluster']['relative'])};rows=[]
    for k,a in sorted(p['allocations'].items()):
        nid=a['node'];n=nodes[nid];key=k+'|'+nid;d=p['job_node'].get(key,{});ref=p['references'].get(key,dict(cpu=n['cpu']*a['gpus']/n['gpus'],ram=n['ram']*a['gpus']/n['gpus']));q0=d['grid'][d['chain'][0]] if d.get('chain') else r['locks'].get(k)
        rows.append(dict(job=k,node=nid,gpu=a['gpus'],locked=k in r['locks'],reference_cpu=ref['cpu'],reference_ram=ref['ram'],q0_cpu=q0['cpu'] if q0 else None,q0_ram=q0['ram'] if q0 else None,actual_P_cpu=a['cpu'],actual_P_ram=a['ram'],rho=a['rho'],delay=p['score']['jobs'][k]['delay'],reference_below_cpu=a['cpu']<ref['cpu']-EPS,reference_above_cpu=a['cpu']>ref['cpu']+EPS,reference_below_ram=a['ram']<ref['ram']-EPS,reference_above_ram=a['ram']>ref['ram']+EPS))
    totals=[]
    for nid,n in nodes.items():
        group=[a for a in rows if a['node']==nid];cpu=sum(a['actual_P_cpu'] for a in group);ram=sum(a['actual_P_ram'] for a in group);gpu=sum(a['gpu'] for a in group);assert cpu<=n['cpu']+1e-7 and ram<=n['ram']+1e-7 and gpu<=n['gpus'];totals.append(dict(node=nid,cpu=cpu,ram=ram,gpu=gpu,cpu_capacity=n['cpu'],ram_capacity=n['ram'],gpu_capacity=n['gpus'],below_and_above_cpu=any(x['reference_below_cpu'] for x in group) and any(x['reference_above_cpu'] for x in group),below_and_above_ram=any(x['reference_below_ram'] for x in group) and any(x['reference_above_ram'] for x in group)))
    table(out/f'{name}_resources.csv',rows);table(out/f'{name}_capacity.csv',totals);dump(out/f'{name}_record.json',r)
    return dict(name=name,round=r['round'],actual_winner=s['selected'],P_candidate_is_actual=s['selected']=='P',deltaPhi=p['score']['phi']-s['G_score']['phi'],deltaR=sum(a['rho'] for a in p['allocations'].values())-sum(a['rho'] for a in s['G_allocations'].values()),has_CPU_below_and_above=any(x['below_and_above_cpu'] for x in totals),has_RAM_below_and_above=any(x['below_and_above_ram'] for x in totals),resources=(out/f'{name}_resources.csv').relative_to(ROOT).as_posix(),capacity=(out/f'{name}_capacity.csv').relative_to(ROOT).as_posix(),record=(out/f'{name}_record.json').relative_to(ROOT).as_posix())
def main():
    ap=argparse.ArgumentParser();ap.add_argument('--manifest',default='configs/experiment_manifest_copack_r8.json');ap.add_argument('--budgeted',action='store_true');args=ap.parse_args();began=time.monotonic()
    if args.budgeted:
        from budget_copack_r8 import assert_window
        assert_window()
    m=load(ROOT/args.manifest);matrix=load(RUN/'matrix_ledger.json')['cells'];out=RUN/'analysis';out.mkdir(parents=True,exist_ok=True);rows=[];mechanisms=[];cases=[];paircases=[];summaries={};validnew={};comparisons=[]
    for scenario in dict.fromkeys(s for s,_ in ORDER):
        for method in ('CAPRA-Direct-G','SIA-SMART-P','CAPRA-FK','CAPRA'):
            path=RUN/'historical_reuse'/scenario/method;q=load(path/'reuse_eligibility.json');s=load(path/'recomputed_summary.json') if q['state']=='ELIGIBLE' else {};display='CAPRA-FKR' if method=='CAPRA' else method
            row=dict(scenario=scenario,method=display,result_origin=q['result_origin'],qualification=q['state'],completed=s.get('completed_count'),audit=s.get('audit_status'),source_delivery_commit=q.get('source_delivery_commit'),source_execution_head=q.get('source_execution_head'),source_directory=q.get('source_directory'),reason=q.get('reason'))
            for k in ('mean_jct','median_jct','p95_jct','p99_jct','makespan','total_waiting','total_training','total_recovery'):row[k]=s.get(k)
            rows.append(row)
            if q['state']=='ELIGIBLE':summaries[scenario,display]=s
    for c in matrix:
        valid=c['execution_status']=='COMPLETE' and c['audit_status']=='PASS';d=ROOT/c['output'] if c.get('output') else None;s=load(d/'summary.json') if d and (d/'summary.json').exists() else {}
        row=dict(scenario=c['scenario'],method=c['method'],result_origin='NEW_EXECUTION_R8',qualification='VALID' if valid else 'NOT_VALID_FULL_PERFORMANCE',completed=c.get('completed_count',0),submitted=c.get('submitted_count',0),arrived=c.get('arrived_count',0),censored=80-c.get('completed_count',0),audit=c['audit_status'],execution_status=c['execution_status'],source_delivery_commit=None,source_execution_head=m['actual_execution_head'],source_directory=c.get('output'),reason=c['reason'])
        for k in ('mean_jct','median_jct','p95_jct','p99_jct','makespan','total_waiting','total_training','total_recovery'):row[k]=s.get(k) if valid else None
        rows.append(row)
        if valid:summaries[c['scenario'],c['method']]=s;validnew[c['scenario'],c['method']]=d
        if d and (d/'events.jsonl.gz').exists() and (d/'start.json').exists():
            try:
                mech,rr,ca,cb=mechanism(d);mech.update(index=c['index'],scenario=c['scenario'],method=c['method'],audit_status=c['audit_status'],mechanism_evidence_qualified=valid);mechanisms.append(mech);table(out/f'round_metrics_{c["index"]:02d}.csv',rr)
                if c['method']=='CAPRA-CoPack':
                    for label,case in (('max_deltaPhi',ca),('raw_gain_rejected',cb)):
                        cases.append(resource_case(out/f'cases/{c["scenario"]}',label,case[1],load(d/'start.json')) if case else dict(scenario=c['scenario'],case=label,state='NONE'))
            except (EOFError,gzip.BadGzipFile,json.JSONDecodeError) as e:mechanisms.append(dict(index=c['index'],raw_prefix_state='UNREADABLE_INCOMPLETE_STREAM',reason=repr(e)))
    assert len(rows)==24
    for scenario in dict.fromkeys(s for s,_ in ORDER):
        for method in METHODS:
            for baseline in ('CAPRA-Direct-G','CAPRA-FK','CAPRA-FKR','SIA-SMART-P','CAPRA-CoPack-Shape'):
                if baseline==method:continue
                a=summaries.get((scenario,method));b=summaries.get((scenario,baseline));comparisons.append(dict(scenario=scenario,method=method,baseline=baseline,mean_JCT_improvement_percent=100*(b['mean_jct']-a['mean_jct'])/b['mean_jct'] if a and b else None,p95_improvement_percent=100*(b['p95_jct']-a['p95_jct'])/b['p95_jct'] if a and b else None,state='VALID' if a and b else 'INSUFFICIENT_VALID_EVIDENCE'))
        ds=[validnew.get((scenario,method)) for method in METHODS]
        if all(ds):
            jobs=[{r['job']:r for r in csv.DictReader((d/'per_job.csv').open(encoding='utf8',newline=''))} for d in ds];delta={k:float(jobs[1][k]['jct'])-float(v['jct']) for k,v in jobs[0].items()};ordered=sorted(delta,key=lambda k:(-delta[k],k));chosen=[('most_favorable',ordered[0]),('most_unfavorable',min(delta,key=lambda k:(delta[k],k)))];ids={k for _,k in chosen};traj=[]
            for method,d in zip(METHODS,ds):
                for r in records(d):
                    for e in r['executions']:
                        if e['job'] in ids:traj.append(dict(method=method,round=r['round'],job=e['job'],start=e['start'],end=e['end'],waiting=e['waiting'],training=e['training'],recovery=e['recovery'],progress_before=e['progress_before'],progress_after=e['progress_after'],completion=e['completion_time'],allocation=json.dumps(e['allocation'],sort_keys=True)))
            table(out/f'job_trajectories_{scenario}.csv',traj)
            for label,k in chosen:paircases.append(dict(scenario=scenario,case=label,job=k,CoPack_JCT=float(jobs[0][k]['jct']),Shape_JCT=float(jobs[1][k]['jct']),Shape_minus_CoPack=delta[k],trajectory=f'runs/copack_r8/analysis/job_trajectories_{scenario}.csv'))
    table(out/'main_results.csv',rows);table(out/'comparisons.csv',comparisons);table(out/'job_case_selection.csv',paircases);dump(out/'mechanisms.json',mechanisms);dump(out/'resource_cases_index.json',cases)
    # Figures use qualified complete results only. Missing data stay explicitly blank.
    import matplotlib;matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    import numpy as np
    plt.rcParams.update({'font.family':'DejaVu Sans','font.size':9,'svg.fonttype':'none'})
    scenarios=list(dict.fromkeys(s for s,_ in ORDER));figdir=RUN/'figures';figdir.mkdir(exist_ok=True)
    for name,kind in (('mean_jct','jct'),('improvement_vs_G','improvement'),('decision_overhead','wall')):
        fig,ax=plt.subplots(figsize=(10,4.6));x=np.arange(4);methods=('CAPRA-Direct-G',*METHODS) if kind=='jct' else METHODS
        for i,method in enumerate(methods):
            ys=[]
            for scenario in scenarios:
                s=summaries.get((scenario,method));b=summaries.get((scenario,'CAPRA-Direct-G'))
                if kind=='jct':v=s.get('mean_jct') if s else None
                elif kind=='improvement':v=100*(b['mean_jct']-s['mean_jct'])/b['mean_jct'] if s and b else None
                else:q=next((z for z in mechanisms if z.get('scenario')==scenario and z.get('method')==method and z.get('mechanism_evidence_qualified')),None);v=q['timing']['decision']['p95'] if q else None
                ys.append(float('nan') if v is None else v)
            ax.bar(x+(i-(len(methods)-1)/2)*.24,ys,width=.23,label=method)
        ax.set_xticks(x,['S7 Original','S7 CM','S8 Original','S8 CM']);ax.set_ylabel('Mean JCT (s)' if kind=='jct' else 'JCT reduction vs G (%)' if kind=='improvement' else 'Full decision P95 (s)');ax.axhline(0,color='black',lw=.5);ax.legend(fontsize=8);ax.grid(axis='y',alpha=.2);ax.set_axisbelow(True);fig.tight_layout()
        for ext in ('png','svg'):fig.savefig(figdir/f'{name}.{ext}',dpi=160)
        plt.close(fig)
    b=load(RUN/'budget_ledger.json');prep=load(RUN/'preparation_clock.json');newrows=[r for r in rows if r['result_origin']=='NEW_EXECUTION_R8'];valid=sum(r['qualification']=='VALID' for r in newrows);wall=time.monotonic()-b['start_monotonic'];prepseconds=b['start_epoch']-prep['first_recorded_code_creation_epoch'];summary=dict(valid_new_cells=valid,expected=8,eligible_history=sum(r['qualification']=='ELIGIBLE' for r in rows),preparation_recorded_seconds=prepseconds,execution_elapsed_seconds=wall,execution_remaining_seconds=max(0,b['deadline_monotonic']-time.monotonic()),source_execution_head=m['actual_execution_head'],report_build_seconds=time.monotonic()-began)
    dump(out/'analysis_receipt.json',summary)
    text='# CAPRA-CoPack R8：结果与独立证据\n\n'
    text+=f'本轮有效新格 {valid}/8，历史合格 {summary["eligible_history"]}/16。表中空值表示没有符合80/80及完整独立审计标准的总体证据。完整分组采用固定256池、top4精评、P新增请求<=24、<=64组合；完整G、一次GPU及一次commit保持。\n\n'
    text+='## 八格完成状态\n\n'+md(newrows,['scenario','method','completed','arrived','censored','audit','execution_status','mean_jct','p95_jct','reason'])+'\n'
    text+='## 含历史对照的主表\n\n'+md(rows,['scenario','method','result_origin','qualification','completed','mean_jct','median_jct','p95_jct','p99_jct','makespan'])+'\n'
    text+='## 平均JCT改进，正值为降低\n\n'+md(comparisons,['scenario','method','baseline','mean_JCT_improvement_percent','p95_improvement_percent','state'])+'\n'
    text+='## 构造、选择与开销\n\n'+md([dict(scenario=z.get('scenario'),method=z.get('method'),P_COMPLETE=z.get('P_complete'),P_selected=z.get('P_selected'),rounds=z.get('rounds'),max_P_requests=z.get('P_max_requests'),max_combinations=z.get('max_combinations'),pure_node_migrations=z.get('pure_node_migrations'),placement_over5=z.get('placement_over5_count'),decision_P95=z.get('timing',{}).get('decision',{}).get('p95'),P_P95=z.get('timing',{}).get('P',{}).get('p95')) for z in mechanisms],['scenario','method','P_COMPLETE','P_selected','rounds','max_P_requests','max_combinations','pure_node_migrations','placement_over5','decision_P95','P_P95'])+'\n'
    text+='每格的全部P状态、G内部winner、请求/冷调用/命中、池覆盖/截断和完整decision median/P95/P99/max在 analysis/mechanisms.json；逐轮评分恒等式及新恢复费用差在 round_metrics_*.csv。L=sumrho-Phi是180秒评分窗口内的损失量，不是实际恢复秒。GPU/G/P/commit与必要快照开销分开；proxy/exact为P内嵌，不能重复相加。所有实际5秒超限及P失败位置保留原日志；协作预算不保证硬实时。\n\n'
    text+='## 固定机制案例和正反轨迹\n\n'+md(cases,['name','round','actual_winner','P_candidate_is_actual','deltaPhi','deltaR','has_CPU_below_and_above','has_RAM_below_and_above','resources'])+'\n'+md(paircases,['scenario','case','job','CoPack_JCT','Shape_JCT','Shape_minus_CoPack','trajectory'])+'\n'
    text+='资源案例表是明确标识的P候选，只有P胜出才是实际提交。逐作业列出GPU、参考CPU/RAM、联合q0、精评CPU/RAM/rho及真实delay，节点总表核对容量。参考以下和以上使用可支持资源互补机会，不把CPU归属解释为可追踪捐赠，不把条件CPU/RAM增益相加。top4候选及精评变化保留逐轮P.types.ranked/exact。未出现的固定案例为NONE，不增加离线搜索。\n\n'
    text+='## 结论边界与下一步\n\n'
    for scenario in scenarios:
        cp=summaries.get((scenario,METHODS[0]));sh=summaries.get((scenario,METHODS[1]));g=summaries.get((scenario,'CAPRA-Direct-G'))
        if not(cp and sh and g):sentence='证据不足，不能判断画像预筛或整体JCT收益。'
        else:
            a=100*(g['mean_jct']-cp['mean_jct'])/g['mean_jct'];z=100*(sh['mean_jct']-cp['mean_jct'])/sh['mean_jct']
            sentence=f'CoPack相对G {a:+.3f}%，相对Shape {z:+.3f}%。'
            if cp['mean_jct']>=g['mean_jct'] and sh['mean_jct']>=g['mean_jct']:sentence+='本场景未证明完整分组的额外JCT收益。'
            elif abs(z)<.1:sentence+='两个预筛接近，画像排序的额外价值尚未证明。'
            elif z>0:sentence+='可作为画像预筛有作用的回归线索，需结合配额与迁移账本。'
            else:sentence+='画像预筛相对Shape退化，不能宣称画像排序更好。'
        text+=f'- {scenario}：{sentence}\n'
    text+='\n应先依据两个小枚举和固定三状态区分：池截断/粗链/top4遗漏、原分配器兑现、恢复代价抵消，或当前状态缺少机会。瞬时Phi提升不保证后续JCT；P因时间未完成时应检查阶段开销，不能说场景无机会。本轮不调参数或扩场景。\n\n这些场景用于开发，本轮是80作业、单种子原场景回归，CM是构造响应画像。不能推断真实机器、大规模扩展性、统计显著性或可发表性。历史墙钟仅作注明环境的参考。原始sumrho和评分变化只是机制证据，完整训练账本和JCT才检验闭环结果。\n\n'
    text+=f'## 时间与版本\n\n可计量代码准备 {prepseconds:.1f} 秒（从第一份R8准备脚本文件创建计起；更早静态阅读未完整计时）。报告生成时绝对执行窗口已用 {wall:.1f}/5400 秒。最终实际用量见budget_ledger.json和交付封存回执；不重置起点。\n\n实际执行源码HEAD：{m["actual_execution_head"]}。R7交付基线：{BASE}；历史R7执行d32239aa088727bfa75232322e24859fcc152679。代码快照和输入哈希见冻结manifest。旧版本保持，未推送。\n\n复现使用 docs/CAPRA_COPACK_R8_DESIGN.md 的命令；已有结果不覆盖，重跑需新授权输出与新预算。本轮源码/manifest冻结修订、验证命令、八格Owned生命周期、原始stdout/events、独立审计与退出原因均可从总入口定位。\n'
    (ROOT/'docs/CAPRA_COPACK_R8_RESULTS.md').write_bytes(text.encode('utf8'))
    entry='# CAPRA-CoPack R8 总入口\n\n资源互补感知完整分组放置；保留完整G。\n\n- 设计：docs/CAPRA_COPACK_R8_DESIGN.md\n- 中文结果：docs/CAPRA_COPACK_R8_RESULTS.md\n- 方法入口：src/capra/placement_copack_r8.py；完整分组：pool_copack_r8.py；联合代理：proxy_copack_r8.py\n- 单次GPU/commit：src/capra/runtime_copack_r8.py\n- 独立审计：audit_selection_copack_r8.py、audit_pool_copack_r8.py、audit_proxy_copack_r8.py、audit_copack_r8.py\n- 验证与固定诊断：manifest.validation_output/artifacts（历次修复凭证同时保留）\n- 冻结：configs/experiment_manifest_copack_r8.json；runs/copack_r8/source_snapshot.zip\n- 八格状态：runs/copack_r8/matrix_ledger.json\n- 原始执行：runs/copack_r8/CAPRA_V2_COPACK_R8/<场景>/<方法>/attempt01\n- 主表/改进/机制/案例：runs/copack_r8/analysis/\n- 历史资格：runs/copack_r8/historical_reuse/eligibility_index.json\n- 时间与进程：runs/copack_r8/budget_ledger.json；control/与development/的process.json\n- 图：runs/copack_r8/figures/*.png和*.svg\n- 交付核验：runs/copack_r8/latest_verification_receipt.json；final_verification.json\n\n原README及历史均保留。默认本地交付，不自动推送。手工推送精确命令：`git -C "D:/科研启航/CAPRA-copack-r8" push origin capra/copack-r8`。最终本地交付提交SHA见commit及单独交付回执，不写入自身哈希。\n'
    (ROOT/'CAPRA_COPACK_R8_START_HERE.md').write_bytes(entry.encode('utf8'));print(json.dumps(dict(event='R8_REPORT_BUILT',**summary)),flush=True)
if __name__=='__main__':main()
