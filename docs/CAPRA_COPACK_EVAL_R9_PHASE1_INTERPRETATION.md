# R9 首批结果：证据解释与交付说明

本批为**部分完成：23/24 格完整通过独立审计，1 格失败，0 格未启动**。主配对9/10，四个AUX三方对照全部完整。所有24格至少首次尝试过；不能称24格全部通过。失败P3/SIA-SMART-P在原子替换进度文件时发生Windows WinError5，完成15/75、到达17；总体JCT与分位数置空，未使用已完成15个作业的均值代替总体。前缀核验命令成功也不把失败格变成PASS。原始故障、失败的初次I/O验证、第二次成功验证和先前部分报告均保留。

9个有效配对的改善范围4.4783%–12.9667%，9胜0平0负。**仅对这9个已完成配对**，实例等权几何加速比1.087581，对应JCT降低8.0528%。这不是预定十实例的完整结果；计划十实例汇总和bootstrap均为null。newtrace六对全部齐全，几何口径降低5.7081%；Philly只有3/4对，其条件性降低12.5688%。不把作业数当独立实验重复。

## AUX说明与机制边界

| instance | Sia_mean_JCT | AUX_mean_JCT | CoPack_mean_JCT | Sia_to_AUX_improvement_pct | AUX_to_CoPack_improvement_pct |
| --- | --- | --- | --- | --- | --- |
| N1 | 1182.098 | 1122.9605 | 1091.073 | 5.0028 | 2.8396 |
| N2 | 1397.9856 | 1332.2106 | 1323.0356 | 4.705 | 0.6887 |
| P1 | 897.5641 | 818.9487 | 781.1795 | 8.7587 | 4.6119 |
| P2 | 998.7308 | 894.0 | 870.0385 | 10.4864 | 2.6803 |

四例显示节点内CPU/RAM分配本身已有收益；CoPack相对AUX的附加收益为0.6887%–4.6119%，N2上很小。CoPack保留fast GPU stage，AUX保留smart stage，闭环训练和未来GPU决策会分叉；该差值是系统间净差异，不能精确归为新增分组P的因果贡献，更不能推广到其余六例。

十个CoPack格共4156个非空轮，外层新增分组P胜出31轮（0.7459%），其余非空轮4125轮保留G。P状态为{'P_EMPTY_PLAN': 442, 'P_COMPLETE': 4156}；全部31次P胜出都是同状态主评分Phi提高，不是全程JCT不退化的证明。没有P不支持、预算回退或构造异常；单轮新增exact requests最高20、组合最高32，未因结果调预算或候选池。**本轮证明完整系统有改善，尚不足以证明分组P是主要收益来源。**

资源持有/选择的逐轮实际成员和应用组成见actual_active_selected_by_gpu_type.csv，候选兼容队列另见原composition文件，二者不能混淆。CoPack本轮每类型最多实际选中8作业；2138/7119个非空GPU类型轮包含至少两类应用。混合应用不自动等于CPU/RAM互补机会，且当前压力远低于所有支持范围的上限。

## CPU与主机RAM分别能证明什么

固定Original画像下，日志中CIFAR10经常得到高于比例值的CPU，BERT的CPU和主机RAM配额常低于比例值，DeepSpeech2保持比例配额。条件性响应分解显示CPU项正收益；**所有10个CoPack格的RAM_positive_training_seconds均为0**，RAM条件响应增量最多浮点舍入量级。本轮不支持“独立RAM敏感性优化已经有效”的结论。RAM配额仍进入容量约束，但不能把配额变化当作RAM产生了加速。

9个有效主配对中共714个不同作业；以下是模型分组的描述统计，既不是新增独立实验，也不把各作业合并来提高置信度：

| application | n | Sia_mean_JCT | CoPack_mean_JCT | mean_delta_seconds |
| --- | --- | --- | --- | --- |
| deepspeech2 | 146 | 2933.7896 | 2926.317 | -7.4726 |
| cifar10 | 471 | 686.7408 | 554.3671 | -132.3737 |
| bert | 97 | 983.1121 | 987.844 | 4.732 |

收益主要集中于CIFAR10；BERT平均稍退化，DeepSpeech2个体差异较大。Original是公开CPU/RAM模板向应用的映射和模型假设，非本次硬件测量。本次没有调画像、添加ImageNet、用CM画像或挑有利trace；三类实际应用，ImageNet=0。输入是过滤派生且保留原提交时间/名称的固定负载；只能称算法冻结后的新增评估负载，不称严格holdout或独立生产集群观测。

## 尾部、恢复与个体损害

9对中P95有5对退化，P99有5对退化；平均JCT改善并不意味着尾部稳定改善。N2 P95 3121.2841→3269.6866秒；N6 P99 3023.7842→3226.7547秒。75–80个作业的P99受最慢少数作业支配。

按预定规则，每个有效配对只分析差值最大和最小各一个作业，全部轨迹来自既有日志。N2/deepspeech2-44退化最大：2829.3367→3996.3367秒，增加1167秒（约41.25%）；分解为训练+1242秒、恢复−75秒、等待0。原日志显示Sia主要在rtx/8GPU训练1927秒，CoPack额外在aws/4GPU训练2495秒，两者该作业rho均为1，体现闭环GPU路径变化，不能说CPU优化保证每个作业加速。N1/bert-121增加477秒，其中恢复+360秒、训练+117秒，约49.41%相对退化。

在相同9对/714作业范围，Sia与CoPack总训练分别666949/614574作业秒，总实际恢复158185/147760作业秒，等待22016.0492/21836.0492作业秒。实际恢复总量降低10425秒，但个体仍会增加；以上是作业秒求和，不是集群makespan，不与嵌套计时重复相加，也不是候选预测delay求和。

## 开销、正确性与版本

CoPack各格完整决策P95为0.098795–0.167251秒，最大单次0.329464秒（60秒周期的0.5491%）。没有完整决策超过5秒；原5秒为协作预算，不是硬实时保证。GPU阶段、后续放置、内部proxy/exact和commit另见timing.csv，不将嵌套分项重复相加。墙钟不计入模拟JCT。当前配额占用是模拟资源分配，非硬件CPU/SM利用率；sumrho非samples/s。

固定R8算法起点513f17245cb94c1a1c7cf7cdda264588606a2f51；原冻结worker执行源码f283858fb775bf836b3383870c4f6d712f537451；仅用于13–24格的I/O编排修订06e9a174249d57f93fbf61891a14dbf1e14ba963。原420个冻结执行文件及4103个R8受保护文件保持逐字节不变。新增Smart-P/AUX薄适配、动态N审计、输入溯源、串行受控runner、账本和只读分析；未优化R8算法。

P3错误并非GPU求解或资源账本错误。有限验证复现了普通读取句柄阻止progress.json原子替换；本机FILE_SHARE_DELETE方案仍失败，保留该验证；最后改为只从已有追加式stdout读取完整进度JSON，不打开live progress.json。具体占用进程未捕获，失败约在控制器55秒读进度心跳附近。新编排只放行已封存的这一次I/O错误去继续未启动格；其他正确性错误仍阻断，P3没有第二次attempt，没有从round147恢复，没有重置原预算。详见IO_CONTINUATION报告和orchestration_revision02目录。两段的worker源码/算法/输入/计量语义一致，新增编排提交单独披露。

## 时间与复现

准备1934.6165秒；受控必要验证总157.9520秒（原验证是准备子集；后续I/O定向验证计入正式窗口且保留失败尝试）；仿真命令累计4889.3250秒；逐格审计累计82.7810秒。完整正式墙钟、两次分析/最终核验、补充只读分析、封账和推送时间见time_accounting、budget_ledger与最终交付回执，不重复相加。控制器结束时所有拥有的Job Object均已关闭、active_after_cleanup=0；不依PID重用推断残留。

原准备与冻结检查命令：`.venv/Scripts/python.exe -X utf8 -B scripts/prepare_copack_eval_r9.py --check`；`.venv/Scripts/python.exe -X utf8 -B scripts/freeze_copack_eval_r9.py --check`。首次运行命令：`.venv/Scripts/python.exe -X utf8 -B scripts/run_copack_eval_r9.py --manifest configs/experiment_manifest_copack_eval_r9_phase1.json`。实际I/O修订后的原预算内续批命令：`.venv/Scripts/python.exe -X utf8 -B runs/copack_eval_r9_phase1/orchestration_revision02/run_unstarted_after_io_r9.py --manifest configs/experiment_manifest_copack_eval_r9_phase1.json --resume`。只读完整核验：`.venv/Scripts/python.exe -X utf8 -B scripts/verify_copack_eval_r9.py`。

当前没有未启动格，以上resume不能补跑失败P3，更不允许开启第二个6小时窗口；已通过格不重跑。P3若要新增尝试，需后续明确尝试政策、新attempt与累计时间保留。历史目录不可覆盖。数据、环境、源码快照、命令、manifest和审计均在总入口索引；最终交付提交及远端验证另记，避免自引用哈希。

## 下一步建议，均未执行

优先单独明确P3基线的一次新尝试政策，在同一算法/输入/预算资格下补齐最后配对，然后才生成计划十例汇总和描述bootstrap。随后讨论尾部/长作业退化以及分组P低触发率；当前不能拿平均收益替代这两个问题。CPU敏感性已有模型内效果，RAM独立效果尚无，未来应先做可核对的画像/敏感性验证，再决定压力扩展。容量16、到达8、长序列8、画像误差、实机和外部Synergy-TUNE全部NOT_RUN。本轮未自动调算法、调画像或启动这些实验，也不把结果当成论文可发表性的证明。
