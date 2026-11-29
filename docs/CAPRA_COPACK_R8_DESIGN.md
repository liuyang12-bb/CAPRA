# CAPRA-CoPack R8 固定设计与复现边界

本轮以 R7 交付 ef89576c224aeeaeaea71428f1c368697009b6f6 为基线；R7 G 历史执行版本是 d32239aa088727bfa75232322e24859fcc152679，两者分开记录。完整用户执行指令另存于本轮目录，协议常量见 configs/protocol_copack_r8.json。

本方法固定 Sia 的 GPU 合同，保留原 G（F/K/条件 C/原 R5 D）完整执行。R8 新增 P 独立地对同 GPU 类型作业构造绑定物理方向的完整分组，不注入 G 的布局。F 是参考布局，K 已有保留与补放，FKR 的 R 已有资源感知；本轮仅检验完整分组与画像预筛的额外贡献。

## 分组与三层范围

每类型至多两个节点、每节点八 GPU、每类型十六作业、至多三类型、单节点正整数 GPU 合同。排序的全部 job ID 构成完整 mask；bit i=0 对应排序 node0，1 对应 node1，锁 bit 固定；单节点只有 mask0。扫描自由 bits 的整数顺序。空节点保留，方向互换是不同候选。比例合法域与实际锁资源容量筛选继承原分配器的可启动域，不包含必须先回收才能启动的全部数学可行布局。

第一层完整扫描最多 65,536 mask/type，GPU/CPU/RAM 子集和避免反复画像查询。第二层按 SHA256 最小 (hash,canonical) 保存最多256条；固定盐 COPACK_R8_POOL_V1，sort_keys=True/separators/ensure_ascii=False/UTF8 编码，字段 salt、gpu_type、contract、nodes、jobs、locks_without_rho、mask。nodes 按ID排序，contract与jobs按job ID排序；锁只含身份键和node/type/gpus/cpu/ram。应用、rho、分数、非锁 current/G 布局不进入哈希。canonical 是所有排序节点及其排序成员的元组。pool_hash 对按哈希排序的完整 pool 记录（mask、scan_mask、hash、canonical）作相同规范 SHA256。

第三层预筛最多4个候选/type，然后每个非空节点调用原 RepairAllocator.solve 一次。包括命中在内的新增 P 请求<=24；G 调用另计。各类型结果不作局部 EPS 胜者裁剪，按 canonical combination 顺序穷举<=64个组合，保存的实际 Allocation 按job ID合并，用原 evaluate / better_complete 折叠。P 不作事后 identity 或交换。

## 两种预筛

CoPack 的每 job/node 网格仅为原cpu_axis*g、ram_axis*g以及比例参考点的笛卡尔积，合法查询最多60点；保留 rho>=rho_ref-EPS。q0 是同时 CPU/RAM 不超过参考值且满足性能下界的联合合法点，按归一化资源占用、负rho、CPU、RAM的固定 round12 键选取，不能拼接两种资源独立最小值。由 q0 最多四次单调升级，按 delta_rho/归一化资源增量及固定键建立短链，舍弃替代路径，不是完整帕累托前沿。

每组在最终全部成员的q0和真实锁配额上同时计算实际剩余容量；逐次选取可放入的正 alpha*delta_rho/增量升级；alpha=max(0,1-delay/180)，delay来自真实transition与剩余恢复锁。每组最多4m次升级、m(4m+1)次下一步检查。q0产生的释放只体现在实际占用内，不另建donation。代理只排序，不是原分配器得分的下界或JCT保证。

Shape 完全共用合法域、哈希池、top4/24/64上限、真实分配器与费用，只把预筛分数替换为 sum max(0,1-delay/180)，不读取画像收益做排序；不是单纯最小总delay。两个方法各自闭环状态会分叉，同池公平性在相同输入上验证。

## G 保护、一次提交及时间

R8 runtime只调用stage.choose一次和commit_v2一次，沿用原advance_jobs和rho作用一次的训练链。RecordingClock薄包装记录原select_guard第一次真实调用（当前为p.began=p.clock）；P与G共享从该起点开始的5秒，不重置。P全部准备、扫描、代理、精评、合并都在剩余时间中。协作式检查每256 masks、组/精评/合并边界、不可抢占调用之后以及最终资格之前；跨截止则整体P失去资格，保留完整G。实际超限如实记录，外部Job Object负责单元硬截止。

G轨迹原样封存，P的实例/cache/trace独立；输入快照、GPU合同指纹在G/P前后和提交前检查。BEFORE_COMMIT只放R8外层。只在P_COMPLETE且原better_complete(P,G)成立时提交P，同分G。能保证同状态phi>=G-EPS，不能保证后续JCT。

完整decision wall包括必要快照、GPU、G、P、提交及检查开销；proxy/exact等是P内嵌耗时，不叠加成总耗时。墙钟不计入模拟JCT，因此部署成本必须另报。

## 验证、审计、冻结与停止

只运行新R8风险定向验证、A/B两个<=6-job小布局枚举（合计<=256节点请求）、固定R7 G三状态（S7 CM83、S8 CM105/108）放置诊断，无GPU求解或Job.step验证闭环。小枚举同时包含实际G，不宣称原启发式配额的全局最优。主实验严格固定八格，每格80作业；另资格核验G四行和R4 Smart/FK/FKR十二行，无GL重跑或主比较。

独立审计不调用生产pool/selector/allocator或GPU求解器，通过另一套mask扫描/哈希、联合q0/链/容量扣减、top4、原RAM轨迹、<=64组合与实际外层winner数学，接原有费用/恢复/训练/JCT独立审计。仅把G子候选明确适配为guard_candidate_audit_view，不把真实R8执行改标G。

绝对5400秒从首次实际验证启动，编码准备单独记。验证命令累计300秒、历史资格120秒、每格全部尝试600秒（body540、审计到570、清理30），新格需剩余780，末尾预留180。所有到达后连续30轮无实际训练增长和连续3次完整decision>30秒沿用原语义。错误停止受影响方法；超时/不完整不重试、不填总体指标。冻结后算法修复须新不可变源码/manifest且原预算内复验，不混版本。

80/80且全审计通过才填总体JCT、makespan、总等待/训练/恢复；quantile linear。改进为100*(baseline-method)/baseline。固定案例规则已进协议；负结果、预算回退、未执行格、CM构造画像与原场景开发回归等局限完整保留。无统计显著性、真实机器或大规模推广保证。

复现入口：`.venv/Scripts/python.exe -X utf8 -B scripts/run_copack_r8.py`，控制器仅接受新输出；已有预算必须显式`--resume`且不重置。只读最终核验：`scripts/verify_copack_r8.py`。默认不推送。
