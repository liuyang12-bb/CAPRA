# CAPRA FK-RA 与 Mixed-64

基线 `9ea38ce89afd36a5f2fd22110b1c522de0abcafc`。独立实验分支 `capra/fk-ra-mixed-64-v1`。

- [基线源码审计](CAPRA_FK_RA_BASELINE_AUDIT.md) · [算法设计](CAPRA_FK_RA_DESIGN.md) · [实现与回归](CAPRA_FK_RA_IMPLEMENTATION.md) · [联合画像引用](CAPRA_RESOURCE_REFERENCE.md)
- [负载与集群](CAPRA_MIXED64_WORKLOAD_DESIGN.md) · [正式矩阵](CAPRA_MIXED64_EXPERIMENT_PLAN.md) · [结果和证据范围](CAPRA_MIXED64_RESULTS.md)
- [冻结输入与来源](inputs/) · [历史回归证据](checks/) · [首次矩阵与失败诊断](runs/) · [R1 回退规则与结果](CAPRA_MIXED64_LOCK_QUOTA_R1.md)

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
& $py -X utf8 -B "$study/analysis/report_results.py" --root $out --output '.cache/mixed64_report'
```

单个 64 GPU 仿真可通过 `python -m capra.runner_fk_ra --help` 查看入口。原始账本为 `events.jsonl.gz`，另有逐作业 CSV、压力 CSV、节点资源 CSV 和校验文件。

归档的首次 85% 矩阵因为 6401 RA-only 的锁定比例配额冲突停止。复现首版失败时使用提交 `231811f68308254b2a5982a055f8ecb5ca794d6f` 及其文档。R1 运行命令见上方，原失败现场的 R1 边界验证由 `analysis/verify_lock_quota_replay.py` 执行，验证运行须保存在独立实验工作树。

R1 初次正式尝试跨过原配额冲突，随后遇到固定节点的纯 GPU 碎片。使用相同冻结版继续原矩阵的入口为 `analysis/continue_lock_quota_matrix.py`。该驱动器复用 `runs/lock-quota-r1/` 中保存的原始异常和预检，产生独立的 `runs/lock-quota-r1-matrix/`。评估脚本可通过 `--pilot-root runs/lock-quota-r1/pilot` 注入同一预检记录，命令中的路径以实验目录为基准。
