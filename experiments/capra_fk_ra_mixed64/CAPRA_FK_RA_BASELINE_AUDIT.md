# CAPRA FK-RA 基线审计

基线为 `capra/fk-attribution-generalization-v1` 的 `9ea38ce89afd36a5f2fd22110b1c522de0abcafc`。该工作树干净，远端为 `liuyang12-bb/CAPRA`。主工作树位于 TypeTune 分支，存在旧的未跟踪文件。本研究从基线另建工作树和 `capra/fk-ra-mixed-64-v1`。

| 核查项 | 当前实现 |
| --- | --- |
| Sia GPU 合约 | `gpu_stage.GpuStage.choose` 调用原 Sia 求解，返回作业、卡型、卡数、单节点域、微批大小和累积步。恢复锁可能触发共同物理见证修复，只更新节点字段。 |
| F | `identity.reference` 先稳定原比例布局，`Placement.fixed` 用稳定后的 `JobGpuPlan.node` 调用 `NodeAllocator.layout`。 |
| K | `Placement.retained` 首先固定恢复锁，再按 GPU 类型与数量完全相同保留 `current` 的真实节点。其余任务按卡数降序、作业 ID 装箱，以延迟、节点剩余卡数、节点 ID 决定平局。 |
| 恢复锁 | `locks[job_id]` 是完整冻结的 `Allocation`，包含节点、GPU、CPU、RAM 和 rho。`remaining[job_id]` 保存真实剩余恢复秒数。 |
| 新启动或必要重放置 | 用 `current` 判断是否仍有物理部署。`started` 区分首次启动与暂停后恢复。K 不尝试就地保留改变 GPU 形状的作业。RA 先验证这种就地调整。 |
| NodeAllocator | 构造接口接收 GPU 合约、节点、应用映射、响应、当前部署、锁。`layout` 接收完整作业到节点映射，返回完整配额与各节点求解日志。 |
| 参考需求 | `Responses.preferred` 枚举合法的联合画像点和比例配额，优先最高 rho，其次最小归一化占用和配额字典序。原 R 在构造时已调用。 |
| 单位 | `V2Responses` 使用节点上的 GPU 数量归一化每个节点总配额。画像轴的最低 CPU/RAM 各乘一次节点上的作业卡数。 |
| Φ₁₈₀ | `costs.evaluate` 对每作业计算 `rho * max(0, 1-delay/180)`。平局先比总延迟，再比变化数；候选次序是最后平局规则。提交由 `commit_v2` 执行。 |
| 入口 | 基线源码提供 P、F、FKR。E1–E5 隔离运行器加入独立 FK，原始 GPU-seconds 修正也只存在于历史实验的隔离副本。v2.2 需要重用该修正。 |
| 多节点 | 一份合约只在一个物理节点内。原 Sia CAPRA 配置留存 aws 1/2/4 和 dgx-ext/rtx 1/2/4/8 GPU。旧可行性 DP 每卡型至多两台，身份稳定器每完全等价组至多两台。此次扩展每卡型的多物理节点装箱和等价身份匹配；原 Sia 作业跨节点边界继续由冻结目录约束。 |

读取了 v2 设计、E1–E5 汇总、旧审计和 E3 Mixed W4 原始输入与 donor 记录。四应用映射沿用已归档的 Synergy 公共响应。1000 行输入可以保留大于单机形状的原始 GPU 请求，Sia 适配作业在现有合法形状中选择实际 GPU 数。

重新校验了历史 FKR 归档的 702 个文件和 E1–E5 所引用的 234 份事件文件。独立分支的改动只新增 v2.2 模块、相关测试与 Mixed-64 实验文件。
