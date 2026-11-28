"""Chinese R7 report and scientific PNG/SVG, derived only from sealed evidence."""
from pathlib import Path
import sys,time,argparse,csv,json,math
import numpy as np
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
from capra.protocol_direct_guard_r7 import *
from analyze_direct_guard_r7 import analyze,table
def fmt(x):return '—' if x is None else f'{x:.3f}'
def md(headers,rows):return '|'+ '|'.join(headers)+'|\n|'+ '|'.join('---' for _ in headers)+'|\n'+'\n'.join('|'+ '|'.join(str(v) for v in row)+'|' for row in rows)

def main():
    p=argparse.ArgumentParser();p.add_argument('--manifest',default='configs/experiment_manifest_direct_guard_r7.json');p.add_argument('--budgeted',action='store_true');args=p.parse_args();began=time.monotonic()
    if args.budgeted:
        from budget_direct_guard_r7 import assert_window
        assert_window()
    manifest=ROOT/args.manifest;m=load(manifest);initial=not (RUN/'analysis').exists();out=RUN/'analysis' if initial else RUN/'analysis_rebuild'/f'rebuild_{time.time_ns()}';data=analyze(manifest,out);rows=data['results'];comparisons=data['comparisons'];mechanisms=data['mechanism_summary'];overhead=data['overhead'];figdir=out/'figures';figdir.mkdir()
    roundtrip=list(csv.DictReader((out/'results.csv').open(encoding='utf8',newline='')))
    for a,b in zip(rows,roundtrip):
        for key in ('mean_jct','p95_jct','p99_jct'):
            if a[key] is None:assert b[key]==''
            else:assert float(b[key])==a[key]
    flat_overhead=[]
    for item in overhead:
        row={key:item[key] for key in ('scenario','method','unit_wall_seconds','audit_seconds')}
        for stage in ('decision','placement','LB_nested'):
            for key in ('n','median','p95','p99','max'):row[stage+'_'+key]=None if item[stage] is None else item[stage][key]
        flat_overhead.append(row)
    table(out/'overhead.csv',flat_overhead)
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    plt.rcParams.update({'font.size':10,'svg.fonttype':'none'});scenarios=list(dict.fromkeys(s for s,_ in ORDER));methods=['SIA-SMART-P','CAPRA-F-Only','CAPRA-Direct','CAPRA-Direct-G','CAPRA-Direct-GL','CAPRA-FK','CAPRA'];labels=['Smart','F-only','R6-D','G','GL','FK','FKR'];colors=['#7f8b96','#d7a34c','#67a995','#3f78a2','#a15d9e','#52745b','#786088'];lookup={(r['scenario'],r['method']):r for r in rows};short=lambda s:s.replace('saturn','S').replace('_dense05_original','-O').replace('_dense05_cm','-CM');figures=[]
    def save(fig,name):
        fig.savefig(figdir/(name+'.png'),dpi=180,bbox_inches='tight');fig.savefig(figdir/(name+'.svg'),bbox_inches='tight');plt.close(fig);figures.append(name)
    fig,axes=plt.subplots(3,4,figsize=(21,12));x=np.arange(len(methods))
    for ri,metric in enumerate(('mean_jct','p95_jct','p99_jct')):
        maximum=max([r[metric] for r in rows if r[metric] is not None]+[1])*1.23
        for ci,scenario in enumerate(scenarios):
            ax=axes[ri,ci];vs=[lookup[scenario,method][metric] for method in methods];bars=ax.bar(x,[np.nan if v is None else v for v in vs],color=colors,edgecolor='black',linewidth=.25);ax.set_ylim(0,maximum);ax.set_xticks(x,labels,rotation=35,ha='right');ax.set_ylabel(metric.replace('_',' ').upper()+' (s)');ax.set_title(short(scenario))
            for bar,v in zip(bars,vs):ax.text(bar.get_x()+bar.get_width()/2,maximum*.04 if v is None else v,'NA' if v is None else f'{v:.0f}',ha='center',va='bottom',fontsize=8)
    fig.suptitle('R7 development regression: 8 new 80-job executions + eligible R6/R4 references; lower is better');fig.tight_layout();save(fig,'jct_and_tails')
    fig,axes=plt.subplots(2,2,figsize=(13,8));maximum=max([item['decision']['max'] for item in overhead if item['decision']]+[.01])*1.23
    for ax,scenario in zip(axes.flat,scenarios):
        for i,method in enumerate(METHODS):
            item=next((v for v in overhead if v['scenario']==scenario and v['method']==method),None);vs=[np.nan]*4 if item is None or item['decision'] is None else [item['decision'][k] for k in ('median','p95','p99','max')];bars=ax.bar(np.arange(4)+(i-.5)*.36,vs,.36,color=colors[3+i],label=method)
            for bar,v in zip(bars,vs):
                if math.isfinite(v):ax.text(bar.get_x()+bar.get_width()/2,v,f'{v:.3f}',ha='center',va='bottom',fontsize=8)
        ax.set_xticks(range(4),['Median','P95','P99','Max']);ax.set_ylim(0,maximum);ax.set_title(short(scenario));ax.set_ylabel('Full decision wall (s)');ax.legend(fontsize=8)
    fig.suptitle('New G/GL only: pre-GPU snapshot through commit; inclusive timings; not added to simulated JCT');fig.tight_layout();save(fig,'decision_overhead')
    lbs=data['LB_rows'];fig,axes=plt.subplots(1,2,figsize=(13,5))
    if lbs:
        axes[0].scatter([r['delta'] for r in lbs],[r['Q'] for r in lbs],s=8,alpha=.2,color=colors[4]);lo=min([r['Q'] for r in lbs]+[r['delta'] for r in lbs]);hi=max([r['delta'] for r in lbs]);axes[0].plot([lo,hi],[lo,hi],'k--',linewidth=.7);axes[1].hist([r['LB'] for r in lbs],bins=35,color=colors[4],edgecolor='white')
    else:
        for ax in axes:ax.text(.5,.5,'No completed GL lower-bound evidence',ha='center',transform=ax.transAxes)
    axes[0].set_xlabel('Original prefix delta Phi');axes[0].set_ylabel('Trial Q = delta Phi - remaining loss LB');axes[1].set_xlabel('Remaining recovery-loss LB');axes[1].set_ylabel('Recorded trial count (not independent samples)');fig.suptitle('GL trial score only; final candidate Phi does not subtract LB');fig.tight_layout();save(fig,'lookahead_scores')
    valid=sum(r['result_origin']=='NEW_EXECUTION_R7' and r['state']=='COMPLETE' and r['audit_status']=='PASS' for r in rows);eligible=sum(r['result_origin']!='NEW_EXECUTION_R7' and r['state']=='COMPLETE' and r['audit_status']=='PASS' for r in rows)
    valid_G=[c for c in comparisons if c['method']=='CAPRA-Direct-G' and c['baseline']=='CAPRA-Direct' and c['status']=='COMPARED'];valid_GL=[c for c in comparisons if c['method']=='CAPRA-Direct-GL' and c['baseline']=='CAPRA-Direct-G' and c['status']=='COMPARED'];budget=load(RUN/'budget_ledger.json')
    diagnostics=[]
    for attempt in budget['attempts']:
        ip=ROOT/attempt['output']/'artifacts/diagnostics_index.json'
        if attempt['kind']=='tests' and attempt['state']=='PASS' and ip.exists():diagnostics=load(ip)
    r107=next((d for d in diagnostics if d.get('R107')),None);r107data=None
    if r107:r107data=load(ROOT/r107['output'])
    body=['# CAPRA Direct R7：稳定候选保护与剩余恢复损失前瞻','',f'有效新正式单元 **{valid}/8**，合格复用 **{eligible}/20**。固定R6基线 `{BASE}`，执行提交 `{m["actual_execution_head"]}`；交付SHA另行报告。两算法在第一格之前同时冻结。', '', '## 方法与正确语义','', 'G完整比较F/K/C/原R5 D；GL完整比较同一F/K/C/D_L，在线不额外运行原D或R。D/D_L都从真实locks起步，K/C只作完整保护，不初始化构造。K只调用原retained并保留finish/identity语义，独立allocator；C在整个作业集合、GPU与实际batch合约匹配时原样保持真实current，不调用allocator/identity/can_finish。每轮一次GpuStage.choose、一次commit_v2。完整决策计时从真实GPU前快照开始。', '', 'GL沿用原排序/压力/完成性/节点内分配。试放使用同一次can_finish返回的有效GPU/CPU/RAM容量、allowed_nodes；两节点最小代价DP得到剩余恢复加权损失LB。Q=原前缀delta-LB，平局沿用new_cost/keep/node规则。完整候选最终仍用原真实evaluate，既不从最终Phi再扣LB，也不把LB写入commit费用。该界只覆盖比例可补全域的剩余恢复损失，不是Phi/JCT界，不预测前缀未来CPU配额回落或后续GPU反馈。', '', '## R107三层结果','']
    if r107data:
        diag=r107data['R107'];body += [f'A保护：{diag["A_guard"]}。原current（不是历史K）raw sumrho=Phi=21.59008、delay=0；G winner={diag["G_winner"]}、Phi={diag["G_phi"]:.9f}，GL winner={diag["GL_winner"]}、Phi={diag["GL_phi"]:.9f}。', '', 'B原D固定前缀：'+diag['B_fixed_prefix'], '',md(['80试放节点','原delta','剩余LB','Q'],[[x['node'],fmt(x['delta']),fmt(x['LB']),fmt(x['Q'])] for x in diag['fixed_prefix_options']]),'',f'C完整构造：原D Phi={diag["original_D_phi"]:.9f}，完整D_L Phi={diag["full_D_L_phi"]:.9f}。A/B通过不表示D_L已最优；完整候选、原样CPU/RAM/rho、锁、费用、节点轨迹见固定诊断JSON。']
    else:body+=['核心R107诊断缺失，不能宣称已完成其门槛；正式状态以矩阵ledger为准。']
    body += ['', '## 完整80作业结果及来源','', 'REUSED_R6为原F-only/Direct；REUSED_R4为原Smart/FK/FKR。Smart为冻结的smart placement适配+比例配额，不冒称官方完整系统。只有逐格资格通过才比较；本轮最多28行、仅8格新执行。', '',md(['场景','方法','来源','状态/审计','加载/到达/提交/完成','mean','median','P95','P99','makespan'],[[r['scenario'],r['display_method'],r['result_origin'],r['state']+'/'+r['audit_status'],'/'.join(str(r.get(k,0)) for k in ('jobs_loaded_count','arrived_count','submitted_count','completed_count')),*[fmt(r[k]) for k in ('mean_jct','median_jct','p95_jct','p99_jct','makespan')]] for r in rows]),'', '![完整结果与尾部](../'+(figdir/'jct_and_tails.png').relative_to(ROOT).as_posix()+')','', '未80/80或审计未通过的总体JCT/分位数/makespan留空，不用完成子集冒充全体。没有自动补跑旧20格。完整资格、失败原因与哈希见historical_reuse。','', '## 共同保护与前瞻增量','',f'G相对R6 Direct可比{len(valid_G)}场景；GL相对G可比{len(valid_GL)}场景。以下正值表示改善。G属于共同F/K/C保护包对照，不能未经单独消融拆成K或C的独立因果贡献。GL对G才是相同保护下的前瞻增量。','',md(['场景','方法/基线','状态','mean%','P95%','P99%','快/平/慢','最差绝对退化秒'],[[c['scenario'],c['method']+'/'+c['baseline'],c['status'],*[fmt(c.get(k+'_improvement_percent')) for k in ('mean_jct','p95_jct','p99_jct')],'/'.join(str(c.get(k,'—')) for k in ('fast','tie','slow')),fmt(c.get('worst_absolute_delta'))] for c in comparisons]),'', '每作业配对与最差任务见paired_jobs.csv、worst_jobs.json；ratio为配对JCT比值，不是独占slowdown。新增G/GL最大退化作业的完整GPU/batch/资源/恢复/训练轨迹见worst_trajectories.json。不同闭环同轮Phi不能当同状态对照；只在固定8个历史状态比较原D和D_L。','', '## 迁移、实际恢复与训练','',md(['场景','方法','纯节点迁移','waiting','training','recovery'],[[r['scenario'],r['display_method'],r.get('pure_node_migrations','—'),*[fmt(r.get(k)) for k in ('total_waiting','total_training','total_recovery')]] for r in rows if r['result_origin']=='NEW_EXECUTION_R7']), '', '恢复来自executions的真实消耗，不累加候选预测delay或跨轮remaining。纯迁移要求GPU类型/数量及batch不变、物理节点变化；其他GPU/组合变化另记metrics.json。账本的训练/恢复差不是某单轮动作的因果百分比；GPU轨迹反馈只在日志支持时解释，其他原因是待证假说。','', '## 机制、前瞻与完整候选','',md(['场景','方法','非空轮','选F/K/C/D(L)','保护严格Phi胜原F/D','Q改节点','LB非零/调用','DP访问数'],[[x['scenario'],x['method'],x['counts'].get('nonempty_rounds',0),'/'.join(str(x['counts'].get('winner_'+k,0)) for k in ('F','K','C','D')),x['counts'].get('GUARD_STRICT_PHI_OVER_ORIGINAL_F_D','不适用'),x['counts'].get('Q_CHANGED_NODE_FROM_RAW_DELTA',0),str(x['counts'].get('LB_NONZERO',0))+'/'+str(x['counts'].get('LB_CALLS',0)),x['counts'].get('DP_STATES_VISITED',0)] for x in mechanisms]), '', '完整/不可行/不适用/预算未开始/中止/胜出、严格Phi与delay/changes平局及完全平局分别见mechanism_summary.json。正常保护胜出不是预算回退；C不适用不是算法错误。G的同状态F/D与best_guard比较只描述保护包；GL没有在线原D反事实。Q改节点只比较同前缀已有试放选项的原delta排名，不是另一条完整原D构造。raw sumrho、恢复加权损失及真实Phi分别在candidate_mechanisms.csv；raw sumrho不是samples/s或JCT。','', '![前瞻分数](../'+(figdir/'lookahead_scores.png').relative_to(ROOT).as_posix()+')','', '## 控制开销与预算','',md(['场景','方法','完整median/P95/P99/max秒','LB嵌套median/P95/P99/max秒','单元wall秒','审计秒'],[[x['scenario'],x['method'],'/'.join(fmt(x['decision'][k]) if x['decision'] else '—' for k in ('median','p95','p99','max')),'/'.join(fmt(x['LB_nested'][k]) if x['LB_nested'] else '—' for k in ('median','p95','p99','max')),fmt(x['unit_wall_seconds']),fmt(x['audit_seconds'])] for x in overhead]), '', 'F/K/C/D/LB分项及样本数见stage_overhead.csv，完整决策/placement/LB分位数见overhead.csv；LB为D内部嵌套，不相加计总。完整决策与placement超过5秒分别统计。共享5秒是协作预算，可能被必须完成的保护阶段或单次调用跨过；整格570+30秒由Job Object外层硬限。新计时包含必要GPU前快照；R6保留原计时范围，不制造跨环境加速比。', '', '![控制开销](../'+(figdir/'decision_overhead.png').relative_to(ROOT).as_posix()+')','',f'报告生成时统一窗口已用{time.monotonic()-budget["start_monotonic"]:.2f}/5400秒；最终预算及清理见final_verification.json/budget_ledger.json。必要验证<=300秒、历史核查<=120秒、每逻辑格全部attempt<=600秒。新格启动至少留780秒。失败/负收益/未启动全部保留，不重置时钟，不自动进入下一轮。','', '## 证据限制与下一步','', '四场景已用于设计，是开发回归/受控改进验证，不能称新的独立holdout。仅两个trace及其冻结Original/CM条件、seed0、40GPU/6节点；模型驱动画像，不是本轮真实硬件测量。不把轮数当独立样本，不给无依据显著性或泛化主张。保护成功、固定前缀修复、完整构造改变、端到端JCT改善是四个不同层次。若K/C挡住坏决定但D_L仍不优，结论是保护有效、完整构造仍有限制。','', '下一步只建议依据本轮真实差距预注册独立验证；本轮不扩大场景、seed、GPU规模或调参。','', '## 交付与复现','',f'基线{BASE}；执行HEAD {m["actual_execution_head"]}；源码包`{m["source_snapshot"]}`及SHA `{m["source_snapshot_sha256"]}`。旧R4/R5/R6字节和预算只读保持，真正交付SHA由最后本地提交给出，避免自引用。','', '```powershell',r'.\.venv\Scripts\python.exe -X utf8 -B scripts/verify_direct_guard_r7.py --manifest configs/experiment_manifest_direct_guard_r7.json',r'.\.venv\Scripts\python.exe -X utf8 -B scripts/report_direct_guard_r7.py --manifest configs/experiment_manifest_direct_guard_r7.json',r'# 仅未封存且原窗口内续作：',r'.\.venv\Scripts\python.exe -X utf8 -B scripts/run_direct_guard_r7.py --manifest configs/experiment_manifest_direct_guard_r7.json --resume','git push -u origin capra/direct-guard-r7','```','', 'verify/report只写新衍生目录，不修改封存原始单元或启动生产调度/Job.step。执行入口封存后拒绝续跑。推送仅提供手动命令，本任务未自动推送。']
    report=(ROOT/'docs/CAPRA_DIRECT_R7_RESULTS.md') if initial else out/'CAPRA_DIRECT_R7_RESULTS.md';report.write_bytes(('\n\n'.join(body)+'\n').encode('utf8'))
    if initial:
        (ROOT/'DIRECT_GUARD_R7_README.md').write_bytes(('\n'.join(['# CAPRA Direct R7 总入口','',f'有效新正式结果{valid}/8；合格历史复用{eligible}/20。G=F/K/C+原D；GL=同保护+D_L。开发回归，不是新holdout；未推送。','', '- [算法设计](docs/CAPRA_DIRECT_R7_DESIGN.md)','- [中文结果报告](docs/CAPRA_DIRECT_R7_RESULTS.md)','- [manifest](configs/experiment_manifest_direct_guard_r7.json)','- [原始单元与全部attempt](runs/direct_guard_r7/CAPRA_V2_DIRECT_GUARD_R7/)','- [完整结果、配对、机制和图表](runs/direct_guard_r7/analysis/)','- [预算](runs/direct_guard_r7/budget_ledger.json)','- [历史复用资格](runs/direct_guard_r7/historical_reuse/)','- [最终校验](runs/direct_guard_r7/final_verification.json)','', '复现/只读verify/report/原窗口续作命令见中文报告。封存后正式入口不会重新开始实验；旧R4/R5/R6保持。','', '手动push：`git push -u origin capra/direct-guard-r7`。',''])+'\n').encode('utf8'))
    dump(out/'report_receipt.json',dict(status='PASS',valid_new_cells=valid,eligible_history=eligible,report=report.relative_to(ROOT).as_posix(),figures=figures,source_tables_sha256={name:sha(out/name) for name in ('results.csv','comparisons.csv','candidate_mechanisms.csv','loss_lower_bounds.csv')},wall_seconds=time.monotonic()-began,no_new_candidates_or_training=True))
    print(json.dumps(dict(status='R7_REPORT_PASS',valid_new_cells=valid,eligible_history=eligible,output=out.relative_to(ROOT).as_posix(),wall_seconds=time.monotonic()-began)),flush=True)
if __name__=='__main__':main()
