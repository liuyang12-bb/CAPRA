# CAPRA Direct R7：算法定义与预登记

本轮从R6 `46b4d891a0fd7fd6466f1ed0bd1e3ab5a01f66ea`建立独立树，全部旧受控文件（含R6账本及原始日志）保持字节。执行源码提交与最终交付提交分别记录。本轮默认本地交付，不推送。

两方法在第一格运行前同时实现、有限验证并冻结。G完整比较F、原K、条件适用的C、原R5 D；GL只把最后的D换成D_L。两者都从真实locks起步，K/C不是构造初始布局。完整比较保留Phi/EPS、delay、GPU/物理配置changes、先进入候选的规则；次序F→K→C→D(L)。

完整计时从必要GPU前实际Job快照开始到最终commit。每轮一次原GpuStage.choose、一次commit_v2，沿用原训练链与rho单次作用。Sia GPU目标、形状、batch、画像、RAM slack v1、RepairAllocator、费用、H180、周期60、seed0及数值线程1不变。GpuStage用副本计算计划batch，不声称它修改live batch。

F调用原prepare_f。K从同一F reference output_plan重建计划，只调用原create_placement(...CAPRA-FK, ram_slack_v1).retained()，使用独立allocator，保留finish/identity映射和原不可行原因。异常仅捕获原CandidateInfeasible；其他异常阻塞。

C非空、整个witness/current集合相同、GPU类型/数量/单节点及GPU前真实cluster/placement/batch均一致时，原样复制current。只验证实际容量、画像、rho、非锁比例性能下界、locks并以真实remaining评分。C不调用allocator/identity/比例can_finish；适用条件满足后的容量/rho/锁错误是正确性错误，不静默跳过。未选择作业不能先从current人为裁剪。

共享5秒协作预算从准备F/K/C前开始，期间不重置p.began。保护必须完整准备，耗尽则提交best_guard；D中止丢弃部分构造并保留best_guard，不一律回F。5秒不是硬实时限；控制器以Windows Job Object约束整格进程树。

## 剩余恢复损失下界

D_L复制原construct_d最小结构，原排序/压力/合法节点、前缀配额及布尔完成性不变。只在试放节点已通过同一次can_finish后，读取该结果的groups、effective_capacities、allowed_nodes。U严格为当前作业之后的非锁未放置作业，排除锁、前缀与当前j。

对每个合法节点按比例CPU/RAM查询原rho_prop，构造纯费用查询Allocation，调用原transition得到真实delay，包括startup/resume/type/shape/node费用与已有剩余恢复。费用按原模型不另收batch费。

`w(k,n)=rho_prop(k,n)*min(delay(k,n)/180,1)`。

每类型至多两节点，节点ID固定排序。DP[x]记录已处理作业在节点0占x GPU的最小代价；另一侧占已处理GPU总数减x。两种转移均检查两侧有效容量及allowed_nodes。单节点检查总量；空U为0；B0=0正常。无前驱、不返回补全布局、不调用额外allocator/MIP。时间O(|U_type|*(B0+1))，空间O(B0+1)。布尔可完成但代价DP不可达为实现错误；JSON不可行值为null，不写NaN/Infinity或伪零。

`Q=原delta_phi_prefix-LB`，Q之后只按原new_cost/keep/node规则比较，不再插入raw delta平局。LB相同时恢复原D规则；Q全负也继续放完Sia选中的作业。完整D_L仍按原evaluate评分，最终Phi不再扣LB，commit费用不加LB。

原allocator保证最终非锁rho不低于比例rho，给定node/GPU后费用与最终CPU/RAM无关，因此最小sum(w)是原比例可补全域的剩余恢复加权损失下界。它不是Phi/JCT界、全物理可行域最优界或最终配额预测，不覆盖前缀配额回落及未来GPU反馈。独立复核逐项沿用原审计容差，求和容差固定`1e-7+|U|*1e-9`；生产EPS仍为1e-9。

## 固定验证、矩阵与预算

必要验证总计<=300秒：接口/实际call spy、C合法性/锁/无allocator、G与原D及两方法保护等价、最多32微状态（每态<=6剩余作业、<=2^6布局）穷举校验、8固定历史放置状态、R107 A/B/C及轻量进程树/预算/进度停止检查。无完整smoke、不调用Job.step。原D仅在固定放置诊断与规定等价验证中离线运行，GL生产不增原D。

固定诊断：S8-CM r107；S7-O r9；S7-CM r9；S8-O r5；S8-CM r5；S7-O r144；S7-CM r31；S8-CM r18。以round字段读取并验证前序真实commit/batch证据，明确仅放置级重建。R107 A保护与B原D固定前缀必须通过；C完整D_L单独如实记录，不要求最优。

8正式格：先G的S7-O/S7-CM/S8-O/S8-CM，再GL同顺序。每格独立进程、完整80行、max_jobs=None、40GPU/6节点、原五输入哈希、6000轮上限；不同方法各自完整GPU反馈。四场景已用于设计，称开发回归/受控改进，不称独立holdout。

历史最多复用R6的8行与R4的12行。逐行核验哈希/来源/环境/求解器/费用/训练/完整80作业和纯数学审计，原始数据只读。不合格留空，不补跑历史方法，不用跨环境wall计算加速比。

首次实际新验证前的静态阅读/编写/环境复制时间单列。首次验证启动独立R7绝对5400秒窗口，并累计计费：必要验证300、资格120、每逻辑格全部attempt600、收尾至少180。每格body540、worker+audit570、cleanup预留30；启动前至少780剩余。最多2attempt只为明确正确性包装修复，不因收益差、超时、低D比例重试。不暂停或重置预算。正式开始后修复必须新source/manifest revision和受影响定向验证，仍受原300/600/5400限制；范围不明则阻塞全部后续。

停止：全部完成、用户停止、cell wall/max round/global budget、全部到达后30轮真实工作零增长、3轮完整决策超过30秒、实现错误、审计失败。仅终止本任务所属进程。逐格先审计封存再运行下一格；不完整或未审计通过的总体JCT/P95/P99/makespan为null。

独立审计器不调用生产LB或放置器：以独立二维占用代价DP复算LB，并保留原资源、恢复、rho-once及完整JCT账本；K/C保持真实标签，不伪写F/D。报告比较共同保护包与前瞻增量，不能拆未经消融的K/C独立贡献。尾部和最差任务、恢复与训练、节点迁移及GPU反馈轨迹、完整/嵌套计时分别报告，所有负结果保留。
