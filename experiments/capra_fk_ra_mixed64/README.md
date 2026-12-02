# CAPRA FK-RA 与 Mixed-64

基线 `9ea38ce89afd36a5f2fd22110b1c522de0abcafc`。独立实验分支 `capra/fk-ra-mixed-64-v1`。

- [基线源码审计](CAPRA_FK_RA_BASELINE_AUDIT.md) · [算法设计](CAPRA_FK_RA_DESIGN.md) · [实现与回归](CAPRA_FK_RA_IMPLEMENTATION.md) · [联合画像引用](CAPRA_RESOURCE_REFERENCE.md)
- [负载与集群](CAPRA_MIXED64_WORKLOAD_DESIGN.md) · [正式矩阵](CAPRA_MIXED64_EXPERIMENT_PLAN.md) · [结果和证据范围](CAPRA_MIXED64_RESULTS.md)
- [冻结输入与来源](inputs/) · [历史回归证据](checks/) · [预检与正式账本](runs/) · [CSV 和图表](results/)

在本分支工作树根运行，使用 Python 3.10 和 `requirements_v2.lock.txt` 的依赖。把虚拟环境路径改为实际使用的 Python 路径。下列命令写入独立的复现实验目录。

```powershell
$py = '.\.venv\Scripts\python.exe'
$env:PYTHONPATH = (Resolve-Path './src').Path
$study = 'experiments/capra_fk_ra_mixed64'
$out = '.cache/mixed64_reproduction'
& $py -X utf8 -B -m unittest discover -s tests -p test_fk_ra.py -v
& $py -X utf8 -B "$study/validate_inputs.py"
& $py -X utf8 -B "$study/verify_regression.py"
& $py -X utf8 -B "$study/run_matrix.py" pilot --output $out --workers 5
& $py -X utf8 -B "$study/run_matrix.py" formal --output $out --workers 8
& $py -X utf8 -B "$study/analysis/replay_failed_round.py" --root $out
& $py -X utf8 -B "$study/analysis/report_results.py" --root $out --output '.cache/mixed64_report'
```

单个 64 GPU 仿真可通过 `python -m capra.runner_fk_ra --help` 查看入口。原始账本为 `events.jsonl.gz`，另有逐作业 CSV、压力 CSV、节点资源 CSV 和校验文件。

归档的 85% 正式首批因为 6401 RA-only 的锁定比例配额冲突停止。研究结果报告列出完整冲突算式、首次尝试和同状态重放。新的重跑使用独立输出位置保存诊断。
