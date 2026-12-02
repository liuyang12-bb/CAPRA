# 实验归档索引

| 内容 | 位置 |
|---|---|
| 原实验设计、输入和场景 | [设计](CAPRA_OPPORTUNITY_DESIGN.md) · [S1](static/S1.json) · [S2](static/S2.json) · [S3](static/S3.json) · [S4](static/S4.json) |
| 公开响应、CN 与 CM 合成敏感性 | [响应来源](static/provenance.json) · [公开](static/public.json) · [CN](static/cn.json) · [CM](static/cm.json) |
| S1–S3 固定合约、S4 历史复核 | [静态报告](STATIC_RESULTS.md) · [候选原始记录](static/fixtures.json) · [候选配额](static/node_quotas.csv) · [历史恢复](checks/S4_old_trajectory.csv) |
| GPU 用量修复、原六格回归 | [回归报告](GPU_ACCOUNTING_REGRESSION.md) · [双卡探针](corrected_probe.json) · [六格审计](regression_audit/regression.json) · [修复后六格日志](regression/) |
| 冻结配置与复现入口 | [冻结清单](frozen_manifest.json) · [运行脚本](matrix.py) · [审计脚本](metrics.py) |
| 正式逐轮轨迹 | [正式目录](formal/) |
| 正式报告与结果 | [中文报告](CAPRA_OPPORTUNITY_RESULTS.md) · [32 格 CSV](results/results.csv) · [32 格 JSON](results/summary.json) · [性能图 PDF](results/performance.pdf) |
| 作业级差分与 S4 进度 | [逐作业对照](results/details/paired_jobs.csv) · [合约分叉与候选差分](results/details/comparison_details.json) · [S4 作业进度和成本](results/S4_cost_progress.csv) |
| 归档校验 | [文件指纹](bundle_sha256.json) · [校验脚本](checks/verify_bundle.py) |

每个正式单元的 `events.jsonl.gz` 保存当轮 Sia 原始节点、物理锁修正、稳定化参考、全部被调用的候选、GPU 与批配置、Φ、实际迁移与训练分段。每个 `measured` 目录含按作业 ID 汇总的 JCT、训练、等待、恢复、GPU 用量和 goodput，以及逐轮候选分数和逐节点配额。候选节点报告还包含同机应用组合与节点总 rho。第三方作业表记录了留在相同节点但候选 rho 变化的作业。当同 GPU 合约有可用的同轮统计训练速率时，表格同时给出两候选的预计 goodput。

“GPU 碎片”用原 workload 请求作为诊断形状。统计同卡型节点空闲 GPU 合计足以满足请求、但其中任何一台的剩余卡都不足的活跃未入选作业轮。Sia 可按其目录选择别的合法 GPU 数，因此这一列表达形状约束机会。活跃未入选次数与候选不可行次数分别保留。

复现步骤位于回归报告。S2 与 S3 的正式负载、集群和 CM 响应配置相同，保留分别运行的编号和产物。S2 的分析聚焦 RAM 释放，S3 的分析聚焦 CPU 和 RAM 联合共置，两组结果共享设计输入。

在仓库根核验现有归档。

```powershell
.\.venv\Scripts\python.exe -X utf8 -B experiments/capra_v2_fkr_opportunity/checks/verify_bundle.py experiments/capra_v2_fkr_opportunity
```
