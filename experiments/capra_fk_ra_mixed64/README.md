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

归档的首次 85% 矩阵因为 6401 RA-only 的锁定比例配额冲突停止。复现首版失败时使用提交 `231811f68308254b2a5982a055f8ecb5ca794d6f` 及其文档。原失败现场的 R1 边界验证由 `analysis/verify_lock_quota_replay.py` 执行，验证运行须保存在独立实验工作树。

R1 初次正式尝试跨过原配额冲突，随后遇到固定节点的纯 GPU 碎片。以下命令在工作树根运行同一冻结版本的完整矩阵。驱动器复核原始 6401 终止证据和同版预检，并将新运行写入独立目录。审计和报告可以直接读取同分支已归档的 `runs/lock-quota-r1-matrix/`。

```powershell
$r1 = "$study/runs/lock-quota-r1"
$matrix = "$study/runs/lock-quota-r1-reproduction"
& $py -X utf8 -B "$study/analysis/continue_lock_quota_matrix.py" --output $matrix --workers 8
& $py -X utf8 -B "$study/analysis/report_results.py" --root $matrix --pilot-root "$r1/pilot" --output '.cache/mixed64_r1_report' --freeze "$r1/study_freeze.json" --require-complete-matrix --inspect-placement
```

`matrix_coverage.csv` 提供每种方法在每个容量级别的状态。配对区间仅使用双方各自完成全部 1,000 作业的同种子完整运行。`formal_ra_same_state_opportunities.csv` 用单轮的同一份 GPU 合约比较 RA 和当轮最佳 FK，包含节点变化、联合 ρ 和 Φ₁₈₀。`formal_ra_selected_placement.csv` 关联 RA 实际选中时的逐次试放压力、最终配额、节点 ρ 与当轮实际 Goodput。该 CSV 中的 FK 是同状态反事实候选。
