# CAPRA-CoPack Unified V1 实现与正确性

V1 从 R10 冻结规格 `1855d507d5aec390f9a428a0920a764a4ee3e2c3` 创建。独立入口复用同一 `SmartGpuStage` 输出的选中作业、GPU 类型、GPU 数量、物理节点和实际 batch 合约。SIA-SMART-P 发布经过验证的比例见证 W。CAPRA-CoPack 从同一个 W 出发，固定成员消融只调用同一个节点配额束。

## 源码与调用关系

| 位置 | 职责 |
|---|---|
| [SmartGpuStage](../src/capra/gpu_stage_r3.py#L74)、[Sia](../third_party/sia/sia-simulator/sia.py#L1150) | 共享 GPU 阶段。真实 Sia 合约与物理 slot 编号经 adapter 物化，保留实际复制的 batch |
| [runtime.py](../src/capra/copack_unified/runtime.py)、[models.py](../src/capra/copack_unified/models.py)、[witness.py](../src/capra/copack_unified/witness.py) | W、真实占用与释放义务、投影容量、逐作业 DP 合约、精确锁及性能保护 |
| [profiles.py](../src/capra/copack_unified/profiles.py)、[scoring.py](../src/capra/copack_unified/scoring.py) | 规范十进制、有理双线性插值、联合 Q→q 候选，固定 W 参考及整数恢复加权分数；复用 [costs.py](../src/capra/costs.py) 的转移分类 |
| [node_index.py](../src/capra/copack_unified/node_index.py)、[budget.py](../src/capra/copack_unified/budget.py) | 带子树 `max G_opt` 的六棵持久 AVL；限额、种子轮转、区域开区与首叶预留 |
| [scheduler.py](../src/capra/copack_unified/scheduler.py)、[group_search.py](../src/capra/copack_unified/group_search.py)、[quota_beam.py](../src/capra/copack_unified/quota_beam.py) | 唯一搜索流程。固定阶段结束后冻结区域基点，按业务键选择经过验证的整组补丁。分别输出 quota、group、profile compression 和未覆盖机会 |
| [transaction.py](../src/capra/copack_unified/transaction.py)、[Job](../third_party/sia/sia-simulator/job.py#L319) | 在副本上调用原 `commit_v2`、`reallocate`、`migrate`，通过合同、恢复与版本校验后一次安装作业表。正式执行继续使用原 `Job.step` |
| [实验入口](../scripts/run_copack_unified_v1.py)、[experiments.py](../src/capra/copack_unified/experiments.py)、[snapshots.py](../src/capra/copack_unified/snapshots.py) | 输入冻结、独立轮级复算、六规模快照、闭环、进程树回收及证据归档 |

源码核查的适配差异包括 GPU Stage 默认使用同类型第一台节点的 GPU 宽度，旧比例计算与响应缓存使用浮点数，旧 `commit_v2` 逐作业写状态。V1 给相同类型的不同 GPU 宽度返回明确交接失败，用微单位取整和精确插值独立验收 W，并只在仿真 Job 副本上执行逐作业更新。比例见证的非锁配额以物理节点容量为准。保护参考在 W 固定，异构目的节点没有合法 W 锚坐标时，该点占用原始尝试限额后过滤。

R10 的历史节点分配、RAM 补充及候选放置方法仍供历史实验重现。V1 使用一个共享的恢复加权配额求解器。固定成员组可整体保留已验配额，区域替换使用固定时点的完整基点。线上保留点域和区域域存在剪枝与配额束间隙，连续配额和全局放置均没有通用近似比。

## 证据与适用范围

N1 的指定两节点区域找到 pivot 加三名同节点 resident 的完整交换，整数主分增加 166,666,665。N2 找到四节点环，增加 972,222,220。两例分别达到同一有限 Q 和 q 域的离线最优，首区主分 gap 为 0。五节点环离线可增加 966,666,664，在线区域边界排除这次组合，保留 W。三节点八作业测试覆盖 CPU-only、RAM-only、CPU/RAM 联合和中性画像。

Vendored Sia 的实际运行测试覆盖单节点 1、2、4、8 GPU 的同步 DP，复核了原始 `update_local_bsz`、`step` 和实际 `(num_nodes,num_replicas,atomic_bsz)` 画像键。宽度大于一的 DP 拒绝为 `UNSUPPORTED_DP_CONTRACT`，Pipeline/Hybrid 拒绝为 `UNSUPPORTED_PARALLEL_MODE`。异常和版本竞态注入覆盖原 Job 对象、恢复事件和资源计划的完整回滚。

§4.2 每名被扫描的 resident 最多检查另外 `h−1` 台节点，最多扫描 `b` 名同节点作业后保留 `Br` 名。候选边检查因此以 `D_open·h·b·(h−1)` 为界，每区域新增画像至多 `1+h·Br·(h−1)=37`。规格表的 `D_open·h·Br·K` 在首期 `b=K=8, Br=h−1=3` 数值恰好相等。40 GPU 为 1,536 条，2048 GPU 为 16,320 条。按 `Br` 提前停止 resident 排名会改变算法。

实验使用公开模板映射及合成敏感性曲线。仿真单节点合约不独立建模共置干扰、NUMA、PCIe、网络和存储 I/O。真实硬件应另测同 GPU 类型、GPU 数量、batch、CPU 与 RAM 的二维响应和迁移生效时间。当前事务保证只覆盖模拟器计划安装，真实硬件执行器未接入。
