# CAPRA-CoPack R8：结果与独立证据

本轮有效新格 8/8，历史合格 16/16。表中空值表示没有符合80/80及完整独立审计标准的总体证据。完整分组采用固定256池、top4精评、P新增请求<=24、<=64组合；完整G、一次GPU及一次commit保持。

## 八格完成状态

| scenario | method | completed | arrived | censored | audit | execution_status | mean_jct | p95_jct | reason |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| saturn7_dense05_original | CAPRA-CoPack | 80 | 80 | 0 | PASS | COMPLETE | 914.425 | 2665.850 | ALL_COMPLETE |
| saturn7_dense05_original | CAPRA-CoPack-Shape | 80 | 80 | 0 | PASS | COMPLETE | 914.425 | 2665.850 | ALL_COMPLETE |
| saturn7_dense05_cm | CAPRA-CoPack | 80 | 80 | 0 | PASS | COMPLETE | 903.125 | 2361.525 | ALL_COMPLETE |
| saturn7_dense05_cm | CAPRA-CoPack-Shape | 80 | 80 | 0 | PASS | COMPLETE | 912.188 | 2361.525 | ALL_COMPLETE |
| saturn8_dense05_original | CAPRA-CoPack | 80 | 80 | 0 | PASS | COMPLETE | 1098.425 | 3160.250 | ALL_COMPLETE |
| saturn8_dense05_original | CAPRA-CoPack-Shape | 80 | 80 | 0 | PASS | COMPLETE | 1098.425 | 3160.250 | ALL_COMPLETE |
| saturn8_dense05_cm | CAPRA-CoPack | 80 | 80 | 0 | PASS | COMPLETE | 1014.050 | 2720.250 | ALL_COMPLETE |
| saturn8_dense05_cm | CAPRA-CoPack-Shape | 80 | 80 | 0 | PASS | COMPLETE | 1014.050 | 2720.250 | ALL_COMPLETE |

## 含历史对照的主表

| scenario | method | result_origin | qualification | completed | mean_jct | median_jct | p95_jct | p99_jct | makespan |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| saturn7_dense05_original | CAPRA-Direct-G | REUSED_R7 | ELIGIBLE | 80 | 921.550 | 724.750 | 2673.425 | 3839.620 | 11716.000 |
| saturn7_dense05_original | SIA-SMART-P | REUSED_R4 | ELIGIBLE | 80 | 1012.100 | 830.000 | 2672.050 | 3760.330 | 11902.000 |
| saturn7_dense05_original | CAPRA-FK | REUSED_R4 | ELIGIBLE | 80 | 926.525 | 784.750 | 2665.850 | 3748.980 | 11716.000 |
| saturn7_dense05_original | CAPRA-FKR | REUSED_R4 | ELIGIBLE | 80 | 920.688 | 741.250 | 2673.425 | 3704.240 | 11716.000 |
| saturn7_dense05_cm | CAPRA-Direct-G | REUSED_R7 | ELIGIBLE | 80 | 893.850 | 776.750 | 2353.100 | 2917.010 | 11716.000 |
| saturn7_dense05_cm | SIA-SMART-P | REUSED_R4 | ELIGIBLE | 80 | 1012.100 | 830.000 | 2672.050 | 3760.330 | 11902.000 |
| saturn7_dense05_cm | CAPRA-FK | REUSED_R4 | ELIGIBLE | 80 | 922.925 | 771.000 | 2360.300 | 3256.690 | 11716.000 |
| saturn7_dense05_cm | CAPRA-FKR | REUSED_R4 | ELIGIBLE | 80 | 909.850 | 766.500 | 2347.850 | 3152.410 | 11716.000 |
| saturn8_dense05_original | CAPRA-Direct-G | REUSED_R7 | ELIGIBLE | 80 | 1120.675 | 891.500 | 3186.800 | 4397.315 | 11671.000 |
| saturn8_dense05_original | SIA-SMART-P | REUSED_R4 | ELIGIBLE | 80 | 1138.888 | 869.500 | 3359.500 | 4329.720 | 11857.000 |
| saturn8_dense05_original | CAPRA-FK | REUSED_R4 | ELIGIBLE | 80 | 1109.912 | 897.500 | 3113.450 | 4176.055 | 11671.000 |
| saturn8_dense05_original | CAPRA-FKR | REUSED_R4 | ELIGIBLE | 80 | 1124.625 | 874.250 | 3089.700 | 4601.485 | 11671.000 |
| saturn8_dense05_cm | CAPRA-Direct-G | REUSED_R7 | ELIGIBLE | 80 | 999.612 | 799.000 | 2766.900 | 3595.125 | 11671.000 |
| saturn8_dense05_cm | SIA-SMART-P | REUSED_R4 | ELIGIBLE | 80 | 1138.888 | 869.500 | 3359.500 | 4329.720 | 11857.000 |
| saturn8_dense05_cm | CAPRA-FK | REUSED_R4 | ELIGIBLE | 80 | 1027.987 | 850.250 | 2776.250 | 3525.695 | 11671.000 |
| saturn8_dense05_cm | CAPRA-FKR | REUSED_R4 | ELIGIBLE | 80 | 1004.750 | 791.750 | 2743.950 | 3492.835 | 11671.000 |
| saturn7_dense05_original | CAPRA-CoPack | NEW_EXECUTION_R8 | VALID | 80 | 914.425 | 714.750 | 2665.850 | 3743.610 | 11716.000 |
| saturn7_dense05_original | CAPRA-CoPack-Shape | NEW_EXECUTION_R8 | VALID | 80 | 914.425 | 714.750 | 2665.850 | 3743.610 | 11716.000 |
| saturn7_dense05_cm | CAPRA-CoPack | NEW_EXECUTION_R8 | VALID | 80 | 903.125 | 733.750 | 2361.525 | 3484.290 | 11716.000 |
| saturn7_dense05_cm | CAPRA-CoPack-Shape | NEW_EXECUTION_R8 | VALID | 80 | 912.188 | 749.750 | 2361.525 | 3484.580 | 11716.000 |
| saturn8_dense05_original | CAPRA-CoPack | NEW_EXECUTION_R8 | VALID | 80 | 1098.425 | 856.000 | 3160.250 | 4331.745 | 11671.000 |
| saturn8_dense05_original | CAPRA-CoPack-Shape | NEW_EXECUTION_R8 | VALID | 80 | 1098.425 | 856.000 | 3160.250 | 4331.745 | 11671.000 |
| saturn8_dense05_cm | CAPRA-CoPack | NEW_EXECUTION_R8 | VALID | 80 | 1014.050 | 834.000 | 2720.250 | 3575.375 | 11671.000 |
| saturn8_dense05_cm | CAPRA-CoPack-Shape | NEW_EXECUTION_R8 | VALID | 80 | 1014.050 | 834.000 | 2720.250 | 3575.375 | 11671.000 |

## 平均JCT改进，正值为降低

| scenario | method | baseline | mean_JCT_improvement_percent | p95_improvement_percent | state |
| --- | --- | --- | --- | --- | --- |
| saturn7_dense05_original | CAPRA-CoPack | CAPRA-Direct-G | 0.773 | 0.283 | VALID |
| saturn7_dense05_original | CAPRA-CoPack | CAPRA-FK | 1.306 | 0.000 | VALID |
| saturn7_dense05_original | CAPRA-CoPack | CAPRA-FKR | 0.680 | 0.283 | VALID |
| saturn7_dense05_original | CAPRA-CoPack | SIA-SMART-P | 9.651 | 0.232 | VALID |
| saturn7_dense05_original | CAPRA-CoPack | CAPRA-CoPack-Shape | 0.000 | 0.000 | VALID |
| saturn7_dense05_original | CAPRA-CoPack-Shape | CAPRA-Direct-G | 0.773 | 0.283 | VALID |
| saturn7_dense05_original | CAPRA-CoPack-Shape | CAPRA-FK | 1.306 | 0.000 | VALID |
| saturn7_dense05_original | CAPRA-CoPack-Shape | CAPRA-FKR | 0.680 | 0.283 | VALID |
| saturn7_dense05_original | CAPRA-CoPack-Shape | SIA-SMART-P | 9.651 | 0.232 | VALID |
| saturn7_dense05_cm | CAPRA-CoPack | CAPRA-Direct-G | -1.038 | -0.358 | VALID |
| saturn7_dense05_cm | CAPRA-CoPack | CAPRA-FK | 2.145 | -0.052 | VALID |
| saturn7_dense05_cm | CAPRA-CoPack | CAPRA-FKR | 0.739 | -0.582 | VALID |
| saturn7_dense05_cm | CAPRA-CoPack | SIA-SMART-P | 10.767 | 11.621 | VALID |
| saturn7_dense05_cm | CAPRA-CoPack | CAPRA-CoPack-Shape | 0.993 | 0.000 | VALID |
| saturn7_dense05_cm | CAPRA-CoPack-Shape | CAPRA-Direct-G | -2.052 | -0.358 | VALID |
| saturn7_dense05_cm | CAPRA-CoPack-Shape | CAPRA-FK | 1.163 | -0.052 | VALID |
| saturn7_dense05_cm | CAPRA-CoPack-Shape | CAPRA-FKR | -0.257 | -0.582 | VALID |
| saturn7_dense05_cm | CAPRA-CoPack-Shape | SIA-SMART-P | 9.872 | 11.621 | VALID |
| saturn8_dense05_original | CAPRA-CoPack | CAPRA-Direct-G | 1.985 | 0.833 | VALID |
| saturn8_dense05_original | CAPRA-CoPack | CAPRA-FK | 1.035 | -1.503 | VALID |
| saturn8_dense05_original | CAPRA-CoPack | CAPRA-FKR | 2.330 | -2.283 | VALID |
| saturn8_dense05_original | CAPRA-CoPack | SIA-SMART-P | 3.553 | 5.931 | VALID |
| saturn8_dense05_original | CAPRA-CoPack | CAPRA-CoPack-Shape | 0.000 | 0.000 | VALID |
| saturn8_dense05_original | CAPRA-CoPack-Shape | CAPRA-Direct-G | 1.985 | 0.833 | VALID |
| saturn8_dense05_original | CAPRA-CoPack-Shape | CAPRA-FK | 1.035 | -1.503 | VALID |
| saturn8_dense05_original | CAPRA-CoPack-Shape | CAPRA-FKR | 2.330 | -2.283 | VALID |
| saturn8_dense05_original | CAPRA-CoPack-Shape | SIA-SMART-P | 3.553 | 5.931 | VALID |
| saturn8_dense05_cm | CAPRA-CoPack | CAPRA-Direct-G | -1.444 | 1.686 | VALID |
| saturn8_dense05_cm | CAPRA-CoPack | CAPRA-FK | 1.356 | 2.017 | VALID |
| saturn8_dense05_cm | CAPRA-CoPack | CAPRA-FKR | -0.926 | 0.864 | VALID |
| saturn8_dense05_cm | CAPRA-CoPack | SIA-SMART-P | 10.961 | 19.028 | VALID |
| saturn8_dense05_cm | CAPRA-CoPack | CAPRA-CoPack-Shape | 0.000 | 0.000 | VALID |
| saturn8_dense05_cm | CAPRA-CoPack-Shape | CAPRA-Direct-G | -1.444 | 1.686 | VALID |
| saturn8_dense05_cm | CAPRA-CoPack-Shape | CAPRA-FK | 1.356 | 2.017 | VALID |
| saturn8_dense05_cm | CAPRA-CoPack-Shape | CAPRA-FKR | -0.926 | 0.864 | VALID |
| saturn8_dense05_cm | CAPRA-CoPack-Shape | SIA-SMART-P | 10.961 | 19.028 | VALID |

## 构造、选择与开销

| scenario | method | P_COMPLETE | P_selected | rounds | max_P_requests | max_combinations | pure_node_migrations | placement_over5 | decision_P95 | P_P95 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| saturn7_dense05_original | CAPRA-CoPack | 195 | 9 | 200 | 22 | 64 | 9 | 0 | 0.412 | 0.109 |
| saturn7_dense05_original | CAPRA-CoPack-Shape | 195 | 9 | 200 | 22 | 64 | 9 | 0 | 0.377 | 0.090 |
| saturn7_dense05_cm | CAPRA-CoPack | 195 | 8 | 200 | 20 | 32 | 8 | 0 | 0.401 | 0.102 |
| saturn7_dense05_cm | CAPRA-CoPack-Shape | 195 | 7 | 200 | 20 | 32 | 8 | 0 | 0.380 | 0.087 |
| saturn8_dense05_original | CAPRA-CoPack | 195 | 10 | 197 | 20 | 32 | 14 | 0 | 0.471 | 0.135 |
| saturn8_dense05_original | CAPRA-CoPack-Shape | 195 | 10 | 197 | 20 | 32 | 14 | 0 | 0.445 | 0.107 |
| saturn8_dense05_cm | CAPRA-CoPack | 195 | 14 | 197 | 20 | 32 | 23 | 0 | 0.476 | 0.130 |
| saturn8_dense05_cm | CAPRA-CoPack-Shape | 195 | 14 | 197 | 20 | 32 | 23 | 0 | 0.451 | 0.109 |

每格的全部P状态、G内部winner、请求/冷调用/命中、池覆盖/截断和完整decision median/P95/P99/max在 analysis/mechanisms.json；逐轮评分恒等式及新恢复费用差在 round_metrics_*.csv。L=sumrho-Phi是180秒评分窗口内的损失量，不是实际恢复秒。GPU/G/P/commit与必要快照开销分开；proxy/exact为P内嵌，不能重复相加。所有实际5秒超限及P失败位置保留原日志；协作预算不保证硬实时。

## 固定机制案例和正反轨迹

| name | round | actual_winner | P_candidate_is_actual | deltaPhi | deltaR | has_CPU_below_and_above | has_RAM_below_and_above | resources |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| max_deltaPhi | 44 | P | True | 0.721 | 0.200 | False | False | runs/copack_r8/analysis/cases/saturn7_dense05_original/max_deltaPhi_resources.csv |
| — | — | — | — | — | — | — | — | — |
| max_deltaPhi | 44 | P | True | 0.721 | 0.200 | False | False | runs/copack_r8/analysis/cases/saturn7_dense05_cm/max_deltaPhi_resources.csv |
| — | — | — | — | — | — | — | — | — |
| max_deltaPhi | 122 | P | True | 1.250 | 0.000 | False | False | runs/copack_r8/analysis/cases/saturn8_dense05_original/max_deltaPhi_resources.csv |
| — | — | — | — | — | — | — | — | — |
| max_deltaPhi | 115 | P | True | 1.314 | 0.000 | True | True | runs/copack_r8/analysis/cases/saturn8_dense05_cm/max_deltaPhi_resources.csv |
| — | — | — | — | — | — | — | — | — |

| scenario | case | job | CoPack_JCT | Shape_JCT | Shape_minus_CoPack | trajectory |
| --- | --- | --- | --- | --- | --- | --- |
| saturn7_dense05_original | most_favorable | bert-103 | 1032.500 | 1032.500 | 0.000 | runs/copack_r8/analysis/job_trajectories_saturn7_dense05_original.csv |
| saturn7_dense05_original | most_unfavorable | bert-103 | 1032.500 | 1032.500 | 0.000 | runs/copack_r8/analysis/job_trajectories_saturn7_dense05_original.csv |
| saturn7_dense05_cm | most_favorable | cifar10-90 | 1272.500 | 1507.500 | 235.000 | runs/copack_r8/analysis/job_trajectories_saturn7_dense05_cm.csv |
| saturn7_dense05_cm | most_unfavorable | cifar10-136 | 573.500 | 484.500 | -89.000 | runs/copack_r8/analysis/job_trajectories_saturn7_dense05_cm.csv |
| saturn8_dense05_original | most_favorable | bert-129 | 1052.000 | 1052.000 | 0.000 | runs/copack_r8/analysis/job_trajectories_saturn8_dense05_original.csv |
| saturn8_dense05_original | most_unfavorable | bert-129 | 1052.000 | 1052.000 | 0.000 | runs/copack_r8/analysis/job_trajectories_saturn8_dense05_original.csv |
| saturn8_dense05_cm | most_favorable | bert-129 | 977.000 | 977.000 | 0.000 | runs/copack_r8/analysis/job_trajectories_saturn8_dense05_cm.csv |
| saturn8_dense05_cm | most_unfavorable | bert-129 | 977.000 | 977.000 | 0.000 | runs/copack_r8/analysis/job_trajectories_saturn8_dense05_cm.csv |

资源案例表是明确标识的P候选，只有P胜出才是实际提交。逐作业列出GPU、参考CPU/RAM、联合q0、精评CPU/RAM/rho及真实delay，节点总表核对容量。参考以下和以上使用可支持资源互补机会，不把CPU归属解释为可追踪捐赠，不把条件CPU/RAM增益相加。top4候选及精评变化保留逐轮P.types.ranked/exact。未出现的固定案例为NONE，不增加离线搜索。

## 结论边界与下一步

- saturn7_dense05_original：CoPack相对G +0.773%，相对Shape +0.000%。两个预筛接近，画像排序的额外价值尚未证明。
- saturn7_dense05_cm：CoPack相对G -1.038%，相对Shape +0.993%。本场景未证明完整分组的额外JCT收益。
- saturn8_dense05_original：CoPack相对G +1.985%，相对Shape +0.000%。两个预筛接近，画像排序的额外价值尚未证明。
- saturn8_dense05_cm：CoPack相对G -1.444%，相对Shape +0.000%。本场景未证明完整分组的额外JCT收益。

应先依据两个小枚举和固定三状态区分：池截断/粗链/top4遗漏、原分配器兑现、恢复代价抵消，或当前状态缺少机会。瞬时Phi提升不保证后续JCT；P因时间未完成时应检查阶段开销，不能说场景无机会。本轮不调参数或扩场景。

这些场景用于开发，本轮是80作业、单种子原场景回归，CM是构造响应画像。不能推断真实机器、大规模扩展性、统计显著性或可发表性。历史墙钟仅作注明环境的参考。原始sumrho和评分变化只是机制证据，完整训练账本和JCT才检验闭环结果。

## 时间与版本

可计量代码准备 751.3 秒（从第一份R8准备脚本文件创建计起；更早静态阅读未完整计时）。报告生成时绝对执行窗口已用 2318.1/5400 秒。最终实际用量见budget_ledger.json和交付封存回执；不重置起点。

实际执行源码HEAD：984e3f858c2481296e78e7899560227eb5d367a0。R7交付基线：ef89576c224aeeaeaea71428f1c368697009b6f6；历史R7执行d32239aa088727bfa75232322e24859fcc152679。代码快照和输入哈希见冻结manifest。旧版本保持，未推送。

复现使用 docs/CAPRA_COPACK_R8_DESIGN.md 的命令；已有结果不覆盖，重跑需新授权输出与新预算。本轮源码/manifest冻结修订、验证命令、八格Owned生命周期、原始stdout/events、独立审计与退出原因均可从总入口定位。

## 最终机制判读

CoPack相对G为两个Original改善、两个CM退化；相对Shape三个场景完全相同，仅S7 CM平均JCT改善0.99%。不能据此宣称画像预筛总体有效。尤其S8 Original所有P胜出均无原始sumrho提升，收益主要来自评分中恢复损失减少；CM退化的实际等待/训练/恢复账本分解和因果限制见[机制证据补充](CAPRA_COPACK_R8_MECHANISM_EVIDENCE.md)。全部P均按时完成，未因为收益不理想追加任何实验。
