"""Evidence-bound final interpretation, after all attempted cells close; no optimizer."""
from pathlib import Path
import json,csv,math,time,shutil
from collections import Counter,defaultdict
R=Path('D:/科研启航/CAPRA-copack-evaluation-r9');RUN=R/'runs/copack_eval_r9_phase1';A=RUN/'analysis'
def load(p):return json.loads(p.read_text('utf8'))
def rows(p):
    with p.open(encoding='utf8',newline='') as f:return list(csv.DictReader(f))
def table(rs,fields):
    return '| '+' | '.join(fields)+' |\n| '+' | '.join('---' for _ in fields)+' |\n'+''.join('| '+' | '.join(str(q.get(k,'')) for k in fields)+' |\n' for q in rs)
def main():
    began=time.monotonic();m=load(R/'configs/experiment_manifest_copack_eval_r9_phase1.json');cells=load(RUN/'matrix_ledger.json')['cells'];b=load(RUN/'budget_ledger.json');assert not any(q['state']=='RUNNING' for q in b['attempts']);assert Counter(q['status'] for q in cells)==Counter(COMPLETE_PASS=23,IMPLEMENTATION_ERROR=1);assert len(cells[11]['attempts'])==1
    comparisons=rows(A/'comparisons_vs_sia.csv');aux=rows(A/'aux_comparisons.csv');good=[q for q in comparisons if q['pair_status']=='COMPLETE_PASS'];stats=load(A/'aggregate_statistics.json');mechs=load(A/'mechanisms.json');copack=[q for q in mechs if q['method']=='CAPRA-CoPack'];status=Counter();pwin=0;nonempty=0
    for q in copack:
        pwin+=q['counts']['P_wins'];nonempty+=q['counts']['nonempty_rounds']
        for k,v in q['counts'].items():
            if k.startswith('P_') and k not in ('P_wins','P_requests','P_combinations','P_max_requests','P_max_combinations'):status[k]+=v
    costs=defaultdict(Counter);training_aux=[]
    for c in cells:
        if c['status']!='COMPLETE_PASS':continue
        s=load(R/c['output']/'summary.json')
        if c['instance'] in {q['instance'] for q in good} and c['method'] in ('SIA-SMART-P','CAPRA-CoPack'):
            for k in ('total_waiting','total_training','total_recovery'):costs[c['method']][k]+=s[k]
        if c['method']=='CAPRA-CoPack':training_aux.append(dict(instance=c['instance'],**s['training_auxiliary_metrics']))
    pj=rows(A/'per_job_comparisons.csv');apps=defaultdict(list)
    for q in pj:apps[q['application']].append(q)
    appstats=[dict(application=k,n=len(qs),Sia_mean_JCT=round(sum(float(q['Sia_JCT']) for q in qs)/len(qs),4),CoPack_mean_JCT=round(sum(float(q['CoPack_JCT']) for q in qs)/len(qs),4),mean_delta_seconds=round(sum(float(q['delta_JCT']) for q in qs)/len(qs),4)) for k,qs in apps.items()]
    tails={metric:sum(float(q['CoPack_'+metric])>float(q['Sia_'+metric])+1e-7 for q in good) for metric in ('p95_jct','p99_jct')};conditional=100*(1-1/stats['conditional_completed_subset_geometric_speedup']);maxdecision=max(q['timing']['decision_seconds']['max'] for q in copack);p95=[q['timing']['decision_seconds']['p95'] for q in copack];active=rows(A/'actual_active_selected_summary.csv');active=[q for q in active if q['method']=='CAPRA-CoPack'];mixed=sum(int(q['selected_mixed_application_rounds']) for q in active);nonemptytype=sum(int(q['selected_nonempty_rounds']) for q in active)
    evidence=dict(status='PASS',valid_cells=23,failed_cells=1,not_started=0,valid_main_pairs=9,expected_main_pairs=10,valid_main_jobs_per_method=len(pj),all_ten_aggregate_available=False,conditional_nine_reduction_pct=conditional,P_wins=pwin,nonempty_CoPack_rounds=nonempty,P_win_fraction=pwin/nonempty,P_status_counts=dict(status),tail_regression_counts=tails,paired_nine_cost_totals={k:dict(v) for k,v in costs.items()},training_auxiliary_metrics_by_CoPack_cell=training_aux,max_complete_decision_seconds=maxdecision,max_complete_decision_fraction_of_60s=maxdecision/60,max_selected_per_type=max(int(q['selected_max']) for q in active),mixed_application_type_rounds=mixed,nonempty_selected_type_rounds=nonemptytype,note='Mixed applications alone do not demonstrate response complementarity. Conditional component metrics remain model based.',no_new_optimizer_or_simulation=True)
    (A/'interpretation_evidence.json').write_text(json.dumps(evidence,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    text=f'''# R9 首批结果：证据解释与交付说明

本批为**部分完成：23/24 格完整通过独立审计，1 格失败，0 格未启动**。主配对9/10，四个AUX三方对照全部完整。所有24格至少首次尝试过；不能称24格全部通过。失败P3/SIA-SMART-P在原子替换进度文件时发生Windows WinError5，完成15/75、到达17；总体JCT与分位数置空，未使用已完成15个作业的均值代替总体。前缀核验命令成功也不把失败格变成PASS。原始故障、失败的初次I/O验证、第二次成功验证和先前部分报告均保留。

9个有效配对的改善范围4.4783%–12.9667%，9胜0平0负。**仅对这9个已完成配对**，实例等权几何加速比{stats['conditional_completed_subset_geometric_speedup']:.6f}，对应JCT降低{conditional:.4f}%。这不是预定十实例的完整结果；计划十实例汇总和bootstrap均为null。newtrace六对全部齐全，几何口径降低{stats['families']['newtrace']['reduction_pct']:.4f}%；Philly只有3/4对，其条件性降低{stats['families']['philly']['reduction_pct']:.4f}%。不把作业数当独立实验重复。

## AUX说明与机制边界

'''+table([{k:(round(float(v),4) if k!='instance' else v) for k,v in q.items() if k in ('instance','Sia_mean_JCT','AUX_mean_JCT','CoPack_mean_JCT','Sia_to_AUX_improvement_pct','AUX_to_CoPack_improvement_pct')} for q in aux],['instance','Sia_mean_JCT','AUX_mean_JCT','CoPack_mean_JCT','Sia_to_AUX_improvement_pct','AUX_to_CoPack_improvement_pct'])+f'''
四例显示节点内CPU/RAM分配本身已有收益；CoPack相对AUX的附加收益为0.6887%–4.6119%，N2上很小。CoPack保留fast GPU stage，AUX保留smart stage，闭环训练和未来GPU决策会分叉；该差值是系统间净差异，不能精确归为新增分组P的因果贡献，更不能推广到其余六例。

十个CoPack格共{nonempty}个非空轮，外层新增分组P胜出{pwin}轮（{100*pwin/nonempty:.4f}%），其余非空轮{nonempty-pwin}轮保留G。P状态为{dict(status)}；全部31次P胜出都是同状态主评分Phi提高，不是全程JCT不退化的证明。没有P不支持、预算回退或构造异常；单轮新增exact requests最高{max(q['counts']['P_max_requests'] for q in copack)}、组合最高{max(q['counts']['P_max_combinations'] for q in copack)}，未因结果调预算或候选池。**本轮证明完整系统有改善，尚不足以证明分组P是主要收益来源。**

资源持有/选择的逐轮实际成员和应用组成见actual_active_selected_by_gpu_type.csv，候选兼容队列另见原composition文件，二者不能混淆。CoPack本轮每类型最多实际选中{max(int(q['selected_max']) for q in active)}作业；{mixed}/{nonemptytype}个非空GPU类型轮包含至少两类应用。混合应用不自动等于CPU/RAM互补机会，且当前压力远低于所有支持范围的上限。

## CPU与主机RAM分别能证明什么

固定Original画像下，日志中CIFAR10经常得到高于比例值的CPU，BERT的CPU和主机RAM配额常低于比例值，DeepSpeech2保持比例配额。条件性响应分解显示CPU项正收益；**所有10个CoPack格的RAM_positive_training_seconds均为0**，RAM条件响应增量最多浮点舍入量级。本轮不支持“独立RAM敏感性优化已经有效”的结论。RAM配额仍进入容量约束，但不能把配额变化当作RAM产生了加速。

9个有效主配对中共714个不同作业；以下是模型分组的描述统计，既不是新增独立实验，也不把各作业合并来提高置信度：

'''+table(appstats,['application','n','Sia_mean_JCT','CoPack_mean_JCT','mean_delta_seconds'])+f'''
收益主要集中于CIFAR10；BERT平均稍退化，DeepSpeech2个体差异较大。Original是公开CPU/RAM模板向应用的映射和模型假设，非本次硬件测量。本次没有调画像、添加ImageNet、用CM画像或挑有利trace；三类实际应用，ImageNet=0。输入是过滤派生且保留原提交时间/名称的固定负载；只能称算法冻结后的新增评估负载，不称严格holdout或独立生产集群观测。

## 尾部、恢复与个体损害

9对中P95有{tails['p95_jct']}对退化，P99有{tails['p99_jct']}对退化；平均JCT改善并不意味着尾部稳定改善。N2 P95 3121.2841→3269.6866秒；N6 P99 3023.7842→3226.7547秒。75–80个作业的P99受最慢少数作业支配。

按预定规则，每个有效配对只分析差值最大和最小各一个作业，全部轨迹来自既有日志。N2/deepspeech2-44退化最大：2829.3367→3996.3367秒，增加1167秒（约41.25%）；分解为训练+1242秒、恢复−75秒、等待0。原日志显示Sia主要在rtx/8GPU训练1927秒，CoPack额外在aws/4GPU训练2495秒，两者该作业rho均为1，体现闭环GPU路径变化，不能说CPU优化保证每个作业加速。N1/bert-121增加477秒，其中恢复+360秒、训练+117秒，约49.41%相对退化。

在相同9对/714作业范围，Sia与CoPack总训练分别666949/614574作业秒，总实际恢复158185/147760作业秒，等待22016.0492/21836.0492作业秒。实际恢复总量降低10425秒，但个体仍会增加；以上是作业秒求和，不是集群makespan，不与嵌套计时重复相加，也不是候选预测delay求和。

## 开销、正确性与版本

CoPack各格完整决策P95为{min(p95):.6f}–{max(p95):.6f}秒，最大单次{maxdecision:.6f}秒（60秒周期的{100*maxdecision/60:.4f}%）。没有完整决策超过5秒；原5秒为协作预算，不是硬实时保证。GPU阶段、后续放置、内部proxy/exact和commit另见timing.csv，不将嵌套分项重复相加。墙钟不计入模拟JCT。当前配额占用是模拟资源分配，非硬件CPU/SM利用率；sumrho非samples/s。

固定R8算法起点513f17245cb94c1a1c7cf7cdda264588606a2f51；原冻结worker执行源码f283858fb775bf836b3383870c4f6d712f537451；仅用于13–24格的I/O编排修订06e9a174249d57f93fbf61891a14dbf1e14ba963。原420个冻结执行文件及4103个R8受保护文件保持逐字节不变。新增Smart-P/AUX薄适配、动态N审计、输入溯源、串行受控runner、账本和只读分析；未优化R8算法。

P3错误并非GPU求解或资源账本错误。有限验证复现了普通读取句柄阻止progress.json原子替换；本机FILE_SHARE_DELETE方案仍失败，保留该验证；最后改为只从已有追加式stdout读取完整进度JSON，不打开live progress.json。具体占用进程未捕获，失败约在控制器55秒读进度心跳附近。新编排只放行已封存的这一次I/O错误去继续未启动格；其他正确性错误仍阻断，P3没有第二次attempt，没有从round147恢复，没有重置原预算。详见IO_CONTINUATION报告和orchestration_revision02目录。两段的worker源码/算法/输入/计量语义一致，新增编排提交单独披露。

## 时间与复现

准备1934.6165秒；受控必要验证总157.9520秒（原验证是准备子集；后续I/O定向验证计入正式窗口且保留失败尝试）；仿真命令累计4889.3250秒；逐格审计累计82.7810秒。完整正式墙钟、两次分析/最终核验、补充只读分析、封账和推送时间见time_accounting、budget_ledger与最终交付回执，不重复相加。控制器结束时所有拥有的Job Object均已关闭、active_after_cleanup=0；不依PID重用推断残留。

原准备与冻结检查命令：`.venv/Scripts/python.exe -X utf8 -B scripts/prepare_copack_eval_r9.py --check`；`.venv/Scripts/python.exe -X utf8 -B scripts/freeze_copack_eval_r9.py --check`。首次运行命令：`.venv/Scripts/python.exe -X utf8 -B scripts/run_copack_eval_r9.py --manifest configs/experiment_manifest_copack_eval_r9_phase1.json`。实际I/O修订后的原预算内续批命令：`.venv/Scripts/python.exe -X utf8 -B runs/copack_eval_r9_phase1/orchestration_revision02/run_unstarted_after_io_r9.py --manifest configs/experiment_manifest_copack_eval_r9_phase1.json --resume`。只读完整核验：`.venv/Scripts/python.exe -X utf8 -B scripts/verify_copack_eval_r9.py`。

当前没有未启动格，以上resume不能补跑失败P3，更不允许开启第二个6小时窗口；已通过格不重跑。P3若要新增尝试，需后续明确尝试政策、新attempt与累计时间保留。历史目录不可覆盖。数据、环境、源码快照、命令、manifest和审计均在总入口索引；最终交付提交及远端验证另记，避免自引用哈希。

## 下一步建议，均未执行

优先单独明确P3基线的一次新尝试政策，在同一算法/输入/预算资格下补齐最后配对，然后才生成计划十例汇总和描述bootstrap。随后讨论尾部/长作业退化以及分组P低触发率；当前不能拿平均收益替代这两个问题。CPU敏感性已有模型内效果，RAM独立效果尚无，未来应先做可核对的画像/敏感性验证，再决定压力扩展。容量16、到达8、长序列8、画像误差、实机和外部Synergy-TUNE全部NOT_RUN。本轮未自动调算法、调画像或启动这些实验，也不把结果当成论文可发表性的证明。
'''
    target=R/'docs/CAPRA_COPACK_EVAL_R9_PHASE1_INTERPRETATION.md';assert target.relative_to(R).as_posix() not in m['source_files_sha256'];target.write_text(text,encoding='utf8',newline='\n')
    for target,extra in [(R/'CAPRA_COPACK_EVAL_R9_PHASE1_START_HERE.md','\n- [证据解释、局限和下一步](docs/CAPRA_COPACK_EVAL_R9_PHASE1_INTERPRETATION.md)\n- [Windows I/O故障与未启动格续批](docs/CAPRA_COPACK_EVAL_R9_IO_CONTINUATION.md)\n- [编排修订版本](runs/copack_eval_r9_phase1/orchestration_revision02/execution_revision.json)\n- [实际每GPU类型的活跃/选中组成](runs/copack_eval_r9_phase1/analysis/actual_active_selected_summary.csv)\n\n最终为23格PASS、1格IMPLEMENTATION_ERROR、0格未启动，9/10主配对。失败P3从未重跑，十实例计划统计与bootstrap留空。\n'),(R/'docs/CAPRA_COPACK_EVAL_R9_PHASE1_RESULTS.md','\n具体的收益归因边界、RAM零直接增益、分组P低胜出率、尾部退化、I/O续批版本与实际命令，见[证据解释](CAPRA_COPACK_EVAL_R9_PHASE1_INTERPRETATION.md)及[进度I/O故障](CAPRA_COPACK_EVAL_R9_IO_CONTINUATION.md)。\n')]:
        assert target.relative_to(R).as_posix() not in m['source_files_sha256'];current=target.read_text('utf8').replace('validation是准备的子集','原validation是准备子集；新增I/O定向验证0.609秒位于正式窗口，包含在验证总量中');target.write_text(current+extra,encoding='utf8',newline='\n')
    own=RUN/'analysis_tools';own.mkdir(exist_ok=True);shutil.copyfile(__file__,own/Path(__file__).name);print(json.dumps(dict(status='PASS',main_pairs=9,CoPack_P_wins=pwin,nonempty_rounds=nonempty,conditional_nine_reduction_pct=conditional,wall_seconds=time.monotonic()-began)))
if __name__=='__main__':main()
