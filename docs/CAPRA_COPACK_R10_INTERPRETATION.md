# CAPRA-CoPack R10：结论、机制归因与证据解释

本轮42格全部尝试，37格完整并通过独立审计，5格正常超时且前缀审计通过。36格主矩阵为31完整+5删失；E5/E6六格全部完整。CPU资源族6个配对实例完整；CoPack在RAM资源族仅1/6完整。**不能宣称42格全部完成，也没有完整12实例总体结论或bootstrap区间。**

在冻结响应模型和受控合成输入下，CPU族CoPack相对Smart-P的几何平均JCT降低12.47569%，相对AUX降低3.47458%；AUX相对Smart-P降低9.32513%。这支持辅助资源感知有用，但不证明新增P分组独立贡献了全部差额。RAM族AUX六实例降低7.23399%；唯一完整的CoPack RAM实例E4/seed2相对Smart-P降低4.14315%，相对AUX退化2.32437%。

## 1. 固定GPU合约：机会存在，G也已能找到M1最优

M1严格枚举70个有标签布局；原分配器使比例sumrho=8、互补见证sumrho=10.8。CoPack候选池包含全部70个布局和40个最优布局，top4全部为最优；最佳Phi=5.4666666667，选择G，gap=0。G内部D本身达到该最优，因此这个例子证明能利用模型互补，不证明P不可替代。布局最优只是在固定GPU合约、既有allocator和该上下文下的最优，不是连续CPU/RAM空间的全局证明。

M2每容量枚举6个、共24个布局。手算见证与真实allocator分别记录，实际sumrho如下；20.83轴的真实插值导致3.32505399568和5.07513798896，按三位小数分别为3.325、5.075，并非修改画像凑值。

| condition | CPU | host_RAM_GB | separated_sumrho | mixed_sumrho |
| --- | --- | --- | --- | --- |
| M2-A | 24 | 500 | 4.00000 | 5.06000 |
| M2-B | 24 | 375 | 3.32505 | 5.06000 |
| M2-C | 72 | 375 | 5.07514 | 6.80000 |
| M2-D | 72 | 500 | 6.80000 | 6.80000 |

M3使用实际application_costs/transition/evaluate、H=180：真实函数返回CIFAR启动/迁移成本50秒、BERT120秒。稳定分离后改成混合：M2-A保持Phi=4而迁移Phi=3.96833，恢复抵消收益；M2-B为3.32505→3.96833；M2-C为5.07514→5.46667；M2-D为6.8→5.46667。首次入场两布局都支付真实启动成本，与稳定后迁移是不同问题。全部是未执行候选的模型评分，未Job.step、未commit，不能称实际恢复或JCT收益。

证据：[70布局](../runs/copack_opportunity_r10/mechanism/M1_all_70_layouts.csv)、[pool/top4覆盖](../runs/copack_opportunity_r10/mechanism/M1_copack_coverage.json)、[24布局](../runs/copack_opportunity_r10/mechanism/M2_all_24_layouts.csv)、[逐作业transition](../runs/copack_opportunity_r10/mechanism/M3_transition_costs.csv)、[独立审计](../runs/copack_opportunity_r10/mechanism/independent_audit.json)。机制summary中的MEASURED_PENDING_INDEPENDENT_AUDIT是测量时的状态；后续独立审计PASS另存，未回写测量原件。

## 2. 完整闭环性能：完整配对与删失严格分开

| scenario | seed | baseline | pair_status | improvement_pct |
| --- | --- | --- | --- | --- |
| E1 | 0 | SIA-SMART-P | COMPLETE_PASS | 16.93520270231651 |
| E1 | 0 | SIA-SMART-AUX | COMPLETE_PASS | 6.236249733865819 |
| E1 | 1 | SIA-SMART-P | COMPLETE_PASS | 15.67544483985765 |
| E1 | 1 | SIA-SMART-AUX | COMPLETE_PASS | 3.156511162553463 |
| E1 | 2 | SIA-SMART-P | COMPLETE_PASS | 14.151657246368499 |
| E1 | 2 | SIA-SMART-AUX | COMPLETE_PASS | 2.12469773217437 |
| E2 | 0 | SIA-SMART-P | COMPLETE_PASS | 10.004047056226485 |
| E2 | 0 | SIA-SMART-AUX | COMPLETE_PASS | 3.9765840828683903 |
| E2 | 1 | SIA-SMART-P | COMPLETE_PASS | 7.112288096426531 |
| E2 | 1 | SIA-SMART-AUX | COMPLETE_PASS | 0.14606735990700107 |
| E2 | 2 | SIA-SMART-P | COMPLETE_PASS | 10.56905296801538 |
| E2 | 2 | SIA-SMART-AUX | COMPLETE_PASS | 5.086178925737668 |
| E3 | 0 | SIA-SMART-P | INCOMPLETE_PAIR | — |
| E3 | 0 | SIA-SMART-AUX | INCOMPLETE_PAIR | — |
| E3 | 1 | SIA-SMART-P | INCOMPLETE_PAIR | — |
| E3 | 1 | SIA-SMART-AUX | INCOMPLETE_PAIR | — |
| E3 | 2 | SIA-SMART-P | INCOMPLETE_PAIR | — |
| E3 | 2 | SIA-SMART-AUX | INCOMPLETE_PAIR | — |
| E4 | 0 | SIA-SMART-P | INCOMPLETE_PAIR | — |
| E4 | 0 | SIA-SMART-AUX | INCOMPLETE_PAIR | — |
| E4 | 1 | SIA-SMART-P | INCOMPLETE_PAIR | — |
| E4 | 1 | SIA-SMART-AUX | INCOMPLETE_PAIR | — |
| E4 | 2 | SIA-SMART-P | COMPLETE_PASS | 4.143151439658886 |
| E4 | 2 | SIA-SMART-AUX | COMPLETE_PASS | -2.32436827812639 |
| E5 | 0 | SIA-SMART-P | COMPLETE_PASS | 1.9313481083746542 |
| E5 | 0 | SIA-SMART-AUX | COMPLETE_PASS | 1.9313481083746542 |
| E6 | 0 | SIA-SMART-P | COMPLETE_PASS | 12.428259513412348 |
| E6 | 0 | SIA-SMART-AUX | COMPLETE_PASS | 2.2781065088757333 |

正改善=100×(baseline−method)/baseline。完整逐格mean/median/P95/P99/makespan和等待/训练/实际恢复见[42格状态](../runs/copack_opportunity_r10/analysis/main_results.csv)、[配对表](../runs/copack_opportunity_r10/analysis/comparisons.csv)、[全部性能报告](CAPRA_COPACK_R10_OPPORTUNITY_RESULTS.md)。JCT=完成−原到达，线性分位数；决策真实耗时另报，不加到模拟JCT。

| group | baseline | method | coverage | planned | conditional_reduction_pct | planned_reduction_pct |
| --- | --- | --- | --- | --- | --- | --- |
| CPU_FAMILY | SIA-SMART-P | SIA-SMART-AUX | 6 | 6 | 9.325126035598608 | 9.325126035598608 |
| RAM_FAMILY | SIA-SMART-P | SIA-SMART-AUX | 6 | 6 | 7.233994263360599 | 7.233994263360599 |
| CPU_FAMILY | SIA-SMART-P | CAPRA-CoPack | 6 | 6 | 12.475693865299576 | 12.475693865299576 |
| RAM_FAMILY | SIA-SMART-P | CAPRA-CoPack | 1 | 6 | 4.1431514396588875 | — |
| CPU_FAMILY | SIA-SMART-AUX | CAPRA-CoPack | 6 | 6 | 3.474576464189927 | 3.474576464189927 |
| RAM_FAMILY | SIA-SMART-AUX | CAPRA-CoPack | 1 | 6 | -2.3243682781263875 | — |

CPU六例完整，RAM CoPack仅单例幸存，后者存在删失/完成选择，不能代表RAM族。ALL_MAIN的7个CoPack合格配对与AUX的12个配对只保留条件性描述，计划总体留空，不作为本文主标题的总体效果；没有生成bootstrap。seed只改变批内顺序/名字，runtime随机种子统一0，不是独立硬件重复；同CSV的作业和轮数不是独立样本。

## 3. 必答问题1/2/3：同类型共置、供需比例和真实机会

E1/E2和E3/E4均在真实Sia-selected GPU合约中出现同GPU类型的敏感/中性作业、容量可行且遵守恢复锁的完整互补组。下表来自实际选中合约的独立事后枚举/DP，不是兼容候选队列；供方需在不降比例性能下限时释放资源、需方响应为正。完整group数量是有标签布局数跨type-round的和，会重复且强相关，不能当独立样本或“真实迁移次数”。

| scenario | method | qualification | selected_sensitive_job_rounds | free_complementary_pairs | free_pairs_per_sensitive_jobround | opportunity_type_round_fraction | actual_final_mixed_type_rounds |
| --- | --- | --- | --- | --- | --- | --- | --- |
| E1 | SIA-SMART-P | COMPLETE_PASS | 4442 | 10439 | 2.35007 | 0.39384 | 374 |
| E1 | SIA-SMART-AUX | COMPLETE_PASS | 3619 | 7665 | 2.11799 | 0.34077 | 309 |
| E1 | CAPRA-CoPack | COMPLETE_PASS | 3341 | 7512 | 2.24843 | 0.34325 | 309 |
| E2 | SIA-SMART-AUX | COMPLETE_PASS | 1915 | 7235 | 3.77807 | 0.49684 | 485 |
| E2 | CAPRA-CoPack | COMPLETE_PASS | 1851 | 7344 | 3.96759 | 0.50901 | 482 |
| E2 | SIA-SMART-P | COMPLETE_PASS | 2689 | 8807 | 3.27520 | 0.47979 | 482 |
| E3 | CAPRA-CoPack | CELL_TIMEOUT | 14849 | 5906 | 0.39774 | 0.18162 | 372 |
| E3 | SIA-SMART-P | COMPLETE_PASS | 25245 | 16165 | 0.64032 | 0.21936 | 812 |
| E3 | SIA-SMART-AUX | COMPLETE_PASS | 23923 | 17304 | 0.72332 | 0.22413 | 788 |
| E4 | SIA-SMART-P | COMPLETE_PASS | 11279 | 17096 | 1.51574 | 0.38618 | 907 |
| E4 | SIA-SMART-AUX | COMPLETE_PASS | 10183 | 17192 | 1.68830 | 0.35668 | 756 |
| E4 | CAPRA-CoPack | CELL_TIMEOUT | 6233 | 12865 | 2.06401 | 0.45215 | 598 |
| E4 | CAPRA-CoPack | COMPLETE_PASS | 3334 | 6025 | 1.80714 | 0.37255 | 270 |
| E5 | SIA-SMART-AUX | COMPLETE_PASS | 549 | 0 | 0.00000 | 0.00000 | 70 |
| E5 | CAPRA-CoPack | COMPLETE_PASS | 548 | 0 | 0.00000 | 0.00000 | 65 |
| E5 | SIA-SMART-P | COMPLETE_PASS | 549 | 0 | 0.00000 | 0.00000 | 70 |
| E6 | CAPRA-CoPack | COMPLETE_PASS | 320 | 400 | 1.25000 | 0.26316 | 120 |
| E6 | SIA-SMART-P | COMPLETE_PASS | 440 | 560 | 1.27273 | 0.36842 | 180 |
| E6 | SIA-SMART-AUX | COMPLETE_PASS | 320 | 400 | 1.25000 | 0.26316 | 120 |

CPU CoPack中1:3相对1:1的free pairs/敏感作业轮从2.24843增至3.96759，机会type-round占比从34.32466%增至50.90138%；但原始对数7512→7344，完整布局数1528028→337581。指标不同，不能笼统说所有机会数量都更多。CIFAR训练加权rho从E1的1.23174增至E2的1.56513；仍因敏感作业占比减半、BERT数量/恢复与GPU轨迹变化，完整系统JCT降低从E1的15.59510%减至E2的9.24100%。这些是机制一致的描述，不是对单因素贡献的严格因果分解。

RAM比较采用六例完整的AUX，避免混用CoPack删失前缀：1:3的free pairs/敏感作业轮1.68830，高于1:1的0.72332；机会type-round占比35.66848%对22.41327%。每类型真实GPU数、形状、锁与成员见各格independent_audit_attempt01/opportunity.jsonl.gz；[选中GPU分布](../runs/copack_opportunity_r10/analysis/selected_GPU_distribution.csv)显示正式CIFAR实际执行包含1/2/4/8 GPU，不能把请求2GPU写成固定执行2GPU。E1/E2只改组成，E3/E4只改组成；CPU族与RAM族同时改应用和RAM容量，不是跨族单因素比较。

## 4. 必答问题4：RAM正收益确实发生，不能只看配额变化

| scenario | method | qualification | application | training_seconds | CPU_positive_seconds | RAM_positive_seconds | mean_rho | mean_proportional_rho | CPU_conditional_delta | RAM_conditional_delta |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| E1 | SIA-SMART-P | COMPLETE_PASS | cifar10 | 221469.00000 | 0.00000 | 0.00000 | 1.00000 | 1.00000 | 0.00000 | 0.00000 |
| E1 | SIA-SMART-AUX | COMPLETE_PASS | cifar10 | 175910.00000 | 34774.00000 | 0.00000 | 1.16305 | 1.00000 | 0.16305 | 0.00000 |
| E1 | CAPRA-CoPack | COMPLETE_PASS | cifar10 | 157201.00000 | 36153.00000 | 0.00000 | 1.23174 | 1.00000 | 0.23174 | 0.00000 |
| E2 | SIA-SMART-AUX | COMPLETE_PASS | cifar10 | 93565.00000 | 58988.00000 | 0.00000 | 1.42172 | 1.00000 | 0.42172 | 0.00000 |
| E2 | CAPRA-CoPack | COMPLETE_PASS | cifar10 | 92006.00000 | 64283.00000 | 0.00000 | 1.56513 | 1.00000 | 0.56513 | 0.00000 |
| E2 | SIA-SMART-P | COMPLETE_PASS | cifar10 | 137269.00000 | 0.00000 | 0.00000 | 1.00000 | 1.00000 | 0.00000 | 0.00000 |
| E3 | CAPRA-CoPack | CELL_TIMEOUT | deepspeech2 | 870560.00000 | 0.00000 | 56334.00000 | 0.68152 | 0.66253 | -0.00000 | 0.01899 |
| E3 | SIA-SMART-P | COMPLETE_PASS | deepspeech2 | 1469695.00000 | 0.00000 | 0.00000 | 0.66253 | 0.66253 | 0.00000 | 0.00000 |
| E3 | SIA-SMART-AUX | COMPLETE_PASS | deepspeech2 | 1390704.00000 | 0.00000 | 141728.00000 | 0.69372 | 0.66253 | -0.00000 | 0.03119 |
| E4 | SIA-SMART-P | COMPLETE_PASS | deepspeech2 | 652702.00000 | 0.00000 | 0.00000 | 0.66253 | 0.66253 | 0.00000 | 0.00000 |
| E4 | SIA-SMART-AUX | COMPLETE_PASS | deepspeech2 | 586870.00000 | 0.00000 | 149628.00000 | 0.74271 | 0.66253 | -0.00000 | 0.08018 |
| E4 | CAPRA-CoPack | CELL_TIMEOUT | deepspeech2 | 357681.00000 | 0.00000 | 135274.00000 | 0.78284 | 0.66253 | -0.00000 | 0.12031 |
| E4 | CAPRA-CoPack | COMPLETE_PASS | deepspeech2 | 191510.00000 | 0.00000 | 60699.00000 | 0.76484 | 0.66253 | -0.00000 | 0.10231 |
| E5 | SIA-SMART-AUX | COMPLETE_PASS | cifar10 | 22873.00000 | 0.00000 | 0.00000 | 2.40000 | 2.40000 | 0.00000 | 0.00000 |
| E5 | CAPRA-CoPack | COMPLETE_PASS | cifar10 | 22560.00000 | 0.00000 | 0.00000 | 2.40000 | 2.40000 | 0.00000 | 0.00000 |
| E5 | SIA-SMART-P | COMPLETE_PASS | cifar10 | 22873.00000 | 0.00000 | 0.00000 | 2.40000 | 2.40000 | 0.00000 | 0.00000 |
| E6 | CAPRA-CoPack | COMPLETE_PASS | cifar10 | 10871.00000 | 10871.00000 | 0.00000 | 2.03078 | 1.00000 | 1.03078 | 0.00000 |
| E6 | SIA-SMART-P | COMPLETE_PASS | cifar10 | 18840.00000 | 0.00000 | 0.00000 | 1.00000 | 1.00000 | 0.00000 | 0.00000 |
| E6 | SIA-SMART-AUX | COMPLETE_PASS | cifar10 | 12180.00000 | 12180.00000 | 0.00000 | 1.62754 | 1.00000 | 0.62754 | 0.00000 |

表中按实际训练时间加权，CPU/RAM是固定另一资源时的条件差，不应简单相加当成可加因果贡献。约1e−17的CPU差是浮点误差；DS额外CPU无正收益。E3/E4未重归一化，DS比例rho保持约0.662527，AUX提升到0.693721/0.742709；正RAM训练分别141728/149628作业秒。CoPack完整E4/seed2平均DS rho=0.764837，正RAM训练60699作业秒，但整体JCT仍输AUX。删失前缀指标仅描述观察片段。

主场景CoPack CPU正响应片段中，E1有35218/36153、E2有63373/64283作业秒发生在GPU配额已满的节点，绝大多数同节点含BERT；这支持资源在共置作业之间重分配，不能用空闲GPU对应辅助配额解释全部收益。它仍是模拟配额可行性证据，不是硬件利用率。证据：[条件响应](../runs/copack_opportunity_r10/analysis/application_resource_response.csv)、[供方/空闲容量诊断](../runs/copack_opportunity_r10/analysis/slack_donor_diagnostic.csv)。

## 5. 必答问题5/8/9：AUX、P/G、恢复、GPU轨迹各证明什么

Smart-P/AUX沿用SmartGpuStage，CoPack沿用原GpuStage；三者是完整系统对照。AUX节点内分配对同Smart stable reference保持成员不变；不同方法后续作业状态变化自然又会改变Sia选择。因此CPU族CoPack比AUX好3.47458%不能全部归因P。M1是固定合约局部验证，G也最优。正式运行没有同一GPU stage下的G-only与G+P闭环消融，所以本轮未证明P独立造成端到端改善。

| scenario | qualification | nonempty_rounds | P_adoptions | P_adoption_pct | locked_job_rounds | pool_truncated_type_rounds | full_complementary_group_instances |
| --- | --- | --- | --- | --- | --- | --- | --- |
| E1 | COMPLETE_PASS | 304 | 25 | 8.22368 | 400 | 292 | 1528028 |
| E2 | COMPLETE_PASS | 343 | 19 | 5.53936 | 772 | 406 | 337581 |
| E3 | CELL_TIMEOUT | 612 | 26 | 4.24837 | 206 | 810 | 945410 |
| E4 | CELL_TIMEOUT | 413 | 33 | 7.99031 | 540 | 444 | 1020173 |
| E4 | COMPLETE_PASS | 227 | 18 | 7.92952 | 217 | 237 | 401910 |
| E5 | COMPLETE_PASS | 97 | 1 | 1.03093 | 152 | 63 | 0 |
| E6 | COMPLETE_PASS | 340 | 0 | 0.00000 | 160 | 0 | 960 |

CPU六例P采用44/647=6.80062%；E4/seed2为18/227。非空轮全部P_COMPLETE；E6的437个空轮为P_EMPTY_PLAN，不是预算失败，P采用分母仅非空轮，不能把空轮的G标签计入非空G胜数。正式pool确有截断，M1的全覆盖与gap0不代表正式每轮全局最优；正式未做布局全枚举oracle，不能判定每个未采用P的原因都是漏搜。无P预算回退不意味着无启发式搜索限制。

E4/seed2相对AUX：BERT平均JCT2947.36667→3235.81667，DS10711.6→10300.75。全部作业等待+14220、训练−6320、实际恢复+1190作业秒，总JCT+9090，均值+113.625。BERT占60/80，等待增加压过DS受益；纯节点迁移44对15。数据支持“局部响应更高仍可能整体JCT更差”，但不同GPU stage和后续轨迹并存，不能仅凭这些计数认定每个P布局导致了退化。

已保存每非空/空轮原始sumrho、预测恢复加权损失sumrho−Phi、Phi与实际执行恢复，见[selected_score_ledger.csv](../runs/copack_opportunity_r10/analysis/selected_score_ledger.csv)、[各格评分均值](../runs/copack_opportunity_r10/analysis/selected_score_summary.csv)。预测损失不是秒数，逐轮平均Phi不是samples/s、JCT或未来完成保证，不累加候选delay为实际恢复。

## 6. 必答问题6/7：两个边界控制

E5三方法CPU/RAM条件响应增益和真实画像互补对均为零；Smart-P=AUX=1368.8625秒，CoPack1342.425秒。CoPack P仅1/97，pure迁移10（Smart两方法23），不能说资源充分就绝对没有迁移。唯一P在round76/time4560：G要交换两个BERT的物理节点，P保留原节点，rho相同，预测新恢复530→290秒，Phi16.93333→18.26667。避免240秒预测成本是稳定放置收益，不是CPU/RAM加速，不可当作反事实实际恢复。CoPack总实际恢复27290、Smart28170；端到端1.93135%的差额也受不同GPU stage影响，不能全归因这一次P。证据：[边界P逐例](../runs/copack_opportunity_r10/analysis/boundary_P_adoptions.json)。

E6：CoPack701.8875、AUX718.25、Smart-P801.5秒；CoPack相对AUX降低2.27811%、相对P降低12.42826%。三方法纯节点迁移均0、实际恢复均25200作业秒；CoPack P=0/340，没有P重分组采用。CoPack机会type-round占比26.31579%、free pairs/敏感轮1.25，比E1的34.32466%/2.24843低，但并非机会为零。

E6全部CIFAR训练10871作业秒仍有CPU正响应；其中4600秒同节点没有BERT，6140秒满足“节点所有超比例配额可由空闲GPU对应的辅助容量共同支撑”的可行见证，仅1241秒在GPU配额全满节点。该见证只证明资源可行来源，不是逐作业可加的反事实收益。因此E6可检验共置/P需求下降，但不是“所有辅助资源优化收益应为零”的严格负对照。不能因结果不符合零收益预期而更改到达时间；也不把E6原JCT与E1跨输入比较。

## 7. 长尾、最好/最差作业与真实轨迹

| case | scenario | seed | baseline | method | job | baseline_JCT | method_JCT | delta_JCT | delta_waiting | delta_training | delta_recovery |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| best | E3 | 2 | SIA-SMART-P | SIA-SMART-AUX | bert-r10-e3-s2-023 | 16465.0 | 2065.0 | -14400.0 | -13920.0 | 0.0 | -480.0 |
| worst | E3 | 0 | SIA-SMART-P | SIA-SMART-AUX | bert-r10-e3-s0-027 | 2185.0 | 17403.0 | 15218.0 | 15180.0 | -802.0 | 840.0 |
| best | E4 | 2 | SIA-SMART-P | CAPRA-CoPack | bert-r10-e4-s2-038 | 11583.0 | 6025.0 | -5558.0 | -5700.0 | 862.0 | -720.0 |
| worst | E4 | 2 | SIA-SMART-P | CAPRA-CoPack | bert-r10-e4-s2-042 | 1885.0 | 7465.0 | 5580.0 | 4740.0 | 0.0 | 840.0 |
| best | E2 | 2 | SIA-SMART-AUX | CAPRA-CoPack | bert-r10-e2-s2-008 | 6336.0 | 1999.0 | -4337.0 | 0.0 | -3257.0 | -1080.0 |
| worst | E2 | 1 | SIA-SMART-AUX | CAPRA-CoPack | bert-r10-e2-s1-017 | 2047.0 | 6244.0 | 4197.0 | 0.0 | 3357.0 | 840.0 |

抽取规则：每个完整80-job配对按method−baseline的JCT差选最小/最大，平局按job ID；32个合格方法配对全部保留64条，不按胜负删选。轨迹union仅扫描原日志，未重新choose/allocate/train。

E2/seed1的bert-017相对AUX退化4197秒：训练+3357、恢复+840、等待0。CoPack在RTX训练4740秒、DGX304秒，AUX为RTX120、DGX1567秒；rho始终1，不是BERT被CPU/RAM降配减速。真实GPU数、atomic batch/accum、物理节点序列与transition全保留；batch轨迹也因GPU学习和epoch更新而不同，不能只看首次合约。

E4/seed2的bert-038相对AUX退化3960秒，GPU数量均1、训练均1645、rho均1；等待180→3660、恢复240→720，CoPack有4次suspend/resume。E3/seed0的bert-027在AUX中JCT2185→17403，等待300→15480，虽然训练1645→843。平均改善不能掩盖个体长期等待。

证据：[全部极值](../runs/copack_opportunity_r10/analysis/all_pairs_extreme_jobs.csv)、[134份实际轨迹摘要](../runs/copack_opportunity_r10/analysis/all_pairs_extreme_job_trajectory_summary.csv)、analysis/all_pairs_trajectories_*.jsonl.gz中的逐轮完整GPU/batch/CPU/RAM/rho/恢复记录。P95/P99完整披露；例如E2/seed0 CoPack P95=3666.95高于AUX3508.65，不能因平均值较优声称所有尾部都改善。

## 8. 决策开销与五个超时

| method | cell_P95_min | cell_P95_max | any_round_max | max_fraction_of_60 |
| --- | --- | --- | --- | --- |
| SIA-SMART-P | 0.12620 | 0.43719 | 0.75080 | 0.01251 |
| SIA-SMART-AUX | 0.12867 | 0.48807 | 0.65144 | 0.01086 |
| CAPRA-CoPack | 0.16394 | 2.45938 | 2.90584 | 0.04843 |

这里是各格P95的范围，非把分位数再平均成全局P95；包含有明确资格标签的删失前缀。CoPack最大决策2.90584秒，低于60秒周期，但显著高于Smart方法；长模拟轨迹仍可能耗尽单格墙钟。各阶段G/P/proxy/exact/GPU/commit的完整分布见[timing.csv](../runs/copack_opportunity_r10/analysis/timing.csv)，重叠子阶段不相加。

| index | scenario | workload_seed | method | status | loaded | arrived | completed | censored | logical_wall_seconds |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 7 | E3 | 0 | CAPRA-CoPack | CELL_TIMEOUT | 80 | 80 | 20 | 60 | 537.6100000000006 |
| 12 | E4 | 0 | CAPRA-CoPack | CELL_TIMEOUT | 80 | 80 | 79 | 1 | 533.2659999999996 |
| 21 | E3 | 1 | CAPRA-CoPack | CELL_TIMEOUT | 80 | 80 | 32 | 48 | 513.4529999999995 |
| 23 | E4 | 1 | CAPRA-CoPack | CELL_TIMEOUT | 80 | 80 | 65 | 15 | 542.7969999999987 |
| 32 | E3 | 2 | CAPRA-CoPack | CELL_TIMEOUT | 80 | 80 | 22 | 58 | 525.5939999999991 |

所有5格均为普通仿真超时，非审计失败或无训练进展；前缀审计PASS。单逻辑格总上限600秒；正式前统一固定simulation hard cap420秒、worker soft deadline提前30秒，启动/源码核验也计费，audit上限180秒且按剩余时间留15秒收尾。该分配更保守，不等于训练可用满600秒：五格逻辑耗时约513–543秒；E4/seed0即使79/80也不算完整。这是本轮完成率限制，不能据此判定其无限预算下的最终JCT优劣。未因结果放宽限额、未重跑。

42格均已启动，没有未启动格可用--resume继续；--resume也不会重跑删失格。后续补齐需独立新预算/manifest保留本批原状态，不能从某round猜测恢复或重置旧账本。本轮不自动开新批。

## 9. 审计、历史保护、限制和下一步

独立审计从原始日志复算GPU合约、全部选中作业、单节点GPU/CPU/主机RAM容量、锁定配额、一次choose/commit、冻结rho、恢复与训练段、JCT分解和候选/预算覆盖；没有调用production selector/allocator自证。478个冻结执行文件、4828个R9历史文件、输入哈希、源码zip和各格seal均通过核验。正式42格无新增启动/打包重试、I/O错误、资源/锁错误或审计错误。

准备阶段保留三类非算法修订证据：预检三位手算值与全精度插值比较过严，在任何dryrun前失败后改为三位核对并保留全值；机制审计适配字段remaining/lock_remaining修正后只重审同一原始记录；CoPack smoke首次缺sys导入，在choose/commit/训练之前失败，保留attempt01并按规则一次attempt02。未重跑通过的仿真或机制枚举。正式执行源码冻结后没有修改算法、画像、评分、G/P预算或训练推进；只新增事后分析和报告。

统计和模型边界：仅两类明确敏感/中性应用对、40GPU/6节点、每类型2节点/单节点任务；同一Original模型、锚点3 CPU与62.5GB/GPU。没有真实生产trace、硬件实测、严格holdout或外部新调度基线，不能宣称硬件加速或普遍优于Sia。无GL、无参数搜索、无算法修改。本轮回答“存在并能利用模型互补”较充分，回答“P独立提升端到端JCT”仍不足。

建议下一步分开处理两项：先针对五个删失格分析每模拟轮与审核成本，明确新的可比运行预算后独立补齐；再在相同GPU stage下设计G-only与G+P的闭环消融，量化P对恢复、BERT等待和尾部的独立影响。保持画像冻结，并在未来引入独立测量/画像误差评估。以上只是建议，本轮未新增运行、未静默修改算法。

## 10. 时间、版本、输入和复现

R9基线：ca5436c51dd1d4386a780655b46c47ba0ed03f70；R8算法：513f17245cb94c1a1c7cf7cdda264588606a2f51；实际冻结执行提交：c45dfd491410e74027746a44f4dbad26429baaa4。最终交付SHA由Git HEAD和外部推送回执记录，避免文件自引用。分支capra/copack-opportunity-r10，不合main、不force、不回写旧分支。

实际环境为独立R10 .venv，Python 3.10.10、NumPy 1.26.4、SciPy 1.13.1、CVXPY 1.6.5，CVXPY SCIPY/HiGHS time_limit10 mip_rel_gap1e-4 threads1。environment_setup.json和每格import_audit为实际路径证据；setup.json的最初只读复用方案不是最终执行环境。requirements_v2.lock.txt未改。

准备墙钟2217.205秒（36.953分钟），其中Phase0/1墙钟1481.610秒（24.694分钟），二者嵌套不相加。正式封账10192.656秒（含仿真、审计、分析、核验），截至正式封账全任务12409.861秒。仿真命令8481.046秒、审计1503.779秒、统一分析192.187秒、核验5.672秒；命令计时含启动/清理，不能与逻辑格/正式墙钟重复相加。后续只读诊断、图表QA、写报告及Git交付继续受原10小时/8小时截止约束，最终封账时间见final_verification.json。原账本未重置，100个受控命令树清理active_after_cleanup均0。

| path | sha256 |
| --- | --- |
| configs/copack_opportunity_r10/cluster_E1.json | 101cf37732cdbae8e2208980af3d2fbbdb6899d3e783bf0923338111918038ab |
| configs/copack_opportunity_r10/cluster_E2.json | 101cf37732cdbae8e2208980af3d2fbbdb6899d3e783bf0923338111918038ab |
| configs/copack_opportunity_r10/cluster_E3.json | c47b93cd488ff968566d50a923e821db1b1e8929c2b96fccaeaefc3f9ac183c1 |
| configs/copack_opportunity_r10/cluster_E4.json | c47b93cd488ff968566d50a923e821db1b1e8929c2b96fccaeaefc3f9ac183c1 |
| configs/copack_opportunity_r10/cluster_E5.json | d2223615ac49e05e13b6dccc618412e04f45eefddc3ab8c5f56e0b594085070e |
| configs/copack_opportunity_r10/cluster_E6.json | 101cf37732cdbae8e2208980af3d2fbbdb6899d3e783bf0923338111918038ab |
| data/copack_opportunity_r10/E1_seed0.csv | 2b15946ed3147afba704c7b8e658a233dd8ccc1fbc6e379cbd6585d81c5ce01d |
| data/copack_opportunity_r10/E1_seed1.csv | 06f1fb27055bad5e2d7af03f084016c3ab39c88252c4d54ca4598fbbb0113bd2 |
| data/copack_opportunity_r10/E1_seed2.csv | 309983fceeb6f5d0ba46aac4dd13ed8e2825dd2fa136c38e47fd0a7bd52b23de |
| data/copack_opportunity_r10/E2_seed0.csv | 3a0e228bb4a9eee6ebdc8e7d9dc995e8956eaf5d5caab4fd89951dc6a79f9107 |
| data/copack_opportunity_r10/E2_seed1.csv | 9f81852cf7a73312abac2472aa733cac1cee54bf1830d3c79533236e3a037dfc |
| data/copack_opportunity_r10/E2_seed2.csv | d9ff5644ea2cd82cc7f0a5a60161399a11cfa0d770fed5dfc1f3df84405b9e3a |
| data/copack_opportunity_r10/E3_seed0.csv | e0823a20a0d0904bdba3fda27ffde6b425434c579431b92358532b4298d7b051 |
| data/copack_opportunity_r10/E3_seed1.csv | 8ebe96daf2d2235747ba15360008adad28078ab82e87430b7ac31c2a0295f89c |
| data/copack_opportunity_r10/E3_seed2.csv | ff4e5ec4695fdbd6c04d331275b6925d8b0ddfff25dc0ee717c12fbd149ca191 |
| data/copack_opportunity_r10/E4_seed0.csv | 4729c8a838d1cc316bdad4b587cb16e43af4bc392b86f206f52c9206f7a51766 |
| data/copack_opportunity_r10/E4_seed1.csv | 180029315b12edbc1261372390693ed7d4ebf543edb02e24f1bb55b94fba7897 |
| data/copack_opportunity_r10/E4_seed2.csv | 4e3336e12875f941cafb519ab494d3dd8e154575000ea7ec0ccf0b2198567039 |
| data/copack_opportunity_r10/E6_seed0.csv | 86f81154af9b09b0593b92eccd661a30dd69490b0396ccda8f94cda0dcda58e1 |
| data/scenarios_r1/responses_original.json | 23fa463408b32d2697b84d2ea8a562e547222832b9d38a9117a79cfcdfde07b3 |

E5引用E1 seed0同一CSV；E6只变到达，保留同一jobset/batch。所有13个独立CSV和配置在正式前冻结，未依据结果挑选作业。输入溯源及每批构成见data/copack_opportunity_r10/provenance和manifest。

只读复核：`.venv/Scripts/python.exe -X utf8 -B scripts/verify_copack_opportunity_r10.py`。机制、输入和正式运行入口见总结果报告；不要把原入口当作自动重跑指令。最终[总入口](../CAPRA_COPACK_R10_START_HERE.md)、[冻结manifest](../configs/experiment_manifest_copack_opportunity_r10.json)、[执行源码快照](../runs/copack_opportunity_r10/execution_source_snapshot.zip)、[预算](../runs/copack_opportunity_r10/budget_ledger.json)、[最终封账](../runs/copack_opportunity_r10/final_verification.json)、[全产物哈希](../runs/copack_opportunity_r10/final_artifact_manifest.json)提供复现与交付证据。

本解释及all_pairs/slack/score补充诊断在42格结束后只读提取，属于描述性事后分析；没有反向影响正式选择、5秒预算、原始日志或输入。冻结analysis模块和原报告均保留，补充脚本复制到analysis_tools。
