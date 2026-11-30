# CAPRA-CoPack 统一资源感知调度算法设计

建议采用一种算法：**以 Sia 提供的本轮完整可行分配为起点，按资源互补机会构造有限的局部节点组，用同一目标联合求 CPU／RAM 配额，逐次接受通过校验且得分更高的完整方案。** GPU 配置选择仍归 Sia。本文以 [R10 交付提交 25eca761](https://github.com/liuyang12-bb/CAPRA/tree/25eca761ee1d02f2a08882a007d0a023659d9e3d) 为核查基准，参数、开销目标和 gang 扩展均属设计，等待实现与验证。

## 1. 已有机制与研究问题

| 证据 | 对算法的约束 |
|---|---|
| R8 的 P 对每种 GPU 类型未锁定作业扫描至多 \(2^{u_t}\) 个双节点划分，以固定哈希保留 256 个，代理排序后精评前 4 个。G 的完成性 DP 同样限定每类型至多两台 | 候选池上限只限制后段工作，扩大节点范围不能靠放宽原有上限 |
| 节点分配器按未加权响应和选配额，RAM 补充固定 CPU。外层按恢复加权响应选布局 | 可把不可及时恢复的作业误当作最值得加配额的作业。节点内分配与外层应使用同一目标 |
| R10 M1 的 70 个固定合约布局中 G 与 P 都达到最优。M3 显示稳定布局的迁移可以抵消加速 | 有互补和 P 独立有效是两个命题。应量化完整分组、节点内配额与恢复的各自贡献 |
| R10 共 42 格，37 格完整通过、5 格 RAM CoPack 超时。CPU 六配对相对 Smart-P 降低平均 JCT 12.48%（几何汇总），相对 AUX 降低 3.47%。唯一完整的 RAM CoPack 实例比 AUX 慢 2.32% | 对照 GPU stage 不同，RAM 有删失。结论限于冻结画像的受控合成条件 |
| R10 密集格完整决策 P95 约 2.1–2.46 秒，最大约 2.91 秒。五格达仿真子期限，单格总预算还包含审计与封账，求解墙钟未直接计入模拟 JCT | 分开验证单轮决策尾延迟、整段运行预算和作业可观察的生效延迟 |

R10 的互补计数是针对指定应用组合和两个等规格节点的离线诊断。本文的在线互补识别、统一配额目标和增量放置是新设计，R10 结果无法作为其性能证据。参见 [R10 设计](CAPRA_COPACK_R10_OPPORTUNITY_DESIGN.md)、[解释报告](CAPRA_COPACK_R10_INTERPRETATION.md)、[分组池](../src/capra/pool_copack_r8.py)、[两节点可行性检查](../src/capra/feasibility_direct_r5.py)、[配额求解](../src/capra/node_allocator.py)、[RAM 补充](../src/capra/ram_slack.py)、[离线互补计数](../src/capra/r10/opportunity.py)和 [R9 适配器](../src/capra/runtime_copack_eval_r9.py)。

## 2. 系统模型、目标与可行性接口

### 快照与变量

节点 \(n\) 有类型 \(t_n\)、GPU 槽数 \(G_n\)、CPU \(C_n\)、主机 RAM \(M_n\)，容量扣除系统保留并附版本、拓扑、部署能力。每轮快照含当前占有资源的作业、已完成及新到达事件、恢复锁、作业的最近迁移记录、响应版本和 Sia 选中集 \(S\)。\(J\) 是待调度作业数（已到达且未完成，包括等待），\(A=|S|\)。只分配完整 GPU 时有 \(A\le\min(J,\sum_n G_n)\)，两倍 GPU 的活跃工作量只能用到达未完成作业数表达。CoPack 接收上游聚合的等待形状统计，选中集与未选中队列不混入同一个放置搜索。

第一阶段的合约 \(h_j=(t_j,g_j,1,\mathrm{atomic}_j,\mathrm{accum}_j,\mathrm{shape}_j)\) 不变。Sia 的优化产生 GPU 配置，适配器依据配置及作业规则生成实际 batch 合约。\(E_j\) 是满足类型、槽位、亲和和拓扑的节点集合。\(q\in\mathcal Q_{jn}\) 是合法的联合 CPU/RAM 点，\(x_{jnq}\in\{0,1\}\) 表示选用该点及节点，\(y_{jn}=\sum_q x_{jnq}\)。

\[
\begin{aligned}
\sum_{n\in E_j,q}x_{jnq}&=1 && (j\in S),\\
\sum_j g_jy_{jn}&\le G_n &&(\forall n),\\
\sum_{j,q}c(q)x_{jnq}&\le C_n,\quad
\sum_{j,q}m(q)x_{jnq}\le M_n &&(\forall n),\\
x_{j\,n_j^{old}\,q_j^{old}}&=1 &&(j\in\mathrm{locks}).
\end{aligned}
\]

锁保存原物理节点、GPU 形状、CPU、RAM 及本轮剩余恢复。候选须满足实际执行单位、配额上下限与 GPU 槽位合法性。第一阶段假设节点内同类型 GPU 可互换。特殊设备组须由节点验证器检查。

### 可行见证与性能保护

Sia 的输出除了 \(S,h\)，还必须带**当前版本下已验证的完整物理见证 \(W\)**，含每个作业的节点、GPU 槽位或可验证占用、配额、恢复锁与执行接口信息。若 Sia 原物理布局加上非锁作业比例额度和实际锁额度已合法，即可取为 \(W\)。节点异构或锁借用配额时应实际验证，GPU 总量无法代替检查，例如两个八卡节点无法放下三个五卡单节点任务。若 Sia 未提交有效见证，明确返回交接失败或延后。可在上游自身预算中重选合约，CoPack 无权擅自省略作业。原执行态只可在重新验证仍安全时继续，且不能记为新合约已完成。硬件或资源版本变化需重验，旧方案的可行性只对旧快照成立。

R10 有锁时的稠密每节点分配布尔变量上界为 \(O(\sum_t N_t J C_t)\)，其中 \(C_t\) 为该类型的 GPU 配置数。新接口优先复用执行态与 Sia 输出的布局并做增量校验，稠密锁修复能否承担 2048 GPU 需要独立验证。本文对 CoPack 的复杂度从接到可行见证开始。参见 [GPU 合约接口](../src/capra/gpu_stage.py)、[当前验证器](../src/capra/contracts.py)、[Sia §3.3](https://www.pdl.cmu.edu/PDL-FTP/BigLearning/sia_sosp23-final.pdf)。

令 \(v_j(n,q)\) 为固定合约下训练时的进度率。对 R10 画像，使用 Sia 该合约的基准进度率乘一次二维响应 \(\rho_j(c/g_j,m/g_j)\)。现有表按应用映射、双线性插值，未校准不同 GPU/batch 或跨节点响应。后续画像版本应区分模型、数据路径、设备、batch、并行形状和节点规格。以 \(W\) 的获准参考速率 \(v_j^b>0\) 固定本轮保护下界，通常用见证节点上合法的 GPU 比例配额计算，实际见证也须达到此下界。允许与运行时共同约定另一合法参考。非锁候选必须满足 \(v_j(n,q)\ge v_j^b\)，不能靠改目的节点降低门槛。低 RAM 的合法参考按实际比例计算，响应表归一化锚点不变。锁内保留原配额，解锁后按新轮重新计算。画像缺失时只用已获准的参考配额与兼容位置，不推断供给与加速。校准后可用同一参数样本对参考与候选计算配对差的下界 \(\inf_{\theta\in\Theta_j}[v_j(n,q;\theta)-v_j^b(\theta)]\ge0\)，因此参考点对自身的下界仍是零。保护针对训练中速率，在 R10 中仅为模型保护。参见 [R10 二维响应](../src/capra/response_v2.py)和 [训练进度乘数](../third_party/sia/sia-simulator/job.py#L487)。

### 统一目标及费用

从真实执行态到候选估计恢复 \(d_j(n,q)\)。锁用其实际剩余恢复时间。取首轮验证的预测窗口 \(H=180\) 秒，调度周期 60 秒。\(p_j(n)\) 是已有作业换物理节点的附加稳定性罚分，最近两个周期有迁移时加倍，避免为了很小的收益反复换节点。首版 \(w_j=1\)，稳定性罚分初值 0.02，GPU 碎片权重 \(\lambda=0.02\)，验证前应登记取值及敏感性计划。

\[
u_{jn}(q)=w_j\frac{v_j(n,q)}{v_j^b}
       \left(1-\frac{d_j(n,q)}H\right)_+ -p_j(n),
\qquad
\Phi(x)=\sum_{j,n,q}x_{jnq}u_{jn}(q)
 -\lambda\sum_n f_n\!\left(G_n-\sum_jg_j y_{jn}\right).
\]

令 \(f_n(r)= (r/G_n)\sum_{s>r}\pi_{t_n}(s)\)，其中 \(r\) 是剩余 GPU，\(\pi_t(s)\) 是上游聚合的类型内请求形状频率。它对容不下常见形状的分散空余施加代价，后缀表支持常数查询，缺统计时该项取零。这是有意粗粒度的未来形状代理。节点成员固定后 \(f_n\) 是常数，节点内直接优化 \(\sum u_{jn}\)。CPU／RAM 碎片靠联合容量约束、支配剪枝及平分时减少占用处理，另记录对请求形状可用但被主机资源卡住的节点数。该目标衡量归一化短期进度和恢复损失。跨应用的样本速率、全局平均 JCT、长期公平与持续服务须分别验证。

| 事件 | R10 执行模型与设计边界 |
|---|---|
| 同物理节点、同 GPU 类型与数目，仅 CPU／RAM 更新 | R10 新增恢复为零。真实系统要验证 CPU 限额生效和安全收缩 RAM，测得的暂停进入 \(d\) |
| 启动、恢复运行、GPU 重配置、换物理节点 | R10 从应用和目标设备读取成本，同形状换节点也收费。候选相对同一真实执行态计算一次，真实系统还需测源/目的网络、检查点大小及共享 I/O |
| 恢复锁 | 沿用已发生的剩余延迟和原配额，不再加一次启动费 |
| 本轮未选中 | R10 挂起时无新增恢复，后续恢复运行收费。选中作业不能被放置层自行挂起 |
| 仅 batch 变化或并行形状变化 | R10 费用键不含 batch，提交校验 batch，epoch 过程中会重算。若需单独重载，先明确执行语义与实测费用，无法执行时由接口拒绝 |

统一评价使用同一快照及固定费用。候选恢复估计不累计为实际恢复。参见 [R10 费用](../src/capra/costs.py#L15)、[提交校验](../src/capra/execution.py#L42)和 [Job 状态更新](../third_party/sia/sia-simulator/job.py#L528)。

## 3. 一套统一搜索

### 联合画像与互补

对实际考虑的 \((j,n)\) 查询至多 \(Q\) 个联合 \((c,m)\) 点，初值 \(Q=64\)。纳入比例、合法当前及见证锚点，再从联合网格、边界和轴内插值选点。先筛合法性、固定下界和执行要求。若同节点同上下文中一点不比另一点多用任一资源，且统一效用不低，可去掉被支配点。CPU 排序、RAM 压缩后用前缀最大值索引做 \(O(Q\log Q)\) 剪枝。若配额变化会改变恢复，按本轮完整效用重新剪枝。其后保留 \(q\le Q\) 个点，初值 \(q=16\)，优先锚点、资源轴极值、若干价格下的最优点和覆盖不同折中的点。已验证的整组配额单独保存。

每个作业相对合法参考记录增减 CPU、增减 RAM 的性能差以及二维相互作用
\[
I_{cm}=\rho(c+\Delta c,m+\Delta m)-\rho(c+\Delta c,m)
       -\rho(c,m+\Delta m)+\rho(c,m).
\]

供需摘要来自可行联合点的有符号向量 \((\Delta c,\Delta m,\Delta u)\)。可以省 CPU 增 RAM，或同时索取两种资源。供给者也可以放弃一部分超比例收益，只要保住固定下界且全组改动提高目标。每个节点扣锁后只有一份资源账本，一项供给可帮助多个作业，也可由多个作业帮助同一作业。单对打分只用来排候选，最终以全部受影响节点的完整联合解比较，不设应用标签或固定人数配比。共置释放与空闲容量同时可被利用，归因时固定成员、节点、恢复，比较允许释放和限制不低于原比例**配额**的两个反事实可行解，记录各自容量余量。未计算这个反事实时，依据账本只说明能否由空闲容量支撑。

考虑一个带假设响应的四卡节点。四个单卡任务的比例配额占满 12 CPU、128 GB 主机 RAM。某作业由 \((3,32)\) 改到 \((1,22)\) 时响应不变，释放 \((2,10)\)。两个接收者的联合候选分别要求额外 \((1,0)\) 与 \((1,10)\)，两者可同时受益。第三个作业若也要求 \((1,10)\)，已释放的配额不足以同时满足它。整个节点的联合求解会比较接收者的效用，预计启动或迁移恢复更长的候选得到较低权重，正在恢复的作业保持原配额。把供给者从另一节点移入时，还要计原节点损失及本次迁移。

### 局部组生成与接纳

1. 安装当前轮经过复核的 \(W\)。受影响节点由新选中、完成、合同变更、锁释放或资源/画像变化入队，另外为稳定节点保留轮转额度。节点种子选机会最高的一名可移动成员，并允许原成员只重算配额。同成员同合约的旧配额若仍合法，可作为该节点求解的起始向量；更新后的总计划保持完整。
2. 按 GPU 类型维护若干有界分类索引。每节点更新固定 \(\sigma\) 条索引记录，键含当前剩余/扣锁后乐观 GPU 槽、配额余量和固定维度的供需摘要。给定作业最多查 \(K\) 个候选节点，先检查当前与见证节点，再填近似紧配、互补靠前及轮转探索席位。范围查询依乐观 GPU 槽裁剪，访问下一个节点也计入 \(K\)。拓扑和亲和检查失败的位次计入预算。索引无命中时可保留已安装位置，索引的排序误差须用离线候选召回评测。
3. 每个候选以种子当前节点和目标节点为起点，可从已查询列表加一台腾挪节点。将种子及每个相关节点至多一名可移动成员作为联合选择，至多 \(h=3\) 台、\(r=4\) 名移动成员。成员以 GPU 形状、联合供需及迁移代价筛选，其他成员固定位置。按合规落点少、GPU 数大优先，用宽度 \(B_g=4\) 的束搜索同时构造所有这些成员的完整归属。部分分组用 GPU 容量与剩余成员独立的 CPU/RAM 最小需求的必要条件剪枝，用乐观恢复收益、联合供需和碎片排序。独立最小值可能来自不同配额点，只能淘汰、不能认证。所有组从局部留空的归属构造，搜索不对真实作业试迁移。
4. 完整组包括来源和目的节点，所有节点用下述同一求解器。用当前可行计划为比较基准，只有完整增量校验通过且得分增加大于数值阈值才更新。候选重新计算送出节点上的受影响配额与费用。固定的快照和历史使接受序列的目标单调上升。候选失败、找不到完整扩展或预算终止时，整次尝试丢弃。

### 节点联合分配

在固定成员组内扣除精确锁，按合法候选数少的成员优先，逐成员扩展状态 \((C_\text{used},M_\text{used},U)\)。超容量或无法预留剩余成员独立最小资源总量的状态淘汰。初始束宽 \(B=12\)，每层只保留 \(B\) 个状态及回溯信息。排序用两组非负资源价格（一组零价、一组按节点压力得出的固定价格）的后缀乐观上界，取较小者，平分偏好效用高、占用少和稳定键。所有状态使用精确资源单位，无需将 CPU 与 RAM 按物理精度做笛卡尔积。已有组的合法整组配额始终可参与最终比较。新组无整组起点且束搜索未找到完整解时，该组无资格更新。

在固定成员、有限联合点下，扣除锁的 \(C',M'\) 给出上界
\[
UB_n(\alpha,\beta)=U_\mathrm{lock}+\alpha C'+\beta M'
 +\sum_{j\ \mathrm{unlocked}}\max_{q\in\mathcal Q_{jn}}
     \{u_{jn}(q)-\alpha c(q)-\beta m(q)\},\qquad \alpha,\beta\ge0.
\]

部分状态将 \(C',M'\) 换成残余容量，加入已选成员实际分值，后缀仅含尚未选的成员。该上界减去节点可行解的值，界定当前成员与有限点上的误差。分别对保留的 \(q\) 和原始 \(Q\) 计算上界有助于区分搜索误差和候选削减。连续空间只有在覆盖条件成立时才有误差界：若每个原配额都存在两资源不增、保护仍成立且效用损失至多 \(\varepsilon_j\) 的保留替代，则总损失至多 \(\sum_j\varepsilon_j\)。一般画像不保证这一条件。\(K,L,h,r,B_g,B,q\) 的截断可能遗漏任何需要更大范围的组，整体无通用近似比。增大上限时要显式保留原可行解才能保证分数不降，束搜索本身不保证更宽时总能重现原路径。

## 4. 伪代码与正确性

```text
Schedule(snapshot, S, contract, W, apply_deadline):
    require matching snapshot / membership / GPU and batch contracts
    if W cannot be certified before the frontend deadline:
        return HANDOFF_FAILURE
    incumbent = install immutable complete W
    search_deadline = apply_deadline - reserve_for_validation_and_publication
    try:
        index, queue = IncrementalUpdate(snapshot, incumbent, search_deadline)
        for seed in TakeBoundedSeeds(queue, limit=R, dirty_share=3/4,
                                     rotation_share=1/4, dedup_pivots=true):
            check deadline and remaining attempt count L
            regions = FindNodeGroups(seed, index, K)
            proposals = current membership on the touched seed node
            for region in regions:
                verify node eligibility and keep locks and fixed members pinned
                expand at most r movable members in a beam of width B_g
                prune by reachable GPU slots and CPU/RAM lower bounds
                add complete changed memberships to proposals, deduplicated
            for proposal in bounded deterministic priority order:
                check deadline, charge one of L attempts
                patch = {}
                for node in affected nodes:
                    patch[node] = Allocate(node, proposal.members[node],
                                           incumbent, snapshot, search_deadline)
                    if patch[node] is absent:
                        stop building this proposal
                if patch does not contain all validated affected nodes:
                    continue with next proposal
                if exact_delta_validation(incumbent, patch, snapshot)
                   and DeltaPhi(incumbent, patch) > numerical_tolerance:
                    incumbent = atomically_install_complete_patch(incumbent, patch)
                    refresh touched index entries and mark stale proposals invalid
                    break and fetch the next seed
    on SearchDeadline:
        discard the private incomplete computation
    if resource versions changed or final validation fails:
        report STALE_SNAPSHOT or HANDOFF_FAILURE
    publish validated incumbent for one deployment transition
    return plan, objective, status, counters

FindNodeGroups(seed, index, K):
    budget candidate list includes current and witness locations
    take additional exact-fit, supply/demand and rotating index entries up to K
    skip ineligible locations without unbounded refill
    for each valid destination:
        region = unique {source, destination, at most one eligible third node}
        choose at most one unlocked blocking/donor/receiver resident per node
        yield region with their jobs and seed job as movable members

Allocate(node, members, incumbent, snapshot, deadline):
    reserve exact locked quotas and confirm final GPU membership fits
    get jointly legal and protected points and compute their u in this placement
    keep any valid complete same-membership incumbent quota vector
    compute suffix lower resource bounds and two suffix utility upper bounds
    states = {empty allocation beyond the reserved locks}
    for member in fewest-points-first order:
        expand states with that member's joint points
        check deadline inside expansion and heap maintenance
        prune actual capacity and suffix minimum-resource violations
        retain at most B states by upper bound and deterministic ties
    select highest actual utility among complete states and valid seed vector
    validate complete node capacities, legal quotas, locks and protection
    return complete quotas or absent

IncrementalUpdate(snapshot, incumbent, deadline):
    diff selected contracts, held allocations, locks, node/profile versions
    release actual completions, invalidate affected entries by version
    update affected summary/index entries, preserve rotation cursor
    if dirty work exceeds remaining budget:
        carry unprocessed optimization seeds forward by version
        exclude stale summaries from candidate lookup
    return current-version index, event and rotation queues
```

发现组、生成选项、更新索引和验证都要计时。大块操作须可分割且在界内检查截止，出队后重新取快照版本并复核。如果只能使用不可中断的第三方调用，则硬截止需要隔离执行与控制器停止机制。预留校验、序列化和发布时间，时限内始终可直接取得已验证的完整方案。应用控制面也检查快照版本，避免候选发布与新节点事件竞态。当期真实部署只应用最终计划。

**可行性证明。** 初始状态 \(W\) 满足完整性、资源、保护和恢复锁。一次更新只在所有触及节点内重放各作业一次，触及作业的并集保持不变，GPU 和 batch 合约逐个相等，外部节点不变。对所有触及节点精确验证资源及放置、配额合法性，选中集内锁的向量原样保留，非锁逐个验证固定性能下界。故每次接纳保持不变量，归纳得到所有可发布计划均合法，且同一目标至少达到 \(W\)。到期时的丢弃只作用于未提交的尝试。保证以可行见证和未过期快照为前提。不存在能为物理上不可行的合约按时返回完整放置的在线算法。

全部节点发生变化时需完成最少的线性见证校验，优化工作可逐轮推进。新到达但未被 Sia 选中不触发 CoPack 成员变化。完成作业释放服务容量，重新进入本轮有效种子待办。正在恢复的作业只跟踪剩余时间与解锁事件，不因每轮时间减少就尝试改配额。若缓存包含本轮分数，时间变化仍使分数失效。稳定轮仍可能因历史冷却、价格或轮转探索获得更好计划。

## 5. 复杂度、预算与规模

\(J\) 为到达未完成作业，\(A\) 为 Sia 选中数，\(N\) 为节点数，\(T\) 为 GPU 类型数，\(G_{\max}\) 为节点最多 GPU 数，\(b\le G_{\max}\) 为节点最多成员数（整卡单节点假设）。\(Q\) 为每个作业与节点上下文最多生成的画像候选，\(q\le Q\) 为保留候选，\(K\) 为每个种子作业最多查询的节点数，\(L\) 为每轮完整布局尝试上限。同一作业每轮只作为种子查一次节点；它作为其他候选的组员时，评估由分组的大小与次数约束。\(B_g,B,h,r\) 分别为分组束宽、配额束宽、至多触及节点和移动成员数。\(R=\min(A+N,2L)\) 限制实际服务的种子数，超限继续排队。初值 \(K=8,h=3,r=4,B_g=4,B=12,Q=64,q=16,L=\min(4N,256)\)。每节点索引记录数 \(\sigma\) 取 6。少量固定资源价格的计算并入候选成本。上游提供每种类型请求形状直方图，避免扫描队列。若实际接口传全量作业表，应另计 \(O(J)\) 扫描和输入缓冲。

| 环节 | 单轮上界 |
|---|---|
| 读入、验证见证、差分与初始化索引 | \(O((N+A)\log(N+A+1)+T G_{\max})\)。用增量记录时，索引更新只对变动节点收费。输出完整快照至少线性 |
| 索引取点与直接构造 | \(O(R(K+\sigma)\log(N+1) + RK(hb+rhB_g\log(B_g+1)))\)。只查看触及节点有限成员，不线性扫描节点列表补候选 |
| 画像查询、支配剪枝、排序 | \(O(UQ\log(Q+1))\)，其中 \(U\) 是本轮实际生成或重新评分的配额上下文数，\(U=O(A+hb(RK+L))\)。随机访问画像查询按轴已索引考虑。若两轴需二分查段，再乘查询项的轴对数 |
| 完整组节点分配与复核 | 每节点 \(O(bq+bBq\log(B+1))\)，总计 \(O(LhbBq\log(B+1))\)。每个闭合候选至多 \(h\) 个节点，校验只读触及节点和作业，整轮终检再扫一次 |

索引使用可删除/更新键的有序结构，优先队列用有界堆。部分状态的必要量和分值使用预计算的后缀或增量维护。若直接对每个生成状态重算全组，实际时间将超出表中对应项，需要计入实现成本。冷启动所有画像 miss、每个种子都查满、每组触及 \(h\) 台时取各项上界相加。没有全局 \(N^J\) 或每类型 \(2^{A_t}\) 隐藏项。常见稳定轮由变动节点、缓存未命中和探索额度决定实际开销，平均速度须测量，不能从上界推断。若未来扩大 \(b,h,r\) 或放松整卡约束，这些量必须重新代入，且需要新的原子区域上限。

持久内存为 \(O(N\sigma+A+T G_{\max}+M_p q+M_n b)\)。\(M_p\) 是画像候选缓存条数，\(M_n\) 是整节点经验向量缓存条数。临时单线程逐组求解，空间上界 \(O(Kh(b+r)q+KB_gr+hbB+bQ)\)，其中后者含剪枝的原始点缓冲，节点回溯保留每层至多 \(B\) 个状态。可以按需生成一个邻域的候选并及时归还内存。

- **画像缓存**按 profile 版本、合约、硬件容量类别、具体合法域及参考下界键控，可缓存纯几何。效用有恢复依赖时在本轮重新计算稳定性和恢复权重。
- **节点缓存**包含物理节点、容量/拓扑版本、完整成员与合约、画像版本、固定下界、锁配额、执行态、恢复余量和本轮目标参数。跨轮只快取已经重验的几何/配额向量。精确得分缓存只在完整键一致时重用。缓存用有限条数和总字节约束，并报告命中率。
- **增量索引**在接纳后更新触及节点与其事件，不重建全局配对图。缓存几何的命中不能代替最新版本校验。单独量化 \(U\)、节点求解 cache miss、束扩展次数、索引命中和回退来源。

### 规模与开销目标

表内按每节点 8 GPU、最多 8 个成员估算，40 GPU 使用 R10 的 6 个混合容量节点，但上界仍按 \(b=8\)。查询上界以 \(A\le\) 总 GPU 数取值。每轮“配额扩展”上限是 \(L h b B q\)，不含索引、画像生成、分组束、执行及求解器开销。

| GPU | 节点 | 候选节点查询上限 \(RK\) | 完整组上限 \(L\) | 配额扩展上限 | CoPack 附加 P95 / P99 目标 | 全决策 P95 / P99 目标 |
|---:|---:|---:|---:|---:|---:|---:|
| 40 | 6 | 368 | 24 | 110,592 | 0.20 / 0.35 秒 | 1.0 / 1.5 秒 |
| 128 | 16 | 1,024 | 64 | 294,912 | 0.30 / 0.50 秒 | 1.5 / 2.0 秒 |
| 256 | 32 | 2,048 | 128 | 589,824 | 0.40 / 0.70 秒 | 2.0 / 3.0 秒 |
| 512 | 64 | 4,096 | 256 | 1,179,648 | 0.55 / 0.90 秒 | 3.0 / 4.5 秒 |
| 1024 | 128 | 4,096 | 256 | 1,179,648 | 0.75 / 1.20 秒 | 4.5 / 6.5 秒 |
| 2048 | 256 | 4,096 | 256 | 1,179,648 | 1.00 / 1.50 秒 | 6.0 / 9.0 秒 |

这些是**运算量上界及验收目标**。不能从它们推出实测耗时。阶段和整轮分位数是两组独立验收值，不能用阶段 P95 相加推断整轮 P95。附加目标把大规模搜索的尾部控制在周期的 2.5%，小规模目标要求显著低于 R10。整轮目标给 Sia、见证与发布留出单独余量。2048 GPU 的 Sia 策略本身可能需要几秒，采用相同可复现环境测量后才知道全决策目标是否成立。若输入或上游超限，应分别报告。若仅靠大量回退达到 P99，质量视为未达标。预登记的初始目标为普通动态轮中预算导致返回未经改善的见证不超过 1%、压力负载不超过 5%，对应平均和尾部收益也独立核对。返回已经改善的完整方案也要报告是否因超时提前收尾。

容量模型下可给内存量级：32,768 条画像缓存，每条 16 个、每点 32 字节，候选载荷约 16 MiB。8,192 条节点向量缓存，每条最多 8 条 32 字节分配与 128 字节元数据，约 3 MiB。索引记录 40/128/256/512/1024/2048 GPU 下分别至多 36/96/192/384/768/1,536 条。紧凑实现可用 32 MiB 的 CoPack 专用缓存和搜索预算作为初始目标，字典、哈希键及序列化开销按实际字节计入，进程 RSS 与 Sia/日志内存另外实测。大规模最坏约 118 万次配额状态扩展，纯 Python 是否能在预算内执行到上限需要标定。相同硬件上先测每次选点、束扩展和 cache miss 的开销，再按实际预算运行到截止，记录尝试完成率、改善和质量损失。达到预算或 \(L\) 终止均需统计。上限固定后，最坏全轮仍有线性读入、校验及输出，越大集群每轮可优化的节点比例越低，高扰动时更容易丢失跨区域机会。

### Sia 原论文的公平参照

原论文 §4.2 与 §5.6 的 64 GPU 是异构 Helios 仿真，6 台四卡 T4、3 台八卡 RTX 2080 Ti、2 台八卡 A100，60 秒周期。Sia 策略计时中位数 96 ms、P95 426 ms。Helios 的一般取样设定为每个 8 小时片段约 160 次提交，不能把它写成同一轮有 160 个活跃作业。图 9 按规模放大集群及负载到 2048 GPU，图上给中位数与 P25/P75，2048 的中位数读图为数秒量级，未公布精确 P95/P99、峰值活跃作业和用于该图的控制机规格。官方仿真在获取作业与节点信息后计时，包含策略内部 place，之后应用迁移/重分配，计时阶段也区别于求解器内部。论文实现章、公开仿真脚本、R10 对求解后端的设置不同，不能据脚本默认值反推论文该图的后端或线程。公开仿真运行参数扩展节点时，每作业配置仍受物理画像范围限制。参见 [Sia 原论文 §3.5、§4、§5.6 与图 9](https://www.pdl.cmu.edu/PDL-FTP/BigLearning/sia_sosp23-final.pdf)、[公开计时代码](https://github.com/siasosp23/artifacts/blob/main/sia-simulator/cluster.py#L150)、[公开策略](https://github.com/siasosp23/artifacts/blob/main/sia-simulator/sia.py)及 [规模入口](https://github.com/siasosp23/artifacts/blob/main/sia-simulator/multi_simulator.py#L16)。

公平比较分两层。固定快照对照使用完全相同的选中 GPU 合约、batch、锁、参考点和容量版本，复放同一批快照以隔离节点放置和配额。闭环对照用同一个 Sia stage 以及相同的机器、线程、求解器及间隙、调度周期、画像与到达输入，对齐计时从输入可用到验证后发布。另提供和 Sia 官方策略计时边界一致的数值供复现。分别报上游输入构造、策略及见证、增量索引、分组与配额、核验和发布。所有规模报 P50/P95/P99/max、CPU 核秒、峰值 RSS、扫描状态与缓存命中、预算终止原因、回退解的目标及相对见证增益。空轮、冷缓存、热缓存、突发变化和稳定轮分别列出。对多方法改变后续轨迹的闭环结果，与固定快照的因果隔离分开展示。

设计初始搜索时钟以收到已验证见证为起点，CoPack 附加硬截止可取表中 P99 目标加 0.1 秒，预留其中 15% 给最终验证与发布，并以预定整轮截止能提供的剩余时间为进一步上限。见证校验由上游交接测量，CoPack 对输入和输出的检验仍纳入全决策时间。硬截止与 P99 是不同口径，验收需同时检查超限、回退与质量。发布预留的充分性依赖控制器实现实测和预先序列化的回退计划。

## 6. 分布式训练及扩展接口

**首期研究范围是同一合约仅占一台机器的弹性训练。** 当前 CAPRA 的见证和执行器使用单节点 Allocation，校验器明确要求单节点。CAPRA 的适配器和 vendored Sia 配置限制过滤了底层已有的多节点路径。官方 Sia 的配置层有 GPU 类型、节点数、GPU 数，placer 有整节点与不拆占的规则。论文对混合并行在给定 GPU 类型时固定模型/流水线形状、弹性调数据并行副本。总 GPU 数和节点数不足以表达 rank 到节点的映射。参见 [当前合约](../src/capra/contracts.py#L16)、[Sia 配置过滤](../third_party/sia/sia-simulator/sia.py#L104)、[Sia Job 的形状与 batch](../third_party/sia/sia-simulator/job.py#L319)、[Sia §3.3、§3.4 与 §5.3](https://www.pdl.cmu.edu/PDL-FTP/BigLearning/sia_sosp23-final.pdf)。

多节点沿用同一完整计划与局部搜索接口。扩展合约提供 GPU 类型、每分片的 GPU 数向量 \((g_{j1},\dots,g_{js_j})\)、rank／stage 到分片的映射、数据/流水线/张量并行关系、batch/microbatch 和连通域、最大可用拓扑距离等硬约束。一次选择完整元组 \(\gamma\in\Gamma_j\)，把分片映到合规且不同的节点。变量 \(z_{j\gamma q}\) 选择一个完整的元组及资源方案 \(q=(q_1,\ldots,q_{s_j})\)。\(\sum_{\gamma,q}z_{j\gamma q}=1\)，节点容量对所有落到该节点的分片求和。恢复中保留整个元组与每分片配额。恢复 \(d_j\) 使用整作业达到 gang-ready 的时间（至少慢分片的完成时间，另计共享传输或协调）。在 \(\Phi\) 中每个 gang 只有一份效用与恢复成本。某个 rank 被遗留、失败或资源版本冲突时整个 gang 都不提交。真实执行器需提供整组资源预留和发布协议，失败按作业进行幂等恢复。

同步 data parallel 可以从共同的每 GPU CPU／RAM 配额 \((\bar c,\bar m)\) 生成 \(q_\ell=(g_{j\ell}\bar c,g_{j\ell}\bar m)\)，初版用经验证的最慢分片响应与节点间通信模型共同预测整作业进度。不同 stage 的 pipeline/hybrid 需要 stage 工作和吞吐模型，包含微批、流水线泡及 collective，不能复用单节点 \(\rho\) 把各节点分值相加。分片可以与单节点作业共置并共享剩余资源，贡献由完整组的统一目标评价。全节点饱和或同类型整机独占的 Sia 合约下，共置空间自然变小。

落地顺序是在有 gang 验证与执行接口后，先把 Sia 已验证且具有可靠参考配额的 gang 作为固定保留占用，让单节点 CoPack 在剩余容量上工作。再在统一搜索中把一个 gang 当成一个不可拆决策，拓扑索引针对各分片至多查 \(K_g\) 台，保留 \(B_{\mathrm{gang}}\) 个部分元组，至多评估 \(Q_g\) 个共同配额点。对每个点把分片配额从所有关联节点预扣，对单节点成员重用同一个联合求解器，最后按完整 gang 进度算一次统一效用。设元组规模上限 \(s_{\max}\)，总 gang 相关触及节点（包括原节点）上限 \(h_g\)，每轮至多 \(L_g\) 个 gang 种子，则增加的开销上界为
\[
O\!\left(L_g\left[
s_{\max}K_g(\log(N+1)+B_{\mathrm{gang}}\log(B_{\mathrm{gang}}+1))
+B_{\mathrm{gang}}Q_g h_g\,bBq\log(B+1)
\right]\right).
\]
上界假设每次拓扑/前缀检查都可增量完成，额外的配额画像 miss 和通信验证另计。可用初始容量设计 \(K_g=8,B_{\mathrm{gang}}=4,Q_g=8,L_g=4,s_{\max}=8,h_g=20\)，仍受全轮截止。给大 gang 的手段是保留有效见证，避免直接枚举元组或为了追求本轮最优把多个 gang 同时解耦重放。整个 gang 的响应、通信或执行能力尚无依据时，只在上游能提供与验证真实可执行的保留占用时接收。当前 R10 的单节点接口不能使用该保留方案。此扩展不属于首期完成声明。

## 7. 审稿质疑与验收计划

| 质疑 | 设计回应及需要建立的证据 |
|---|---|
| 能否扩到大集群，是否把指数状态藏起来 | 报 \(K,L,h,r,B_g,B,Q,q\) 和每轮实际上限。以压力快照验证 miss、最坏状态数、RSS、上游见证开销和回退质量。上游或闭环尾部未达标就缩小系统规模主张 |
| 是否局限小集群或单节点作业 | 规模试验覆盖 40 至 2048 GPU。首期验证单节点弹性作业，gang 仅有模型和接口设计，需要独立的调度及执行校验 |
| 是否只是 Sia 加 Synergy | Synergy 已做固定 GPU 需求的多资源放置及比例性能保护，部分多 GPU 作业可跨节点。可主张的差异是固定弹性异构合约下的恢复感知完整分组、共同效用和有界增量机制。用共同求解器、固定成员与可改变成员做隔离实验验证。参见 [Synergy §4.2、§5.6](https://www.usenix.org/system/files/osdi22-mohan.pdf) |
| 互补收益是真实性能吗 | 从同设备、同 batch 的二维测量取得响应、通过未见组合验证。测试 CPU 限额和 RAM 过低触发 I/O 或 OOM 的域、共置和独跑的差别。合成角色映射及条件响应只用于模型实验 |
| 外层与节点内是否统一 | 核对每项效用、恢复权重、参考下界和可加分数。固定分组并给一个即将恢复与一个长恢复作业争用资源，应能构造出统一目标优先选择有效窗口更长的反例 |
| 有局部最优、贪心、冷启动偏差吗 | 在小规模分别测选点、节点束与索引/组搜索间隙，包含需要四个节点才能改进的例子。结果可能停在已知局部解，报告下界、上界和被截断原因 |
| 恢复、排队与迁移能否抵消收益 | 固定 GPU 合约核对预测与执行轨迹，按作业分解训练、等待与恢复，报告代价压力及不同恢复窗。检查中性作业尾部退化与反复改变位置 |
| 画像误差会不会触发坏决策 | 留出联合配额和平台组，量化预测残差。扰动 CPU／RAM 与恢复表并核对保护违例，用配对区间或低置信参考退化。测试增配但无实际收益及低精度容量边界 |
| 相对 Sia 的额外开销是否合理 | 用同 GPU stage 比较附加 P95/P99、回退率、目标间隙、端到端 JCT 和长尾。预算满足但大量回退或净收益缺失时，不能给出可扩展性和效益同时成立的结论 |

实现和验证按以下次序推进。

1. **合约与执行验证。** 实现可行见证及独立验证器、版本化发布、原子完整补丁和超时检查。使用小规模确定性单元用例覆盖空轮、锁精确额度、完成和新到达、新合约与旧计划不兼容、合法性边界、batch-only、版本竞态，以及每个中断点只能返回完整计划或明确拒绝。先测只验证并返回见证的开销，识别上游不可行、求解截止与 CoPack 候选失败。
2. **固定组合正确性。** 检查二维画像、两轴最低点可来自不同选项、供给不可重复、CPU 与 RAM 联合增配、恢复权重改变配额选择、Pareto 剪枝、缓存标识。单机有限点做逐组合穷举或离线多选 ILP，比较同一目标下的节点束搜索。2–4 节点的小实例做完整放置和配额穷举/离线最优，逐步从全部 \(Q\) 选项到保留 \(q\)、受限制地点和宽度的在线解。报告绝对差和相对差（分母近零单报绝对差）、候选召回、上界宽度以及种子顺序敏感性。复用 R10 的 M1–M3 结构并额外构造双敏感、空闲供给、长恢复和互补不足等例子。
3. **六个节点规模快照。** 每规模同时用 \(J\approx G\)、\(2G\) 和长等待队列 \(8G\)（\(G\) 为总 GPU 数），报告选中 \(A\)、持有数和队列长度，包含大量 1-GPU 作业及较大形状、不同类型数和类型偏斜。交叉压力包括相似画像、强互补、联合非可分、同类型节点异构、冷热缓存、高锁比例、100% 节点变动与逐步变动。每分层保留原始样本和分位数的样本量，计时用单进程或相同核数与负载，阈值及预算在看结果前登记。独立复算返回计划和目标。
4. **受控闭环 JCT。** 用同一 Sia 决策接口、同一个参考见证和输入，先以比例配额为基线，再以固定节点成员的同一个联合分配器作消融，最后用完整统一算法。各对照是为了分辨证据的实验设置。先测 R10 类互补、容量平台及稀疏/长尾，再做公开工作负载和实测画像。每实例完整率和删失先于平均值，报告 mean/P95/P99 JCT、每类等待和训练/恢复、makespan、节点迁移、占用及锁。配对单位是 workload 实例，作业和轮数只用于描述。报告预算和生效延迟的两种模拟口径：传统 60 秒仿真方式，以及决策在旧计划继续执行时的事件延迟回放，后者同时追踪新启动等待、重配置生效延迟和恢复边界；在部署中以实测控制器事件确认。整轮计算耗时不机械叠加到所有作业。
5. **之后验证 gang 与部署影响。** 先覆盖同形状同步数据并行 gang 的锁、一次恢复、通信拓扑与局部重分配，验证原子失败；再将论文主张扩到有测量和有端到端验证的分布式任务。通用 pipeline/hybrid 的效果依赖新画像和角色语义。

首期接受标准是完整不变量、可复核的小规模间隙、六个规模的实际开销及回退质量和同一 GPU stage 下的 JCT／长尾。恢复感知组合可能改善也可能减少短期吞吐。论文应披露在各负载上的收益和退化，尤其是快速近似的质量、上游见证成本及五个历史删失场景所揭示的长轨迹开销。
