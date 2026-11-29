# CAPRA-CoPack R9 首批整体效果：实际结果

正式24格中COMPLETE_PASS=23；状态={'COMPLETE_PASS': 23, 'IMPLEMENTATION_ERROR': 1}。仅全部24格通过时才称首批全部完成。主配对9/10，AUX三方完整4/4。缺失指标是空值，未将部分完成均值用作总体。

## 十个主实例

| instance | family | pair_status | Sia_mean_jct | CoPack_mean_jct | improvement_pct | Sia_p95_jct | CoPack_p95_jct | Sia_p99_jct | CoPack_p99_jct |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| N1 | newtrace | COMPLETE_PASS | 1182.0980 | 1091.0730 | 7.7003 | 2927.5332 | 2954.4367 | 3360.5336 | 3269.0637 |
| N2 | newtrace | COMPLETE_PASS | 1397.9856 | 1323.0356 | 5.3613 | 3121.2841 | 3269.6866 | 3812.7167 | 3824.9067 |
| N3 | newtrace | COMPLETE_PASS | 1154.1106 | 1087.7981 | 5.7458 | 2896.5880 | 2866.3834 | 3238.7948 | 3292.6148 |
| N4 | newtrace | COMPLETE_PASS | 1418.7359 | 1338.1609 | 5.6794 | 3297.0373 | 3294.2876 | 3548.4374 | 3726.5472 |
| N5 | newtrace | COMPLETE_PASS | 1466.2351 | 1400.5726 | 4.4783 | 3257.4879 | 3071.8380 | 3379.7238 | 3347.5871 |
| N6 | newtrace | COMPLETE_PASS | 1236.8104 | 1171.8479 | 5.2524 | 2879.9859 | 2895.3834 | 3023.7842 | 3226.7547 |
| P1 | philly | COMPLETE_PASS | 897.5641 | 781.1795 | 12.9667 | 2774.3000 | 2777.3500 | 3017.3900 | 2963.4700 |
| P2 | philly | COMPLETE_PASS | 998.7308 | 870.0385 | 12.8856 | 3013.3000 | 2988.3000 | 3220.7100 | 3194.7900 |
| P3 | philly | INCOMPLETE_PAIR | — | 707.8933 | — | — | 2783.5000 | — | 2817.4000 |
| P4 | philly | COMPLETE_PASS | 907.1923 | 799.6923 | 11.8497 | 2796.0500 | 2836.5000 | 2886.9300 | 2915.5800 |

实例等权几何汇总：{"pair_coverage": 9, "planned_pairs": 10, "wins": 9, "ties": 0, "losses": 0, "worst_improvement_pct": 4.478306519772574, "planned_ten_instance_geometric_speedup": null, "planned_ten_instance_reduction_pct": null, "conditional_completed_subset_geometric_speedup": 1.0875808948552639, "families": {"newtrace": {"complete_pairs": 6, "planned": 6, "geometric_speedup": 1.0605362337606472, "reduction_pct": 5.708077841526126, "conditional": false}, "philly": {"complete_pairs": 3, "planned": 4, "geometric_speedup": 1.1437567962114359, "reduction_pct": 12.568825530708438, "conditional": true}}, "bootstrap": null}。正百分比为降低；单格runtime seed均为0，十个输入不是十次随机种子重复。容差1e-7秒，实际秒差/百分比完整列出，数值胜负不自动称实质收益。bootstrap仅完整十对时生成，按6个newtrace/4个Philly分层抽完整实例10000次；不按作业/调度轮自举。

## 四例AUX

| instance | status | Sia_mean_JCT | AUX_mean_JCT | CoPack_mean_JCT | Sia_to_AUX_improvement_pct | Sia_to_CoPack_improvement_pct | AUX_to_CoPack_improvement_pct |
| --- | --- | --- | --- | --- | --- | --- | --- |
| N1 | COMPLETE_PASS | 1182.0980 | 1122.9605 | 1091.0730 | 5.0028 | 7.7003 | 2.8396 |
| N2 | COMPLETE_PASS | 1397.9856 | 1332.2106 | 1323.0356 | 4.7050 | 5.3613 | 0.6887 |
| P1 | COMPLETE_PASS | 897.5641 | 818.9487 | 781.1795 | 8.7587 | 12.9667 | 4.6119 |
| P2 | COMPLETE_PASS | 998.7308 | 894.0000 | 870.0385 | 10.4864 | 12.8856 | 2.6803 |

AUX为真实SmartGpuStage+唯一F节点内优化，固定本轮stable reference节点；不是fast F-only改名。仅四例提供受控解释，差值不强行当精确组件因果比例，不外推其余六例。若AUX接近CoPack，节点内优化可能解释主要收益；否则还需结合GPU/放置/恢复轨迹。

## 全24格状态

| index | instance | method | expected | arrived | completed | censored | status | reason | mean_jct | decision_P95 | total_recovery |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | N1 | SIA-SMART-P | 80 | 80 | 80 | 0 | COMPLETE_PASS | ALL_COMPLETE | 1182.0980 | 0.1095 | 19650.0000 |
| 2 | N1 | CAPRA-CoPack | 80 | 80 | 80 | 0 | COMPLETE_PASS | ALL_COMPLETE | 1091.0730 | 0.1673 | 19055.0000 |
| 3 | P1 | CAPRA-CoPack | 78 | 78 | 78 | 0 | COMPLETE_PASS | ALL_COMPLETE | 781.1795 | 0.1053 | 13490.0000 |
| 4 | P1 | SIA-SMART-P | 78 | 78 | 78 | 0 | COMPLETE_PASS | ALL_COMPLETE | 897.5641 | 0.0478 | 15115.0000 |
| 5 | N2 | SIA-SMART-P | 80 | 80 | 80 | 0 | COMPLETE_PASS | ALL_COMPLETE | 1397.9856 | 0.1051 | 17420.0000 |
| 6 | N2 | CAPRA-CoPack | 80 | 80 | 80 | 0 | COMPLETE_PASS | ALL_COMPLETE | 1323.0356 | 0.1589 | 16205.0000 |
| 7 | P2 | CAPRA-CoPack | 78 | 78 | 78 | 0 | COMPLETE_PASS | ALL_COMPLETE | 870.0385 | 0.1496 | 14360.0000 |
| 8 | P2 | SIA-SMART-P | 78 | 78 | 78 | 0 | COMPLETE_PASS | ALL_COMPLETE | 998.7308 | 0.0674 | 16015.0000 |
| 9 | N3 | SIA-SMART-P | 80 | 80 | 80 | 0 | COMPLETE_PASS | ALL_COMPLETE | 1154.1106 | 0.1005 | 19130.0000 |
| 10 | N3 | CAPRA-CoPack | 80 | 80 | 80 | 0 | COMPLETE_PASS | ALL_COMPLETE | 1087.7981 | 0.1471 | 17730.0000 |
| 11 | P3 | CAPRA-CoPack | 75 | 75 | 75 | 0 | COMPLETE_PASS | ALL_COMPLETE | 707.8933 | 0.1068 | 13720.0000 |
| 12 | P3 | SIA-SMART-P | 75 | 17 | 15 | 60 | IMPLEMENTATION_ERROR | IMPLEMENTATION_ERROR | — | — | — |
| 13 | N4 | SIA-SMART-P | 80 | 80 | 80 | 0 | COMPLETE_PASS | ALL_COMPLETE | 1418.7359 | 0.1094 | 18275.0000 |
| 14 | N4 | CAPRA-CoPack | 80 | 80 | 80 | 0 | COMPLETE_PASS | ALL_COMPLETE | 1338.1609 | 0.1657 | 17165.0000 |
| 15 | P4 | CAPRA-CoPack | 78 | 78 | 78 | 0 | COMPLETE_PASS | ALL_COMPLETE | 799.6923 | 0.0988 | 15125.0000 |
| 16 | P4 | SIA-SMART-P | 78 | 78 | 78 | 0 | COMPLETE_PASS | ALL_COMPLETE | 907.1923 | 0.0464 | 16605.0000 |
| 17 | N5 | SIA-SMART-P | 80 | 80 | 80 | 0 | COMPLETE_PASS | ALL_COMPLETE | 1466.2351 | 0.0997 | 17450.0000 |
| 18 | N5 | CAPRA-CoPack | 80 | 80 | 80 | 0 | COMPLETE_PASS | ALL_COMPLETE | 1400.5726 | 0.1547 | 16535.0000 |
| 19 | N6 | CAPRA-CoPack | 80 | 80 | 80 | 0 | COMPLETE_PASS | ALL_COMPLETE | 1171.8479 | 0.1645 | 18095.0000 |
| 20 | N6 | SIA-SMART-P | 80 | 80 | 80 | 0 | COMPLETE_PASS | ALL_COMPLETE | 1236.8104 | 0.1065 | 18525.0000 |
| 21 | N1 | SIA-SMART-AUX | 80 | 80 | 80 | 0 | COMPLETE_PASS | ALL_COMPLETE | 1122.9605 | 0.1201 | 19140.0000 |
| 22 | P1 | SIA-SMART-AUX | 78 | 78 | 78 | 0 | COMPLETE_PASS | ALL_COMPLETE | 818.9487 | 0.0545 | 13815.0000 |
| 23 | N2 | SIA-SMART-AUX | 80 | 80 | 80 | 0 | COMPLETE_PASS | ALL_COMPLETE | 1332.2106 | 0.1011 | 16270.0000 |
| 24 | P2 | SIA-SMART-AUX | 78 | 78 | 78 | 0 | COMPLETE_PASS | ALL_COMPLETE | 894.0000 | 0.0693 | 14190.0000 |

## 机制和个体

| instance | method | nonempty | P_COMPLETE | P_wins | G_wins | P_max_requests | P_max_combinations | decision_P95 | decision_max |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| N1 | SIA-SMART-P | 414 | — | — | — | — | — | 0.1095 | 0.1786 |
| N1 | CAPRA-CoPack | 409 | 409 | 3 | 439 | 18 | 32 | 0.1673 | 0.2517 |
| P1 | CAPRA-CoPack | 401 | 401 | 1 | 492 | 14 | 16 | 0.1053 | 0.1924 |
| P1 | SIA-SMART-P | 424 | — | — | — | — | — | 0.0478 | 0.1226 |
| N2 | SIA-SMART-P | 399 | — | — | — | — | — | 0.1051 | 0.1674 |
| N2 | CAPRA-CoPack | 403 | 403 | 3 | 417 | 18 | 32 | 0.1589 | 0.3295 |
| P2 | CAPRA-CoPack | 379 | 379 | 5 | 473 | 16 | 16 | 0.1496 | 0.2674 |
| P2 | SIA-SMART-P | 402 | — | — | — | — | — | 0.0674 | 0.1995 |
| N3 | SIA-SMART-P | 428 | — | — | — | — | — | 0.1005 | 0.1457 |
| N3 | CAPRA-CoPack | 419 | 419 | 2 | 440 | 16 | 32 | 0.1471 | 0.3119 |
| P3 | CAPRA-CoPack | 423 | 423 | 1 | 486 | 12 | 8 | 0.1068 | 0.2024 |
| P3 | SIA-SMART-P | 120 | — | — | — | — | — | 0.0398 | 0.1061 |
| N4 | SIA-SMART-P | 387 | — | — | — | — | — | 0.1094 | 0.1636 |
| N4 | CAPRA-CoPack | 380 | 380 | 2 | 393 | 16 | 24 | 0.1657 | 0.2457 |
| P4 | CAPRA-CoPack | 434 | 434 | 5 | 492 | 12 | 16 | 0.0988 | 0.1954 |
| P4 | SIA-SMART-P | 459 | — | — | — | — | — | 0.0464 | 0.1081 |
| N5 | SIA-SMART-P | 483 | — | — | — | — | — | 0.0997 | 0.2173 |
| N5 | CAPRA-CoPack | 478 | 478 | 2 | 488 | 20 | 32 | 0.1547 | 0.3001 |
| N6 | CAPRA-CoPack | 430 | 430 | 7 | 447 | 16 | 16 | 0.1645 | 0.2449 |
| N6 | SIA-SMART-P | 435 | — | — | — | — | — | 0.1065 | 0.1536 |
| N1 | SIA-SMART-AUX | 413 | — | — | — | — | — | 0.1201 | 0.2462 |
| P1 | SIA-SMART-AUX | 400 | — | — | — | — | — | 0.0545 | 0.1309 |
| N2 | SIA-SMART-AUX | 402 | — | — | — | — | — | 0.1011 | 0.1670 |
| P2 | SIA-SMART-AUX | 379 | — | — | — | — | — | 0.0693 | 0.1825 |

| instance | case | job | application | requested_GPUs | Sia_JCT | CoPack_JCT | delta_JCT | delta_waiting | delta_training | delta_recovery |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| N1 | worst | bert-121 | bert | 8 | 965.3337 | 1442.3337 | 477.0000 | 0.0000 | 117.0000 | 360.0000 |
| N1 | best | cifar10-132 | cifar10 | 6 | 750.3334 | 400.3334 | -350.0000 | 0.0000 | -300.0000 | -50.0000 |
| N2 | worst | deepspeech2-44 | deepspeech2 | 6 | 2829.3367 | 3996.3367 | 1167.0000 | 0.0000 | 1242.0000 | -75.0000 |
| N2 | best | deepspeech2-41 | deepspeech2 | 6 | 3953.3368 | 2766.3368 | -1187.0000 | 0.0000 | -1012.0000 | -175.0000 |
| N3 | worst | deepspeech2-61 | deepspeech2 | 8 | 2764.3361 | 3125.3361 | 361.0000 | 0.0000 | 311.0000 | 50.0000 |
| N3 | best | cifar10-11 | cifar10 | 4 | 991.3379 | 663.3379 | -328.0000 | 0.0000 | -128.0000 | -200.0000 |
| N4 | worst | deepspeech2-19 | deepspeech2 | 6 | 3405.3375 | 3806.3375 | 401.0000 | 0.0000 | 376.0000 | 25.0000 |
| N4 | best | deepspeech2-87 | deepspeech2 | 6 | 3127.3355 | 2686.3355 | -441.0000 | 0.0000 | -291.0000 | -150.0000 |
| N5 | worst | deepspeech2-104 | deepspeech2 | 6 | 2819.3344 | 3604.3344 | 785.0000 | 0.0000 | 610.0000 | 175.0000 |
| N5 | best | deepspeech2-102 | deepspeech2 | 6 | 3505.3345 | 2900.3345 | -605.0000 | 0.0000 | -505.0000 | -100.0000 |
| N6 | worst | deepspeech2-40 | deepspeech2 | 6 | 2862.3366 | 3307.3366 | 445.0000 | 0.0000 | 395.0000 | 50.0000 |
| N6 | best | deepspeech2-103 | deepspeech2 | 6 | 3296.3342 | 2705.3342 | -591.0000 | 0.0000 | -441.0000 | -150.0000 |
| P1 | worst | deepspeech2-96 | deepspeech2 | 6 | 2711.0000 | 3340.0000 | 629.0000 | 0.0000 | 479.0000 | 150.0000 |
| P1 | best | cifar10-140 | cifar10 | 6 | 824.0000 | 449.0000 | -375.0000 | 0.0000 | -275.0000 | -100.0000 |
| P2 | worst | deepspeech2-102 | deepspeech2 | 8 | 2995.0000 | 3636.0000 | 641.0000 | 0.0000 | 541.0000 | 100.0000 |
| P2 | best | deepspeech2-108 | deepspeech2 | 8 | 3434.0000 | 2909.0000 | -525.0000 | 0.0000 | -450.0000 | -75.0000 |
| P4 | worst | deepspeech2-88 | deepspeech2 | 6 | 2772.0000 | 2951.0000 | 179.0000 | 0.0000 | 54.0000 | 125.0000 |
| P4 | best | cifar10-84 | cifar10 | 6 | 782.0000 | 426.0000 | -356.0000 | 0.0000 | -206.0000 | -150.0000 |

每类GPU的同轮候选活跃/被选数及应用组成在composition_*.csv；活跃计数指可在该GPU训练的候选池，同一作业可同时属于三类型候选池，不能相加为独立作业。实际成员/节点配额在原始日志和node_quotas_*.csv。quota相对比例变化按应用、池/精评/预算状态、G内层赢家及嵌套耗时见mechanisms.json。GPU/CPU/RAM占用是模拟分配额度，不是硬件GPU/SM/CPU利用率；RAM是主机内存。sumrho不称samples/s。真实恢复总量来自执行片段，未累计候选预测delay冒充恢复。完整decision包含必要快照，proxy/exact属于P内嵌，不能重复相加；另给占60秒周期比。每个完整配对仅按预定差值选最好和最差作业，轨迹仅查已有日志。75–80作业的P99由少数最慢作业主导，不宣称稳定尾部优化。

## 可信范围与下一步

固定R8算法完整系统与适配Smart-P比较；收益不全部归因于R8画像分组。R8保护同状态Phi比较，不保证未来GPU、batch、等待或JCT不退化。Original是公开模板映射与假设，不是新硬件测量；所有输入保留原时间和名称，仅含三类实际应用，ImageNet=0。无法证明全部未参与过设计，称算法冻结后的新增评估负载，不宣称严格holdout或独立生产观测。

主比较不足十对，计划十例总体指标与bootstrap留空；条件性已完成子集不能代替完整计划。优先按未启动清单在原预算内显式resume；部分/超时格不自动重试。

时间账本（秒）：{"preparation_elapsed_seconds": 1934.6164744999842, "validation_controlled_seconds": 157.95200000004843, "simulation_controlled_seconds": 4889.325000000012, "audit_controlled_seconds": 82.78100000001723, "formal_elapsed_seconds": 5300.2179999999935, "task_elapsed_seconds": 7234.834474499978, "analysis_worker_elapsed_seconds": 30.530999999959022}。准备及验证/正式/逐格审计/分析分别记录，原validation是准备子集；新增I/O定向验证0.609秒位于正式窗口，包含在验证总量中；正式包含sim/audit/分析，不能重复相加。执行源码提交f283858fb775bf836b3383870c4f6d712f537451；算法起点513f17245cb94c1a1c7cf7cdda264588606a2f51；交付提交另见Git与推送回执，防止循环哈希。旧版本保留。

复现/检查：`.venv/Scripts/python.exe -X utf8 -B scripts/prepare_copack_eval_r9.py --check`；`.venv/Scripts/python.exe -X utf8 -B scripts/freeze_copack_eval_r9.py --check`。正式入口：`.venv/Scripts/python.exe -X utf8 -B scripts/run_copack_eval_r9.py --manifest configs/experiment_manifest_copack_eval_r9_phase1.json`；续批加`--resume`，仅未启动格且原预算未过期，不能从round恢复或开启第二个6小时。只读核验：`.venv/Scripts/python.exe -X utf8 -B scripts/verify_copack_eval_r9.py`。本次封账后未启动格和部分格详见remaining_cells.json；失败/超时新尝试需后续明确政策。

具体的收益归因边界、RAM零直接增益、分组P低胜出率、尾部退化、I/O续批版本与实际命令，见[证据解释](CAPRA_COPACK_EVAL_R9_PHASE1_INTERPRETATION.md)及[进度I/O故障](CAPRA_COPACK_EVAL_R9_IO_CONTINUATION.md)。
