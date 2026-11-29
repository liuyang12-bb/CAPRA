# CAPRA-CoPack R9 首批整体效果验证：冻结设计

算法交付起点为513f17245cb94c1a1c7cf7cdda264588606a2f51。本轮只新增实验工具和Smart-AUX控制，R8及其GPU、节点内分配、费用和训练链文件保持字节不变。首批24格固定顺序见protocol与manifest；其余容量16、压力8、长序列8均NOT_RUN，画像误差、实机测量及外部Synergy-TUNE不执行。

## 方法与公平性

SIA-SMART-P调用原SmartGpuStage，保留原runner_r4的choose→同一MIP锁修复→identity.reference→原单一比例P候选→commit_v2。CPU/RAM按实际节点GPU比例分配，rho始终真实查询Original表，不硬编码1。锁保持实际配额与剩余恢复。原P标签不指CoPack搜索。

SIA-SMART-AUX调用原SmartGpuStage和runtime_direct_eval_r6.decide_f：唯一F候选的prepare_f先生成稳定reference，再由原RepairAllocator/ram_slack_v1优化节点内配额。额外核对最终节点等于本轮reference；无后续identity、K/R/D或CoPack P。历史budget_seconds=5字段不是硬5秒抢占或在线回退机制。该方法是项目内消融，不重命名历史fast F-only。

CAPRA-CoPack调用原GpuStage和runtime_copack_r8.decide，保持完整G和P，沿用256池、4精评、P新增24请求、64组合、4升级、65536mask和原盐。G/P共享原真实起点5秒协作预算，不更改任何算法文件。完整系统比较包含fast/smart放置及既有资源优化等因素，不能把相对Smart-P全部收益归因于R8画像分组。

每格独立进程、新Job/Stage/Response/cache，串行运行；每轮一次choose与一次commit，空轮可不求MIP。真实current去除完成作业后建立locks，advance_jobs/Job.step沿用原链，rho作用一次。费用、GPU/batch处理、MIP参数、epoch均不改。AUX固定节点只指本轮，未来GPU轨迹允许自然分叉。同输入验证复制完整Stage/MIP状态，不能仅复制Job后创建无历史MIP的恢复锁状态。

## 固定数据和资源

configs/cluster.json：六节点、40GPU，每GPU比例锚点3CPU与62.5GB主机内存。CPU/RAM是模拟配额，不是实测利用率或GPU显存。Original是公开模板映射和模型假设，不是本轮新硬件测量；neutral=False，不使用CM。

从固定Git对象字节生成newtrace1..6各前80合格记录及Philly1..4全部78/78/75/78。按Decimal(time)、零基源行号排序；保留原name、time、application、num_replicas、batch_size字符串，无时间平移、缩放、重命名或补作业。完整合格索引、过滤理由、组成、源与派生哈希分别保存，另一个CSV解析器独立核对。实际应用只有CIFAR10/BERT/DeepSpeech2，ImageNet为0。未证明未参与过全部设计，称“算法冻结后的新增评估负载”，不宣称严格holdout或独立生产观测。

范围仍为每类型至多两节点、单节点合同、每节点<=8GPU、每类型本轮被选中<=16，队列累计75/78/80另计。阶段和原范围断言保持。

## 验证与审计

七组定向测试覆盖输入/原字节、真实Smart-P/AUX同输入与恢复锁、固定节点、GPU/batch/费用、CoPack原runtime调用、动态75/78/80完整/部分指标及一次旧R8完成日志只读回归。另在既有S7开发输入前8作业上三方法各一次16轮有限smoke，明确非正式；部分smoke总体指标留空。完整终止分支用确定性记录指标测试覆盖，不加大型闭环。

新R9读者支持真实方法名与动态N，不修改磁盘方法标签或旧白名单。继承独立Smart原始布局/同MIP锁修复数学、F-only纯候选审计、CoPack池/代理/精评/赢家数学和费用/训练/JCT账本。无生产选择器、分配器或GPU求解器重跑作为审计真值。审计写独立attempt目录，只有受控审计正常完成且哈希吻合才发布根summary；审计超时不能保留有效总体指标。

准备与必要验证合计2小时，验证受控命令累计20分钟。正式窗口6小时并受连续任务8小时截断，最后20分钟停止推进仿真。每格仿真累计20分钟，单格审计外部最多3分钟，清理宽限包含预算；Windows Job Object只控制本次启动的进程树。时钟与所有失败尝试持久记录，不借重启/新目录重置。每55秒控制器刷新通过数、当前实例/方法/round/N/模拟时间/墙钟/剩余预算和P状态。30轮无实际进度、3次完整decision>30秒规则沿用。

负收益、P不胜出、池较小、超时不重试。实际算法/资源/训练错误阻断受影响格；若需改R8算法则停下交付定位。本轮默认不自动重试仿真。resume只复用完整合格格并首次启动未运行格，不恢复中断round，不自动第二个正式窗口；封账后显式续批保存上一版派生交付，预算和旧raw不变。中断格无完整checkpoint时保留成本及前缀，不重跑。

## 指标和交付

只有全部N完成且审计通过才给总体mean/median/P95/P99、makespan与等待/训练/实际恢复总量。JCT=completion-original_submission；makespan=max(completion)-min(submission)；分位数linear；决策墙钟不加模拟JCT，另列分项、P50/P95/P99/max和60秒周期比。未完成/审计失败字段为空，保留逐作业前缀和删失集合。submitted/arrived表示到观察模拟时刻已到达，expected/loaded表示全部输入请求。

主比较十个实例等权几何平均加速比，另列六个newtrace与四个Philly；比较符号容差1e-7秒，实际百分比和秒差同时给出。不足十对时仅给条件性子集统计，计划十对结果留空。十对全部合格时按负载族分层抽完整实例10000次，分析seed=20261129，给描述95%区间，不对作业/调度轮伪独立自举。AUX只解释N1/N2/P1/P2四例；不外推六例，不把差值强行作为精确组件因果比例。

每完整主配对按CoPack减Sia的JCT差选择最差和最佳作业各一，平局按jobID，仅查实际轨迹。统计按应用/原请求GPU分组；sumrho不称samples/s，配额占用不称硬件利用率。R8保护同状态评分，不保证全程JCT不退化。

源码执行提交、快照、输入和最终交付提交分别记录，避免自引用。所有旧文件与旧引用保留；只推新分支，不合并main、不强推。真实网络权限阻断时交付本地完整证据与错误。
