# CAPRA Direct R7 总入口

有效新正式结果8/8；合格历史复用20/20。G=F/K/C+原D；GL=同保护+D_L。开发回归，不是新holdout；未推送。

- [算法设计](docs/CAPRA_DIRECT_R7_DESIGN.md)
- [中文结果报告](docs/CAPRA_DIRECT_R7_RESULTS.md)
- [manifest](configs/experiment_manifest_direct_guard_r7.json)
- [原始单元与全部attempt](runs/direct_guard_r7/CAPRA_V2_DIRECT_GUARD_R7/)
- [完整结果、配对、机制和图表](runs/direct_guard_r7/analysis/)
- [预算](runs/direct_guard_r7/budget_ledger.json)
- [历史复用资格](runs/direct_guard_r7/historical_reuse/)
- [最终校验](runs/direct_guard_r7/final_verification.json)

复现/只读verify/report/原窗口续作命令见中文报告。封存后正式入口不会重新开始实验；旧R4/R5/R6保持。

手动push：`git push -u origin capra/direct-guard-r7`。



## 本轮实际结论与验证入口

共同保护G对R6 Direct可比4场景：均值改善4、相等0、退化0。
前瞻GL对G可比4场景：均值改善0、相等1、退化3。零增量不改参重跑。

|场景|R6 Direct mean|G mean|GL mean|G/R6均值改善%|GL/G均值改善%|GL/G P99改善%|
|---|---|---|---|---|---|---|
|saturn7_dense05_original|932.5000|921.5500|921.5500|1.1743|0.0000|0.0000|
|saturn7_dense05_cm|981.6750|893.8500|917.6500|8.9464|-2.6626|-3.6781|
|saturn8_dense05_original|1126.3125|1120.6750|1128.3250|0.5005|-0.6826|-0.6015|
|saturn8_dense05_cm|1103.8500|999.6125|1012.9750|9.4431|-1.3368|-8.4587|

正值代表改善；负结果和尾部退化保留，完整P95/P99/个体差异见结果报告。G是共同保护包，不未经消融拆分K/C；R107的固定前缀修复与最终JCT增量分别评价。

- [实现与有限验证报告](docs/CAPRA_DIRECT_R7_IMPLEMENTATION_REPORT.md)
- [固定8个状态诊断索引](runs/direct_guard_r7/development/tests/attempt02/artifacts/diagnostics_index.json)
- [32微状态独立穷举证据](runs/direct_guard_r7/development/tests/attempt02/artifacts/cost_dp_microstates.json)
- [完整候选机制](runs/direct_guard_r7/analysis/candidate_mechanisms.csv)
- [逐作业配对](runs/direct_guard_r7/analysis/paired_jobs.csv)
- [最差任务GPU/batch/训练轨迹](runs/direct_guard_r7/analysis/worst_trajectories.json)
- [准备时间单独记账](runs/direct_guard_r7/preparation_time_accounting.json)

源码：`src/capra/placement_direct_guard_r7.py`、`remaining_loss_direct_r7.py`、`construct_lookahead_r7.py`；共享正式入口`src/capra/runner_direct_guard_r7.py`。

在仓库根目录可只读复核、重建分析：

```powershell
.\.venv\Scripts\python.exe -X utf8 -B scripts/verify_direct_guard_r7.py
.\.venv\Scripts\python.exe -X utf8 -B scripts/report_direct_guard_r7.py
```

本轮已经封存，运行入口拒绝再次续作。手动推送：`git push -u origin capra/direct-guard-r7`。
