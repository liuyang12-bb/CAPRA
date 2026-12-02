# FK-RA 实现和验证入口

| 模块 | 责任 |
| --- | --- |
| `src/capra/resource_reference.py` | 公共联合画像参考点、资源单位、有限差分、未知画像 |
| `src/capra/resource_pressure.py` | 节点预计需求和硬比例容量账本 |
| `src/capra/resource_aware_placement.py` | 先固定、尝试就地调整、确定性 RA、原子回退诊断 |
| `src/capra/gpu_packing.py` | 多物理节点的精确同卡型放置延伸 |
| `src/capra/identity_multi.py` | 等价组匹配、锁和 RA 物理固定保护 |
| `src/capra/placement_fk_ra.py` | F、FK、RA、FK-RA 与历史 FKR 独立入口 |
| `src/capra/runner_fk_ra.py` | Sia GPU 合约、统一提交、逐轮执行计量 |
| `src/capra/audit_fk_ra.py` | 从原始事件独立对账，生成逐作业、节点资源和压力表 |

单卡型两节点历史 K 仍走原 DP。更大同卡型组用新精确 DP 检查同一个比例可行域。等价组优化先检查恢复锁及需要固定的物理身份。双节点旧模式沿用原实现。托管配额的正式求解复用 `NodeAllocator`；测量包装记录时间和调用次数，未知画像仅开放原比例资源对。

每轮事件保存 Sia 原始 GPU 输出、修复后合约、稳定参考、候选评分、身份映射、RA 前后压力、提交预测、迁移成本和实际训练分段。CPU/RAM 与 rho 的对照在 `node_resources.csv`。有效训练 GPU·秒按每段实际时长计量，额外恢复和整轮分配各有单独字段。审计复算锁定、GPU 与批大小合约、所有节点容量、恢复余额、Φ 分数、候选与物理节点保护。

三条 40 GPU 历史入口各 40 轮对账。Sia-P、F、FK 的 GPU 配置、锁、配额、候选、Φ、作业完成时刻、训练进度和三类 GPU·秒均逐项相同。旧 22 项测试和新增机制测试在 `checks/` 保存实际结果，新增测试包含 27 秒 × 2 GPU = 54 GPU·秒。
