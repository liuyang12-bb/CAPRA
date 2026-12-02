# CAPRA v2 机制机会实验

开始时工作区为 `codex/typetune-experiments-v1`，HEAD 为 `da59038a94aadf3d0a83abe7ca8bc9ce4d00e1a9`。本研究使用 `capra/v2-20261122` 的交付提交 `0b87934ae558960921889b01d14502155fb0c41c`，该版算法首次提交为 `2517e5cd6bfd93f094b728e226478d4cf56cc45f`。固定合约程序从交付提交直接读取 Python 包，在临时目录导入原版 Placement、NodeAllocator、身份稳定、迁移计费和评分代码。产物全部保存在本实验目录。

## 场景和负载

| 场景 | 响应 | 问题与观察单位 |
|---|---|---|
| S1 | CN | 检查同类型 GPU 上两项 CIFAR 与两项低敏感作业能否重新配对，以及释放的 CPU 能否增加实际训练进度。 |
| S2 | CM | CIFAR 属于 C，DeepSpeech2 属于 M，BERT 属于 N。检查 M 超出比例内存获得的响应增益、N 释放量和共置时长。 |
| S3 | CM | 对 C+N、M+N、C+M+N 分别查询完整二维配额，再比较相同六项作业的完整布局。动态部分与 S2 共享输入和容量，是对同一负载的不同机制分析。 |
| S4 | 公开模板 | 读取真实训练进度和原应用恢复费，在整组比较中检查保留、迁移与锁。按实际剩余墙钟时间分为至多 60 秒、超过 60 且至多 180 秒、超过 180 秒。实际剩余工作量用本轨迹终点 progress 减当前 progress，仅用于事后诊断。 |

两条动态输入为原 W2、W6 全部 80 作业，保留到达时刻和顺序、应用、GPU 请求、batch、训练目标和 GPU 性能模型。40 卡原集群有三种 GPU，每种两台节点。S1–S3 静态采用两台各 8 GPU、24 CPU、500 GB 的 DGX-EXT。从封存日志挑选各角色和卡数对应的真实作业、GPU 类型和微批配置，再按指定布局组合。固定合约属于受控构造。

三份矩阵逐字节取自 Git。公开表沿用 v2 的 Synergy 模板映射。CN 和 CM 来自历史场景版本 `81b1109`，标注为 `synthetic_sensitivity`。C 取 CIFAR 映射模板在 62.5 GB/GPU 的 CPU 切片，保留原有九点 CPU 轴。N 在合法域恒为 1。M 沿用历史 RAM 切片并保留原有五点主存轴。所有配额均由联合插值接口查询。[来源及哈希](static/provenance.json)

## 动态矩阵与解释规则

计划矩阵为四场景 × 两负载 × 四方法，共 32 格，固定种子 0、周期 60 秒、评分窗口 180 秒。预检发现的正确性问题触发停止条件，本目录的正式动态单元执行数为 0。[独立问题报告](CORRECTNESS_STOP.md)

比例组使用本轮 Sia 物理参考和比例辅助配额，并单列原始、恢复锁修正、等价身份稳定后的节点与差异。历史 v2 的 SIA-P 会执行后两步。若需要严格逐节点等同于原始 Placer，应显式单列原生物理节点对照及不可执行轮。F 只调用 fixed，FK 仅调用 fixed 和 retained，FKR 再调用 reordered。选择规则沿用 v2。同一状态下候选共享逐作业 GPU、batch、当前配额及锁。独立闭环则使用同一 Sia 策略分别推进，记录首次合约分叉。正式比较须核验构造调用和实际提交。

主要指标为同场景 FK 相对 F、FKR 相对 FK 的平均及 P95/P99 JCT，同时报告 P50、makespan、各作业等待/训练/恢复时间及实际迁移。记录每轮候选可行性、选择次数、失败原因、差分 sum-rho、Phi、CPU/RAM-only 更新和锁。节点逐轮记 GPU/CPU/RAM、同机作业及各自 rho，通过同状态完整候选记录被迁移作业和其余同机作业的变化。按模拟时间累计 C/N、M/N、C/M/N 的可共置及实际共置时间，检验“持续机会”。记录决策中位/P95/最大时间。分别统计未入选的活跃作业、候选构造失败和不可执行合约；按卡型统计空闲卡总数、单节点最大连续可分配 GPU 数及有空卡却放不下目标形状的轮次。

每作业 goodput 取训练进度增量除以相应时间，并注明训练时间或端到端 JCT 分母。跨应用的聚合采用各作业已完成训练目标的比例之和除以轨迹观察时长，另保留各应用原始 progress 增量。GPU 分开记录分配、实际训练及恢复 GPU·秒。仿真没有硬件 SM 利用率。决策依据为配对完整闭环 JCT、尾部、额外计算和恢复，静态得分作为机制证据。当前尚无本矩阵最终 F/FK/FKR 取舍。

## 复现已完成的检查

在仓库根目录运行。输出位置请使用新路径，命令会保留既有记录。

```powershell
$p = 'experiments/capra_v2_fkr_opportunity'
$py = '.\.venv\Scripts\python.exe'
& $py -X utf8 -B "$p/check_gpu_time.py" --output "$p/gpu_time_recheck.json"
& $py -X utf8 -B "$p/run_static.py" --output "$p/static_recheck"
& $py -X utf8 -B "$p/diagnostics.py" --static "$p/static_recheck" --output "$p/checks_recheck"
```
