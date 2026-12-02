# CAPRA-FK 收益归因与泛化

独立分支为 `capra/fk-attribution-generalization-v1`，基线为 `codex/capra-v2-fkr-opportunity` 的 `18dc1173d88fe74e43125e67a3cccb7b0d7afbf7`。基线工作树干净。复用已封存的 32 格归档时校验事件与输入，S2 与 S3 只保留一份独立证据。

## 结果与审计入口

- [总报告和算法建议](CAPRA_STUDY_SUMMARY.md)
- [E1 收益归因](CAPRA_F_ATTRIBUTION_REPORT.md) · [E2 迁移成本](CAPRA_MIGRATION_COST_REPORT.md) · [E3 资源压力](CAPRA_RESOURCE_PRESSURE_REPORT.md) · [E4 轨迹泛化](CAPRA_TRACE_GENERALIZATION_REPORT.md) · [E5 Oracle Gap](CAPRA_ORACLE_GAP_REPORT.md)
- [E1/E2 原始账本](verified_runs/) · [E3 首次结果](resumed_runs/E3/) · [E3 续跑与发布路由](extended_pressure/) · [E4 原始账本](resumed_runs/E4/) · [完整校验](verification.json)

| 阶段 | 注册设计 | 证据范围 |
|---|---|---|
| E1 | 两条原轨迹、公开模板与历史 CN/CM、6 个策略条件。36 格闭环配对，18 条既有对照及 18 条新轨迹。固定合约另行对照。 | 表内分别标明公开模板和合成敏感性 |
| E2 | 公开模板的两条原轨迹、4 种候选策略、5 个成本系数与 5 个 H。两组单因素扫参共享 M2/H180。 | 系数及评分窗口敏感性。以 M2/H180 为主 |
| E3 | 保留 40 GPU 和 6 台节点，4 种工作负载、7 个不同压力配置、4 种策略，共 112 格。 | 公开模板下的受控资源与应用组成变化 |
| E4 | 10 条分别抽样的原请求到达轨迹、4 种策略，共 40 格。 | 同分布请求的到达方式泛化 |
| E5 | 4–8 作业、2 台同卡型节点的精确离散放置，各含一组恢复锁与无锁情形。 | 公开表与历史合成响应中的局部 Φ 缺口 |

实验加载历史运行器的隔离副本。K-only 先运行原 K，构造失败时用原 F 执行这一轮，并记录失败。零成本会消除物理启动、恢复和重配的新增延时。Sia Allocation 始终使用原重启先验，零成本实验的训练历史仍可改变后续 GPU 选择。计量沿用修正后的训练、恢复和整轮预留 GPU·秒。所有新轨迹先通过独立 v2 审计，再核对三类 GPU·秒与逐段记录的恒等式。

公开模板中的 CPU 与 RAM 响应来自同一矩阵。E3 以每个应用对增加 CPU、减少 RAM 的实测映射差值分类。CPU 主导也可能在 RAM 极低时受到影响。E4 的原请求没有 GPU 类型字段，应用的各类型性能模型随原请求保留，实际部署类型和数量由 Sia 决定。轨迹抽样种子写入配置，运行器随机种子保持 0。

## E1 零成本审计修正

旧通用审计在成功运行后断言迁移成本严格为正。系数 0 的物理换机仍有迁移事件，因此该断言拒绝了已完成的反事实轨迹。首次尝试保存在 `runs/E1`。修订把通用审计的费用定义域改为非负，精确费用仍由独立 v2 审计按应用、GPU 类型和实验系数复算。前后运行器只有隔离目录中的审计文件存在此差异。重新审计读取原始结果的副本，逐字节保留起始状态、事件和终止记录，补充审计存档写到 `verified_runs/E1`。E2 使用 `formal_manifest_v2.json` 的指纹，E3 续跑与 E4 使用 `formal_manifest_v3.json`，两个版本的调度输入、策略和默认参数相同。独立预检已覆盖默认 FKR 的 40 轮严格相等、W4 双压力以及 H=60/成本=1.5 的原始日志审计。

## 复现

E3 第一轮运行在执行环境重连时中断。原始运行保存在 `verified_runs/E3`，其中 37 格通过审计。续跑入口从原始事件重新核验已通过的单元，统一写入 `resumed_runs/E3`，E4 写入 `resumed_runs/E4`。两份已完成但卡在画像精度断言的结果用修正后的审计复查。其余未完单元按冻结清单从头运行，原始未完记录保存在第一次运行目录或同阶段的 `interrupted` 子目录。[审计诊断](CAPRA_E3_AUDIT_NOTES.md)

触及运行器墙钟或观察轮数护栏时，原始截尾事件继续保存。`extend.py` 在副本中重建并复验已观测前缀，再交由原调度器产生余下轮次。`release.py` 以各格原始结果和审计续跑构造发布路由。E4 以 E1 至 E3 的完整审计结果为启动条件。已归档数据可直接运行 `verify_study.py` 核对结果、输入和逐轮账本。

在本分支的仓库根执行。正式运行使用 Python 3.10.10、NumPy 1.26.4、SciPy 1.13.1、CVXPY 1.6.5 和 SCS 3.3.2。仿真和绘图的依赖版本见 `requirements_v2.lock.txt`。为新产物指定新目录。输入生成目标为同目录的 `inputs`，归档中的同名输入可直接复制到隔离运行区。

```powershell
$py = '.\.venv\Scripts\python.exe'
$study = 'experiments/capra_fk_generalization'
$runtime = '.cache/capra_fk_runtime_repro'
$results = '.cache/capra_fk_result_repro'
& $py -X utf8 -B "$study/harness.py" prepare $runtime
Copy-Item -LiteralPath "$study/inputs" -Destination "$runtime/data/study" -Recurse
& $py -X utf8 -B "$study/replay.py" $runtime '.cache/capra_fk_replay_repro'
& $py -X utf8 -B "$study/harness.py" run $runtime --results $results --manifest "$study/e1_e2_manifest.json" --stage E1
& $py -X utf8 -B "$study/pipeline.py" run $runtime "$study/formal_manifest_v3.json" --results $results
& $py -X utf8 -B "$study/oracle.py" $runtime '.cache/capra_fk_oracle_repro.json'
& $py -X utf8 -B "$study/oracle.py" $runtime '.cache/capra_fk_oracle_public_repro.json' --family public
& $py -X utf8 -B "$study/verify_study.py" --resumed "$study/resumed_runs" --pressure-release "$study/extended_pressure/release" --out '.cache/capra_fk_verification_repro.json'
```
