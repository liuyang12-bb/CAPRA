# CAPRA-CoPack R8：机制、验证与证据补充

## 两个有限小枚举

| fixture | method | layouts | node_requests | oracle_best | G_phi | P_phi | actual_phi | gap | winner |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| A_fragmentation | CAPRA-CoPack | 6 | 12 | 3.6111 | 3.6111 | 3.6111 | 3.6111 | 0.0000 | G |
| A_fragmentation | CAPRA-CoPack-Shape | 6 | 12 | 3.6111 | 3.6111 | 3.6111 | 3.6111 | 0.0000 | G |
| B_multimember | CAPRA-CoPack | 14 | 28 | 4.7100 | 4.7100 | 4.7100 | 4.7100 | 0.0000 | G |
| B_multimember | CAPRA-CoPack-Shape | 14 | 28 | 4.7100 | 4.7100 | 4.7100 | 4.7100 | 0.0000 | G |

A枚举6个完整有序可启动布局，B枚举14个；布局枚举本身40个节点请求，加上两fixture中CoPack/Shape的完整G（含K）与P执行，全部相关请求（含命中）共134次，低于256上限。原tests_receipt中的40专指枚举计数，完整调用账见analysis/small_enumeration_full_cost.json。两个诊断都把实际G配额加入已知候选，原分配器穷举布局的最好Phi未超过G；CoPack/Shape也都达到该已见最好值。这验证覆盖与流程，不证明所有状态没有机会，也不是全局CPU/RAM最优性或完整JCT实验。具体多成员与碎片布局保留每一项原始分配。

## 三个固定历史状态

| state | method | G_archived_equal | status | winner | G_phi | P_phi | delta_phi | delta_sumrho | requests |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| saturn7_dense05_cm_r83 | CAPRA-CoPack | True | P_COMPLETE | G | 6.8378 | 6.8378 | 0.0000 | 0.0000 | 10 |
| saturn7_dense05_cm_r83 | CAPRA-CoPack-Shape | True | P_COMPLETE | G | 6.8378 | 6.8378 | 0.0000 | 0.0000 | 10 |
| saturn8_dense05_cm_r105 | CAPRA-CoPack | True | P_COMPLETE | P | 18.8239 | 19.3686 | 0.5446 | 0.8733 | 20 |
| saturn8_dense05_cm_r105 | CAPRA-CoPack-Shape | True | P_COMPLETE | P | 18.8239 | 19.3686 | 0.5446 | 0.8733 | 20 |
| saturn8_dense05_cm_r108 | CAPRA-CoPack | True | P_COMPLETE | G | 19.0712 | 19.0712 | 0.0000 | 0.0000 | 20 |
| saturn8_dense05_cm_r108 | CAPRA-CoPack-Shape | True | P_COMPLETE | G | 19.0712 | 19.0712 | 0.0000 | 0.0000 | 20 |

这里只重建纯放置输入，未恢复完整Job或计算这些状态的整体JCT。若两种方法得到相同候选，不能把该状态的收益归因于画像预筛；S8 CM105说明完整分组确有实际净评分机会，同时需要正式闭环来判断收益能否兑现。其余状态以及小枚举没有额外收益也照常保留。

## 代理与精评以及恢复成本

| scenario | method | P_complete | positive_deltaPhi | P_selected | type_top4_states | proxy_first_not_exact_best | raw_gain_not_net_gain |
| --- | --- | --- | --- | --- | --- | --- | --- |
| saturn7_dense05_original | CAPRA-CoPack | 195 | 9 | 9 | 585 | 5 | 0 |
| saturn7_dense05_original | CAPRA-CoPack-Shape | 195 | 9 | 9 | 585 | 24 | 0 |
| saturn7_dense05_cm | CAPRA-CoPack | 195 | 8 | 8 | 585 | 3 | 0 |
| saturn7_dense05_cm | CAPRA-CoPack-Shape | 195 | 7 | 7 | 585 | 21 | 0 |
| saturn8_dense05_original | CAPRA-CoPack | 195 | 10 | 10 | 585 | 0 | 0 |
| saturn8_dense05_original | CAPRA-CoPack-Shape | 195 | 10 | 10 | 585 | 18 | 0 |
| saturn8_dense05_cm | CAPRA-CoPack | 195 | 14 | 14 | 585 | 2 | 0 |
| saturn8_dense05_cm | CAPRA-CoPack-Shape | 195 | 14 | 14 | 585 | 25 | 0 |

“proxy_first_not_exact_best”是在已精评top4内按原完整比较规则折叠所得最好者与代理首位不同的次数，不能解释为池内其余候选的精评排名。代理不是精评下界。raw_gain_not_net_gain表示原始sumrho增加但净Phi没有增加的状态；该状态提示恢复费用可能抵消当前收益，不等于已证明长期JCT原因。完整三层损失和实际新增恢复费用差见逐轮CSV，实际经过恢复秒数见完整训练账本。

## 完整决策墙钟的剩余开销

| scenario | method | rounds | other_checks_and_packaging_median | other_checks_and_packaging_P95 | other_checks_and_packaging_max |
| --- | --- | --- | --- | --- | --- |
| saturn7_dense05_original | CAPRA-CoPack | 200 | 0.0095 | 0.0277 | 0.0323 |
| saturn7_dense05_original | CAPRA-CoPack-Shape | 200 | 0.0093 | 0.0265 | 0.0328 |
| saturn7_dense05_cm | CAPRA-CoPack | 200 | 0.0097 | 0.0261 | 0.0291 |
| saturn7_dense05_cm | CAPRA-CoPack-Shape | 200 | 0.0097 | 0.0264 | 0.0302 |
| saturn8_dense05_original | CAPRA-CoPack | 197 | 0.0088 | 0.0313 | 0.0383 |
| saturn8_dense05_original | CAPRA-CoPack-Shape | 197 | 0.0086 | 0.0321 | 0.0363 |
| saturn8_dense05_cm | CAPRA-CoPack | 197 | 0.0090 | 0.0300 | 0.0372 |
| saturn8_dense05_cm | CAPRA-CoPack-Shape | 197 | 0.0088 | 0.0295 | 0.0353 |

剩余开销=完整decision−GPU−G−P−commit−初始必要快照，包含其余状态指纹、资格校验和封装等，逐轮核对非负。完整墙钟没有因为分项计时遗漏而删去这些成本。proxy/exact/扫描/合并均在P内嵌，不能再与P叠加。初始快照分项不冒称包含全部后续指纹操作。

## P内部阶段耗时（秒）

| scenario | method | phase | rounds | median | P95 | P99 | max |
| --- | --- | --- | --- | --- | --- | --- | --- |
| saturn7_dense05_original | CAPRA-CoPack | enumeration | 200 | 0.0009 | 0.0114 | 0.0140 | 0.0291 |
| saturn7_dense05_original | CAPRA-CoPack | proxy | 200 | 0.0026 | 0.0185 | 0.0289 | 0.0940 |
| saturn7_dense05_original | CAPRA-CoPack | exact | 200 | 0.0165 | 0.0698 | 0.0778 | 0.0851 |
| saturn7_dense05_original | CAPRA-CoPack | merge | 200 | 0.0009 | 0.0101 | 0.0112 | 0.0196 |
| saturn7_dense05_original | CAPRA-CoPack-Shape | enumeration | 200 | 0.0008 | 0.0114 | 0.0219 | 0.0698 |
| saturn7_dense05_original | CAPRA-CoPack-Shape | proxy | 200 | 0.0001 | 0.0025 | 0.0034 | 0.0077 |
| saturn7_dense05_original | CAPRA-CoPack-Shape | exact | 200 | 0.0165 | 0.0676 | 0.0796 | 0.1445 |
| saturn7_dense05_original | CAPRA-CoPack-Shape | merge | 200 | 0.0009 | 0.0105 | 0.0126 | 0.0177 |
| saturn7_dense05_cm | CAPRA-CoPack | enumeration | 200 | 0.0008 | 0.0074 | 0.0122 | 0.0146 |
| saturn7_dense05_cm | CAPRA-CoPack | proxy | 200 | 0.0027 | 0.0193 | 0.0222 | 0.0716 |
| saturn7_dense05_cm | CAPRA-CoPack | exact | 200 | 0.0179 | 0.0679 | 0.0766 | 0.1383 |
| saturn7_dense05_cm | CAPRA-CoPack | merge | 200 | 0.0009 | 0.0092 | 0.0107 | 0.0122 |
| saturn7_dense05_cm | CAPRA-CoPack-Shape | enumeration | 200 | 0.0008 | 0.0107 | 0.0121 | 0.0151 |
| saturn7_dense05_cm | CAPRA-CoPack-Shape | proxy | 200 | 0.0001 | 0.0023 | 0.0030 | 0.0035 |
| saturn7_dense05_cm | CAPRA-CoPack-Shape | exact | 200 | 0.0184 | 0.0689 | 0.0743 | 0.0807 |
| saturn7_dense05_cm | CAPRA-CoPack-Shape | merge | 200 | 0.0009 | 0.0094 | 0.0111 | 0.0114 |
| saturn8_dense05_original | CAPRA-CoPack | enumeration | 197 | 0.0009 | 0.0214 | 0.0258 | 0.0628 |
| saturn8_dense05_original | CAPRA-CoPack | proxy | 197 | 0.0027 | 0.0281 | 0.0334 | 0.0405 |
| saturn8_dense05_original | CAPRA-CoPack | exact | 197 | 0.0160 | 0.0786 | 0.1232 | 0.1577 |
| saturn8_dense05_original | CAPRA-CoPack | merge | 197 | 0.0010 | 0.0111 | 0.0124 | 0.0143 |
| saturn8_dense05_original | CAPRA-CoPack-Shape | enumeration | 197 | 0.0008 | 0.0173 | 0.0234 | 0.0276 |
| saturn8_dense05_original | CAPRA-CoPack-Shape | proxy | 197 | 0.0001 | 0.0039 | 0.0052 | 0.0060 |
| saturn8_dense05_original | CAPRA-CoPack-Shape | exact | 197 | 0.0153 | 0.0771 | 0.0833 | 0.0927 |
| saturn8_dense05_original | CAPRA-CoPack-Shape | merge | 197 | 0.0010 | 0.0107 | 0.0117 | 0.0124 |
| saturn8_dense05_cm | CAPRA-CoPack | enumeration | 197 | 0.0010 | 0.0121 | 0.0408 | 0.0788 |
| saturn8_dense05_cm | CAPRA-CoPack | proxy | 197 | 0.0029 | 0.0244 | 0.0349 | 0.0546 |
| saturn8_dense05_cm | CAPRA-CoPack | exact | 197 | 0.0175 | 0.0851 | 0.0967 | 0.1037 |
| saturn8_dense05_cm | CAPRA-CoPack | merge | 197 | 0.0009 | 0.0104 | 0.0118 | 0.0124 |
| saturn8_dense05_cm | CAPRA-CoPack-Shape | enumeration | 197 | 0.0009 | 0.0117 | 0.0414 | 0.0601 |
| saturn8_dense05_cm | CAPRA-CoPack-Shape | proxy | 197 | 0.0001 | 0.0025 | 0.0054 | 0.0067 |
| saturn8_dense05_cm | CAPRA-CoPack-Shape | exact | 197 | 0.0171 | 0.0895 | 0.1062 | 0.1587 |
| saturn8_dense05_cm | CAPRA-CoPack-Shape | merge | 197 | 0.0009 | 0.0105 | 0.0120 | 0.0150 |

该表为实际每轮P内嵌阶段值，含空计划的零值；P实例和校验等剩余少量成本仍包含于P总计时。它们不与P重复计费。

## 正式日志中相同输入的候选池核对

| scenario | same_input_rounds | divergent_input_rounds | comparable_complete_type_pools | equal_pool_hashes | different_top4_order | different_actual_given_same_input |
| --- | --- | --- | --- | --- | --- | --- |
| saturn7_dense05_original | 200 | — | 585 | 585 | 62 | 0 |
| saturn7_dense05_cm | 133 | 67 | 384 | 384 | 40 | 1 |
| saturn8_dense05_original | 197 | — | 585 | 585 | 43 | 0 |
| saturn8_dense05_cm | 197 | — | 585 | 585 | 63 | 0 |

只对真实输入状态指纹相同、双方扫描均完成的类型核对pool hash。状态分叉后不强求同轮同池；此表只是原始日志比较，不新增调度、画像查询或布局优化。

## 总量和尾部，不只看平均

| scenario | method | completed | audit | mean | P95 | P99 | waiting | training | recovery |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| saturn7_dense05_original | CAPRA-CoPack | 80 | PASS | 914.425 | 2665.85 | 3743.609999999999 | 2189.0 | 54630.0 | 16335.0 |
| saturn7_dense05_original | CAPRA-CoPack-Shape | 80 | PASS | 914.425 | 2665.85 | 3743.609999999999 | 2189.0 | 54630.0 | 16335.0 |
| saturn7_dense05_cm | CAPRA-CoPack | 80 | PASS | 903.125 | 2361.524999999999 | 3484.2899999999977 | 2429.0 | 52921.0 | 16900.0 |
| saturn7_dense05_cm | CAPRA-CoPack-Shape | 80 | PASS | 912.1875 | 2361.524999999999 | 3484.579999999997 | 2429.0 | 53296.0 | 17250.0 |
| saturn8_dense05_original | CAPRA-CoPack | 80 | PASS | 1098.425 | 3160.249999999999 | 4331.744999999995 | 2595.0 | 68604.0 | 16675.0 |
| saturn8_dense05_original | CAPRA-CoPack-Shape | 80 | PASS | 1098.425 | 3160.249999999999 | 4331.744999999995 | 2595.0 | 68604.0 | 16675.0 |
| saturn8_dense05_cm | CAPRA-CoPack | 80 | PASS | 1014.05 | 2720.25 | 3575.374999999995 | 2535.0 | 61709.0 | 16880.0 |
| saturn8_dense05_cm | CAPRA-CoPack-Shape | 80 | PASS | 1014.05 | 2720.25 | 3575.374999999995 | 2535.0 | 61709.0 | 16880.0 |

各场景CoPack/Shape最有利与最不利作业采用固定JCT差规则选择，轨迹见analysis/job_trajectories_*.csv，不能只选成功作业。G/FK/FKR/Smart对照、正负改善完整列于主报告。单轮Phi保护并不保护未来GPU决策、等待或JCT。CPU/RAM条件敏感性可能交互，不能把各条件增益无条件相加。

## 固定案例中的实际互补节点

来源：runs/copack_r8/analysis/cases/saturn8_dense05_cm/max_deltaPhi_record.json，round=115，实际winner=P。该表是既定最大deltaPhi案例里的节点，不另搜索布局。

| job | node | gpu | reference_cpu | reference_ram | q0_cpu | q0_ram | actual_P_cpu | actual_P_ram | rho | delay |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| cifar10-100 | aws:1 | 1 | 3.0 | 62.5 | 3.0 | 20.83 | 6.0 | 20.83 | 1.75 | 50.0 |
| cifar10-68 | rtx:1 | 4 | 12.0 | 250.0 | 12.0 | 83.32 | 20.0 | 83.32 | 1.53 | 0.0 |
| cifar10-70 | rtx:0 | 4 | 12.0 | 250.0 | 12.0 | 83.32 | 12.0 | 83.32 | 1.0 | 0.0 |
| cifar10-77 | rtx:0 | 2 | 6.0 | 125.0 | 6.0 | 41.66 | 10.0 | 41.66 | 1.53 | 0.0 |
| cifar10-98 | aws:1 | 1 | 3.0 | 62.5 | 3.0 | 20.83 | 5.0 | 20.83 | 1.53 | 50.0 |
| deepspeech2-44 | rtx:1 | 4 | 12.0 | 250.0 | 4.0 | 250.0 | 4.0 | 416.68 | 1.50004 | 25.0 |
| deepspeech2-90 | rtx:0 | 2 | 6.0 | 125.0 | 2.0 | 125.0 | 2.0 | 375.0 | 2.4 | 0.0 |
| deepspeech2-99 | aws:1 | 1 | 3.0 | 62.5 | 1.0 | 62.5 | 1.0 | 187.5 | 2.4 | 25.0 |

| node | gpu | gpu_capacity | cpu | cpu_capacity | ram | ram_capacity |
| --- | --- | --- | --- | --- | --- | --- |
| aws:1 | 3 | 4 | 12.0 | 12 | 229.16 | 250 |
| rtx:0 | 8 | 8 | 24.0 | 24 | 499.98 | 500 |
| rtx:1 | 8 | 8 | 24.0 | 24 | 500.0 | 500 |


## 历史资格适配修订

初次R8资格脚本对R4日志要求了后续版本才有的import_audit.ROOT，导致12行被标缺证据。R1从原始prefix/executable推导并验证同驱动模块归属，继续核验时发现旧摘要用p50_jct和mean_waiting/training/recovery，而新接口使用median_jct和total字段。R2逐项比较等价旧字段，并与R7完整原始重算指标核对。中途一次包装器重复使用控制目录被保护性拒绝，未启动子进程，退出墙钟同样记入资格预算。全部失败凭证、源修订和初始资格表保留，未伪造缺失字段或改写原始日志。所有固定源码与八格正式执行不变，未重跑任何历史性能实验。修订范围、源码和累计<=120秒凭证见runs/copack_r8/tooling_revisions/history_root_adapter_r1/及history_root_adapter_r2/。

修订核验合格 16/16 行。

当前证据只支持本轮双节点/类型、80作业、单种子和既有构造画像的回归结论。算法正确、有限候选覆盖、画像排序贡献、恢复成本与闭环JCT必须分别判断；不承诺显著性、真实机器性能或投稿结论。本轮未改变协议/画像/费用/负载/排序常量，也没有为结果重新运行。

## 最终账本核对：收益来自哪里，退化落在哪里

| scenario | delta_waiting | delta_training | delta_recovery | delta_total_JCT | delta_mean_JCT |
| --- | --- | --- | --- | --- | --- |
| saturn7_dense05_original | -180.0000 | 510.0000 | -900.0000 | -570.0000 | -7.1250 |
| saturn7_dense05_cm | 120.0000 | 927.0000 | -305.0000 | 742.0000 | 9.2750 |
| saturn8_dense05_original | 120.0000 | -1750.0000 | -150.0000 | -1780.0000 | -22.2500 |
| saturn8_dense05_cm | -120.0000 | 850.0000 | 425.0000 | 1155.0000 | 14.4375 |

以上为CoPack减G，正值表示该实际时间总量增加。逐场景核对delta_total_JCT=80*delta_mean_JCT。S7 CM即使实际恢复减少305秒，训练总量增加927秒、等待增加120秒，平均JCT仍增加9.275秒；S8 CM训练增加850秒、恢复增加425秒，等待减少120秒，平均JCT增加14.4375秒。这是完整账本分解，不未经作业GPU/batch/rho路径对照就把训练变化单独归因于CPU或某一次迁移。

| scenario | P_wins | raw_rho_positive | raw_rho_equal | raw_rho_negative | sum_deltaR | sum_deltaPhi | sum_deltaL |
| --- | --- | --- | --- | --- | --- | --- | --- |
| saturn7_dense05_original | 9 | 5 | 4 | 0 | 1.6017 | 3.5193 | -1.9176 |
| saturn7_dense05_cm | 8 | 7 | 1 | 0 | 1.9367 | 2.1325 | -0.1958 |
| saturn8_dense05_original | 10 | 0 | 9 | 1 | -0.3333 | 6.3287 | -6.6620 |
| saturn8_dense05_cm | 14 | 5 | 9 | 0 | 2.4767 | 5.6123 | -3.1356 |

S8 Original的10次P胜出中，没有一次增加同状态sumrho，9次相等、1次下降，评分收益来自恢复加权损失减少。因此这个场景支持完整分组找到不同恢复权衡的布局，不能说新增CPU/RAM加速贡献已经得到证明。跨轮评分差之和只作诊断，不能当积分goodput、实际恢复秒数或完整JCT因果分解。

既定S8 CM最大deltaPhi案例r115虽然存在同节点参考以下和以上CPU/RAM配额，delta(sumrho)=0；同状态净Phi增加来自损失减少，不能把混合资源配额直接解释成P相对G的新画像收益。固定R7状态r105则有正原始rho增量，但两种预筛得到相同分配，仍不能单独归功于画像排序。

正式日志相同输入核对中，两个Original和S8 CM的CoPack/Shape实际分配全程相同，尽管top4排序多次不同。S7 CM只有一次相同输入下实际决策不同，此后状态分叉67轮；该场景约0.99%的控制组优势是单种子回归线索，尚不足以证明画像预筛稳健有效。

所有非空计划的P均完成，无预算回退；本轮两格CM退化不能归因于P超时未构造。算法资源/锁/提交/训练审计通过，当前更需要解释有限候选/原分配器/恢复评分与后续闭环JCT之间的关系。建议先审阅已选作业轨迹和上述时间分解，再决定是否保留画像预筛或改变研究主张；本轮不扩大场景、不调H/费用/权重、不再跑实验。
