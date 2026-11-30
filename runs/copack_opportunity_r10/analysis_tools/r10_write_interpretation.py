"""Evidence-bound Chinese interpretation after all42 attempts; no simulation."""
from pathlib import Path
import json,csv,time,hashlib,shutil
from collections import defaultdict,Counter
R=Path('D:/科研启航/CAPRA-copack-opportunity-r10');RUN=R/'runs/copack_opportunity_r10';A=RUN/'analysis'
def load(p):return json.loads(p.read_text('utf8'))
def read(name):
    with (A/name).open(encoding='utf8',newline='') as f:return list(csv.DictReader(f))
def md(rows,keys):
    def fmt(v):return '—' if v is None or v=='' else f'{v:.5f}' if isinstance(v,float) else str(v)
    return '| '+' | '.join(keys)+' |\n| '+' | '.join('---' for _ in keys)+' |\n'+''.join('| '+' | '.join(fmt(q.get(k)) for k in keys)+' |\n' for q in rows)+'\n'
def main():
    b=load(RUN/'budget_ledger.json');assert not any(q['state']=='RUNNING' for q in b['attempts']);m=load(R/'configs/experiment_manifest_copack_opportunity_r10.json');cells=load(RUN/'matrix_ledger.json')['cells'];assert len(cells)==42 and sum(c['status']=='COMPLETE_PASS' for c in cells)==37
    final=load(A/'compact_final_readout.json');ms=load(A/'mechanisms.json');comparisons=read('comparisons.csv');families=read('aggregate_by_scenario_family.csv');mainrows=read('main_results.csv');op=defaultdict(Counter)
    for q in ms:
        k=(q['scenario'],q['method'],q['qualification']);v=op[k]
        for f,n in q['coverage_normalized'].items():
            if isinstance(n,(int,float)) and not f.startswith('free_pair_instances_per'):v[f]+=n
        v['nonempty_rounds']+=q['selection']['nonempty'];v['selected_P_nonempty']+=q['selection'].get('P_wins',0)
        for f in ('locked_job_rounds','full_complementary_group_instances','pool_truncated_type_rounds'):v[f]+=q['opportunity']['counts'].get(f,0)
    opportunities=[]
    for (s,me,qu),v in op.items():
        opportunities.append(dict(scenario=s,method=me,qualification=qu,selected_sensitive_job_rounds=v['selected_sensitive_job_rounds'],free_complementary_pairs=v['free_complementary_pairs'],free_pairs_per_sensitive_jobround=v['free_complementary_pairs']/v['selected_sensitive_job_rounds'] if v['selected_sensitive_job_rounds'] else None,opportunity_type_round_fraction=v['potential_complementary_type_rounds']/v['selected_type_rounds'] if v['selected_type_rounds'] else None,actual_final_mixed_type_rounds=v['actual_final_mixed_type_rounds'],nonempty_rounds=v['nonempty_rounds'],P_adoptions=v['selected_P_nonempty'] if me=='CAPRA-CoPack' else None,P_adoption_pct=100*v['selected_P_nonempty']/v['nonempty_rounds'] if me=='CAPRA-CoPack' else None,full_complementary_group_instances=v['full_complementary_group_instances'],locked_job_rounds=v['locked_job_rounds'],pool_truncated_type_rounds=v['pool_truncated_type_rounds']))
    report='# CAPRA-CoPack R10：结论、机制归因与证据解释\n\n'
    report+='本轮42格全部尝试，37格完整并通过独立审计，5格正常超时且前缀审计通过。36格主矩阵为31完整+5删失；E5/E6六格全部完整。CPU资源族6个配对实例完整；CoPack在RAM资源族仅1/6完整。**不能宣称42格全部完成，也没有完整12实例总体结论或bootstrap区间。**\n\n'
    report+='在冻结响应模型和受控合成输入下，CPU族CoPack相对Smart-P的几何平均JCT降低12.47569%，相对AUX降低3.47458%；AUX相对Smart-P降低9.32513%。这支持辅助资源感知有用，但不证明新增P分组独立贡献了全部差额。RAM族AUX六实例降低7.23399%；唯一完整的CoPack RAM实例E4/seed2相对Smart-P降低4.14315%，相对AUX退化2.32437%。\n\n'
    report+='## 1. 固定GPU合约：机会存在，G也已能找到M1最优\n\n'
    report+='M1严格枚举70个有标签布局；原分配器使比例sumrho=8、互补见证sumrho=10.8。CoPack候选池包含全部70个布局和40个最优布局，top4全部为最优；最佳Phi=5.4666666667，选择G，gap=0。G内部D本身达到该最优，因此这个例子证明能利用模型互补，不证明P不可替代。布局最优只是在固定GPU合约、既有allocator和该上下文下的最优，不是连续CPU/RAM空间的全局证明。\n\n'
    report+='M2每容量枚举6个、共24个布局。手算见证与真实allocator分别记录，实际sumrho如下；20.83轴的真实插值导致3.32505399568和5.07513798896，按三位小数分别为3.325、5.075，并非修改画像凑值。\n\n'
    report+=md([dict(condition=q['condition'],CPU=q['node_cpu'],host_RAM_GB=q['node_ram'],separated_sumrho=q['actual_allocator']['separated']['sumrho'],mixed_sumrho=q['actual_allocator']['mixed']['sumrho']) for q in load(RUN/'mechanism/summary.json')['M2']],['condition','CPU','host_RAM_GB','separated_sumrho','mixed_sumrho'])
    report+='M3使用实际application_costs/transition/evaluate、H=180：真实函数返回CIFAR启动/迁移成本50秒、BERT120秒。稳定分离后改成混合：M2-A保持Phi=4而迁移Phi=3.96833，恢复抵消收益；M2-B为3.32505→3.96833；M2-C为5.07514→5.46667；M2-D为6.8→5.46667。首次入场两布局都支付真实启动成本，与稳定后迁移是不同问题。全部是未执行候选的模型评分，未Job.step、未commit，不能称实际恢复或JCT收益。\n\n'
    report+='证据：[70布局](../runs/copack_opportunity_r10/mechanism/M1_all_70_layouts.csv)、[pool/top4覆盖](../runs/copack_opportunity_r10/mechanism/M1_copack_coverage.json)、[24布局](../runs/copack_opportunity_r10/mechanism/M2_all_24_layouts.csv)、[逐作业transition](../runs/copack_opportunity_r10/mechanism/M3_transition_costs.csv)、[独立审计](../runs/copack_opportunity_r10/mechanism/independent_audit.json)。机制summary中的MEASURED_PENDING_INDEPENDENT_AUDIT是测量时的状态；后续独立审计PASS另存，未回写测量原件。\n\n'
    report+='## 2. 完整闭环性能：完整配对与删失严格分开\n\n'
    report+=md([q for q in comparisons if q['method']=='CAPRA-CoPack'],['scenario','seed','baseline','pair_status','improvement_pct'])
    report+='正改善=100×(baseline−method)/baseline。完整逐格mean/median/P95/P99/makespan和等待/训练/实际恢复见[42格状态](../runs/copack_opportunity_r10/analysis/main_results.csv)、[配对表](../runs/copack_opportunity_r10/analysis/comparisons.csv)、[全部性能报告](CAPRA_COPACK_R10_OPPORTUNITY_RESULTS.md)。JCT=完成−原到达，线性分位数；决策真实耗时另报，不加到模拟JCT。\n\n'
    report+=md([q for q in families if q['group'] in ('CPU_FAMILY','RAM_FAMILY')],['group','baseline','method','coverage','planned','conditional_reduction_pct','planned_reduction_pct'])
    report+='CPU六例完整，RAM CoPack仅单例幸存，后者存在删失/完成选择，不能代表RAM族。ALL_MAIN的7个CoPack合格配对与AUX的12个配对只保留条件性描述，计划总体留空，不作为本文主标题的总体效果；没有生成bootstrap。seed只改变批内顺序/名字，runtime随机种子统一0，不是独立硬件重复；同CSV的作业和轮数不是独立样本。\n\n'
    report+='## 3. 必答问题1/2/3：同类型共置、供需比例和真实机会\n\n'
    report+='E1/E2和E3/E4均在真实Sia-selected GPU合约中出现同GPU类型的敏感/中性作业、容量可行且遵守恢复锁的完整互补组。下表来自实际选中合约的独立事后枚举/DP，不是兼容候选队列；供方需在不降比例性能下限时释放资源、需方响应为正。完整group数量是有标签布局数跨type-round的和，会重复且强相关，不能当独立样本或“真实迁移次数”。\n\n'
    report+=md(opportunities,['scenario','method','qualification','selected_sensitive_job_rounds','free_complementary_pairs','free_pairs_per_sensitive_jobround','opportunity_type_round_fraction','actual_final_mixed_type_rounds'])
    report+='CPU CoPack中1:3相对1:1的free pairs/敏感作业轮从2.24843增至3.96759，机会type-round占比从34.32466%增至50.90138%；但原始对数7512→7344，完整布局数1528028→337581。指标不同，不能笼统说所有机会数量都更多。CIFAR训练加权rho从E1的1.23174增至E2的1.56513；仍因敏感作业占比减半、BERT数量/恢复与GPU轨迹变化，完整系统JCT降低从E1的15.59510%减至E2的9.24100%。这些是机制一致的描述，不是对单因素贡献的严格因果分解。\n\n'
    report+='RAM比较采用六例完整的AUX，避免混用CoPack删失前缀：1:3的free pairs/敏感作业轮1.68830，高于1:1的0.72332；机会type-round占比35.66848%对22.41327%。每类型真实GPU数、形状、锁与成员见各格independent_audit_attempt01/opportunity.jsonl.gz；[选中GPU分布](../runs/copack_opportunity_r10/analysis/selected_GPU_distribution.csv)显示正式CIFAR实际执行包含1/2/4/8 GPU，不能把请求2GPU写成固定执行2GPU。E1/E2只改组成，E3/E4只改组成；CPU族与RAM族同时改应用和RAM容量，不是跨族单因素比较。\n\n'
    report+='## 4. 必答问题4：RAM正收益确实发生，不能只看配额变化\n\n'
    resource=final['resource_sensitive'];report+=md([dict(scenario=q['scenario'],method=q['method'],qualification=q['qualification'],application=q['application'],training_seconds=q['training_seconds'],CPU_positive_seconds=q['CPU_positive_actual_training_seconds'],RAM_positive_seconds=q['RAM_positive_actual_training_seconds'],mean_rho=q['mean_rho'],mean_proportional_rho=q['mean_proportional_rho'],CPU_conditional_delta=q['CPU_mean_delta'],RAM_conditional_delta=q['RAM_mean_delta']) for q in resource],['scenario','method','qualification','application','training_seconds','CPU_positive_seconds','RAM_positive_seconds','mean_rho','mean_proportional_rho','CPU_conditional_delta','RAM_conditional_delta'])
    report+='表中按实际训练时间加权，CPU/RAM是固定另一资源时的条件差，不应简单相加当成可加因果贡献。约1e−17的CPU差是浮点误差；DS额外CPU无正收益。E3/E4未重归一化，DS比例rho保持约0.662527，AUX提升到0.693721/0.742709；正RAM训练分别141728/149628作业秒。CoPack完整E4/seed2平均DS rho=0.764837，正RAM训练60699作业秒，但整体JCT仍输AUX。删失前缀指标仅描述观察片段。\n\n'
    report+='主场景CoPack CPU正响应片段中，E1有35218/36153、E2有63373/64283作业秒发生在GPU配额已满的节点，绝大多数同节点含BERT；这支持资源在共置作业之间重分配，不能用空闲GPU对应辅助配额解释全部收益。它仍是模拟配额可行性证据，不是硬件利用率。证据：[条件响应](../runs/copack_opportunity_r10/analysis/application_resource_response.csv)、[供方/空闲容量诊断](../runs/copack_opportunity_r10/analysis/slack_donor_diagnostic.csv)。\n\n'
    report+='## 5. 必答问题5/8/9：AUX、P/G、恢复、GPU轨迹各证明什么\n\n'
    report+='Smart-P/AUX沿用SmartGpuStage，CoPack沿用原GpuStage；三者是完整系统对照。AUX节点内分配对同Smart stable reference保持成员不变；不同方法后续作业状态变化自然又会改变Sia选择。因此CPU族CoPack比AUX好3.47458%不能全部归因P。M1是固定合约局部验证，G也最优。正式运行没有同一GPU stage下的G-only与G+P闭环消融，所以本轮未证明P独立造成端到端改善。\n\n'
    report+=md([q for q in opportunities if q['method']=='CAPRA-CoPack'],['scenario','qualification','nonempty_rounds','P_adoptions','P_adoption_pct','locked_job_rounds','pool_truncated_type_rounds','full_complementary_group_instances'])
    report+='CPU六例P采用44/647=6.80062%；E4/seed2为18/227。非空轮全部P_COMPLETE；E6的437个空轮为P_EMPTY_PLAN，不是预算失败，P采用分母仅非空轮，不能把空轮的G标签计入非空G胜数。正式pool确有截断，M1的全覆盖与gap0不代表正式每轮全局最优；正式未做布局全枚举oracle，不能判定每个未采用P的原因都是漏搜。无P预算回退不意味着无启发式搜索限制。\n\n'
    report+='E4/seed2相对AUX：BERT平均JCT2947.36667→3235.81667，DS10711.6→10300.75。全部作业等待+14220、训练−6320、实际恢复+1190作业秒，总JCT+9090，均值+113.625。BERT占60/80，等待增加压过DS受益；纯节点迁移44对15。数据支持“局部响应更高仍可能整体JCT更差”，但不同GPU stage和后续轨迹并存，不能仅凭这些计数认定每个P布局导致了退化。\n\n'
    report+='已保存每非空/空轮原始sumrho、预测恢复加权损失sumrho−Phi、Phi与实际执行恢复，见[selected_score_ledger.csv](../runs/copack_opportunity_r10/analysis/selected_score_ledger.csv)、[各格评分均值](../runs/copack_opportunity_r10/analysis/selected_score_summary.csv)。预测损失不是秒数，逐轮平均Phi不是samples/s、JCT或未来完成保证，不累加候选delay为实际恢复。\n\n'
    report+='## 6. 必答问题6/7：两个边界控制\n\n'
    report+='E5三方法CPU/RAM条件响应增益和真实画像互补对均为零；Smart-P=AUX=1368.8625秒，CoPack1342.425秒。CoPack P仅1/97，pure迁移10（Smart两方法23），不能说资源充分就绝对没有迁移。唯一P在round76/time4560：G要交换两个BERT的物理节点，P保留原节点，rho相同，预测新恢复530→290秒，Phi16.93333→18.26667。避免240秒预测成本是稳定放置收益，不是CPU/RAM加速，不可当作反事实实际恢复。CoPack总实际恢复27290、Smart28170；端到端1.93135%的差额也受不同GPU stage影响，不能全归因这一次P。证据：[边界P逐例](../runs/copack_opportunity_r10/analysis/boundary_P_adoptions.json)。\n\n'
    report+='E6：CoPack701.8875、AUX718.25、Smart-P801.5秒；CoPack相对AUX降低2.27811%、相对P降低12.42826%。三方法纯节点迁移均0、实际恢复均25200作业秒；CoPack P=0/340，没有P重分组采用。CoPack机会type-round占比26.31579%、free pairs/敏感轮1.25，比E1的34.32466%/2.24843低，但并非机会为零。\n\n'
    report+='E6全部CIFAR训练10871作业秒仍有CPU正响应；其中4600秒同节点没有BERT，6140秒满足“节点所有超比例配额可由空闲GPU对应的辅助容量共同支撑”的可行见证，仅1241秒在GPU配额全满节点。该见证只证明资源可行来源，不是逐作业可加的反事实收益。因此E6可检验共置/P需求下降，但不是“所有辅助资源优化收益应为零”的严格负对照。不能因结果不符合零收益预期而更改到达时间；也不把E6原JCT与E1跨输入比较。\n\n'
    report+='## 7. 长尾、最好/最差作业与真实轨迹\n\n'
    ex=read('all_pairs_extreme_jobs.csv');selected=[]
    for base,me in [('SIA-SMART-P','SIA-SMART-AUX'),('SIA-SMART-P','CAPRA-CoPack'),('SIA-SMART-AUX','CAPRA-CoPack')]:
        rows=[q for q in ex if q['baseline']==base and q['method']==me];selected.extend([min(rows,key=lambda q:(float(q['delta_JCT']),q['job'])),min(rows,key=lambda q:(-float(q['delta_JCT']),q['job']))])
    report+=md(selected,['case','scenario','seed','baseline','method','job','baseline_JCT','method_JCT','delta_JCT','delta_waiting','delta_training','delta_recovery'])
    report+='抽取规则：每个完整80-job配对按method−baseline的JCT差选最小/最大，平局按job ID；32个合格方法配对全部保留64条，不按胜负删选。轨迹union仅扫描原日志，未重新choose/allocate/train。\n\n'
    report+='E2/seed1的bert-017相对AUX退化4197秒：训练+3357、恢复+840、等待0。CoPack在RTX训练4740秒、DGX304秒，AUX为RTX120、DGX1567秒；rho始终1，不是BERT被CPU/RAM降配减速。真实GPU数、atomic batch/accum、物理节点序列与transition全保留；batch轨迹也因GPU学习和epoch更新而不同，不能只看首次合约。\n\n'
    report+='E4/seed2的bert-038相对AUX退化3960秒，GPU数量均1、训练均1645、rho均1；等待180→3660、恢复240→720，CoPack有4次suspend/resume。E3/seed0的bert-027在AUX中JCT2185→17403，等待300→15480，虽然训练1645→843。平均改善不能掩盖个体长期等待。\n\n'
    report+='证据：[全部极值](../runs/copack_opportunity_r10/analysis/all_pairs_extreme_jobs.csv)、[134份实际轨迹摘要](../runs/copack_opportunity_r10/analysis/all_pairs_extreme_job_trajectory_summary.csv)、analysis/all_pairs_trajectories_*.jsonl.gz中的逐轮完整GPU/batch/CPU/RAM/rho/恢复记录。P95/P99完整披露；例如E2/seed0 CoPack P95=3666.95高于AUX3508.65，不能因平均值较优声称所有尾部都改善。\n\n'
    report+='## 8. 决策开销与五个超时\n\n'
    ts=defaultdict(list)
    for q in ms:ts[q['method']].append(q['timing']['decision_seconds'])
    report+=md([dict(method=k,cell_P95_min=min(q['p95'] for q in v),cell_P95_max=max(q['p95'] for q in v),any_round_max=max(q['max'] for q in v),max_fraction_of_60=max(q['max'] for q in v)/60) for k,v in ts.items()],['method','cell_P95_min','cell_P95_max','any_round_max','max_fraction_of_60'])
    report+='这里是各格P95的范围，非把分位数再平均成全局P95；包含有明确资格标签的删失前缀。CoPack最大决策2.90584秒，低于60秒周期，但显著高于Smart方法；长模拟轨迹仍可能耗尽单格墙钟。各阶段G/P/proxy/exact/GPU/commit的完整分布见[timing.csv](../runs/copack_opportunity_r10/analysis/timing.csv)，重叠子阶段不相加。\n\n'
    report+=md([q for q in mainrows if q['status']!='COMPLETE_PASS'],['index','scenario','workload_seed','method','status','loaded','arrived','completed','censored','logical_wall_seconds'])
    report+='所有5格均为普通仿真超时，非审计失败或无训练进展；前缀审计PASS。单逻辑格总上限600秒；正式前统一固定simulation hard cap420秒、worker soft deadline提前30秒，启动/源码核验也计费，audit上限180秒且按剩余时间留15秒收尾。该分配更保守，不等于训练可用满600秒：五格逻辑耗时约513–543秒；E4/seed0即使79/80也不算完整。这是本轮完成率限制，不能据此判定其无限预算下的最终JCT优劣。未因结果放宽限额、未重跑。\n\n'
    report+='42格均已启动，没有未启动格可用--resume继续；--resume也不会重跑删失格。后续补齐需独立新预算/manifest保留本批原状态，不能从某round猜测恢复或重置旧账本。本轮不自动开新批。\n\n'
    report+='## 9. 审计、历史保护、限制和下一步\n\n'
    report+='独立审计从原始日志复算GPU合约、全部选中作业、单节点GPU/CPU/主机RAM容量、锁定配额、一次choose/commit、冻结rho、恢复与训练段、JCT分解和候选/预算覆盖；没有调用production selector/allocator自证。478个冻结执行文件、4828个R9历史文件、输入哈希、源码zip和各格seal均通过核验。正式42格无新增启动/打包重试、I/O错误、资源/锁错误或审计错误。\n\n'
    report+='准备阶段保留三类非算法修订证据：预检三位手算值与全精度插值比较过严，在任何dryrun前失败后改为三位核对并保留全值；机制审计适配字段remaining/lock_remaining修正后只重审同一原始记录；CoPack smoke首次缺sys导入，在choose/commit/训练之前失败，保留attempt01并按规则一次attempt02。未重跑通过的仿真或机制枚举。正式执行源码冻结后没有修改算法、画像、评分、G/P预算或训练推进；只新增事后分析和报告。\n\n'
    report+='统计和模型边界：仅两类明确敏感/中性应用对、40GPU/6节点、每类型2节点/单节点任务；同一Original模型、锚点3 CPU与62.5GB/GPU。没有真实生产trace、硬件实测、严格holdout或外部新调度基线，不能宣称硬件加速或普遍优于Sia。无GL、无参数搜索、无算法修改。本轮回答“存在并能利用模型互补”较充分，回答“P独立提升端到端JCT”仍不足。\n\n'
    report+='建议下一步分开处理两项：先针对五个删失格分析每模拟轮与审核成本，明确新的可比运行预算后独立补齐；再在相同GPU stage下设计G-only与G+P的闭环消融，量化P对恢复、BERT等待和尾部的独立影响。保持画像冻结，并在未来引入独立测量/画像误差评估。以上只是建议，本轮未新增运行、未静默修改算法。\n\n'
    report+='## 10. 时间、版本、输入和复现\n\n'
    st=load(R/cells[0]['output']/'start.json');report+=f"R9基线：{m['baseline']}；R8算法：{m['algorithm']}；实际冻结执行提交：{m['execution_code_commit']}。最终交付SHA由Git HEAD和外部推送回执记录，避免文件自引用。分支capra/copack-opportunity-r10，不合main、不force、不回写旧分支。\n\n"
    report+=f"实际环境为独立R10 .venv，Python {st['python']}、NumPy {st['numpy']}、SciPy {st['scipy']}、CVXPY {st['cvxpy']}，{st['solver']}。environment_setup.json和每格import_audit为实际路径证据；setup.json的最初只读复用方案不是最终执行环境。requirements_v2.lock.txt未改。\n\n"
    report+=f"准备墙钟{b['preparation_elapsed_seconds']:.3f}秒（36.953分钟），其中Phase0/1墙钟{b['phase01_elapsed_seconds']:.3f}秒（24.694分钟），二者嵌套不相加。正式封账{final['states']['formal_elapsed_seconds']:.3f}秒（含仿真、审计、分析、核验），截至正式封账全任务{final['states']['task_elapsed_seconds']:.3f}秒。仿真命令8481.046秒、审计1503.779秒、统一分析192.187秒、核验5.672秒；命令计时含启动/清理，不能与逻辑格/正式墙钟重复相加。后续只读诊断、图表QA、写报告及Git交付继续受原10小时/8小时截止约束，最终封账时间见final_verification.json。原账本未重置，100个受控命令树清理active_after_cleanup均0。\n\n"
    unique={c[k]:c[k+'_sha256'] for c in m['cells'] for k in ('workload','cluster','responses')};report+=md([dict(path=k,sha256=v) for k,v in sorted(unique.items())],['path','sha256'])
    report+='E5引用E1 seed0同一CSV；E6只变到达，保留同一jobset/batch。所有13个独立CSV和配置在正式前冻结，未依据结果挑选作业。输入溯源及每批构成见data/copack_opportunity_r10/provenance和manifest。\n\n'
    report+='只读复核：`.venv/Scripts/python.exe -X utf8 -B scripts/verify_copack_opportunity_r10.py`。机制、输入和正式运行入口见总结果报告；不要把原入口当作自动重跑指令。最终[总入口](../CAPRA_COPACK_R10_START_HERE.md)、[冻结manifest](../configs/experiment_manifest_copack_opportunity_r10.json)、[执行源码快照](../runs/copack_opportunity_r10/execution_source_snapshot.zip)、[预算](../runs/copack_opportunity_r10/budget_ledger.json)、[最终封账](../runs/copack_opportunity_r10/final_verification.json)、[全产物哈希](../runs/copack_opportunity_r10/final_artifact_manifest.json)提供复现与交付证据。\n\n'
    report+='本解释及all_pairs/slack/score补充诊断在42格结束后只读提取，属于描述性事后分析；没有反向影响正式选择、5秒预算、原始日志或输入。冻结analysis模块和原报告均保留，补充脚本复制到analysis_tools。\n'
    p=R/'docs/CAPRA_COPACK_R10_INTERPRETATION.md';assert p.relative_to(R).as_posix() not in m['source_files_sha256'];p.write_text(report,encoding='utf8')
    for rel,link in [('CAPRA_COPACK_R10_START_HERE.md','docs/CAPRA_COPACK_R10_INTERPRETATION.md'),('docs/CAPRA_COPACK_R10_OPPORTUNITY_RESULTS.md','CAPRA_COPACK_R10_INTERPRETATION.md')]:
        assert rel not in m['source_files_sha256'];pp=R/rel;txt=pp.read_text('utf8');assert '## 证据解释补充' not in txt;txt+='\n\n## 证据解释补充\n\n优先阅读[九项问题的证据解释与限制]('+link+')，其中分开CPU/RAM、AUX/P、删失、恢复与长尾，并链接全部配对极值和资源供给诊断。\n';pp.write_text(txt,encoding='utf8')
    own=RUN/'analysis_tools';shutil.copyfile(__file__,own/Path(__file__).name);(A/'interpretation_receipt.json').write_text(json.dumps(dict(status='PASS',path=p.relative_to(R).as_posix(),sha256=hashlib.sha256(p.read_bytes()).hexdigest(),no_additional_simulation=True,created_epoch=time.time()),ensure_ascii=False,indent=2)+'\n',encoding='utf8');print(json.dumps(dict(status='PASS',characters=len(report),path=str(p))),flush=True)
if __name__=='__main__':main()
