# E3 W4 放置对照与复现

从工作树根运行，使用 Python 3.10 和仓库锁定依赖。稀疏检出需包含 `src/`、`third_party/`、`data/`、`tests/`、`experiments/capra_fk_generalization/inputs/` 和本目录。历史原始账本可通过 Git 对象库读取。

```powershell
$env:PYTHONPATH = (Resolve-Path src).Path
$py = '.\.venv\Scripts\python.exe'
$study = 'experiments/capra_ra_e3_r2'
& $py -X utf8 -B "$study/matrix.py" --workers 4
& $py -X utf8 -B "$study/verify_e3_baseline.py"
& $py -X utf8 -B "$study/replay_placement.py"
& $py -X utf8 -B "$study/summarize_results.py" --require-all
```

`matrix.py` 先执行原始 P2-85，再执行原始 P4-85。两组的 SIA-P、F、FK 通过历史终点、轮数、迁移、种子和输入哈希门槛后，再运行留出轨迹。`--original-only` 只执行原始种子。每格逐轮账本为 `runs/<场景>/<轨迹>/<方法>/raw/events.jsonl.gz`。`raw/per_job.csv` 提供每作业时间分解，`certificate.json` 保留独立 RA 终止时的 GPU 证据。审计收录结尾完整的动态结果，也保留部分运行的前缀。

[R1 源码审计](RA_R1_ALGORITHM_AUDIT.md) · [R2 算法](RA_R2_ALGORITHM.md) · [测试与预检](TEST_REPORT.md) · [实验报告](E3_W4_RA_EXPERIMENT_REPORT.md) · [同状态对照](RA_R1_R2_COMPARISON.md)

## GitHub 版复现入口

GitHub 分支基于 R1 发布版 `76c98d98f985caeacd5b108ae8f211ad4ab756aa`。本地原始 R2 结果提交为 `1516463331f8b369b17c7bc6009ad8814125de4e`。60 格原始账本、失败日志、证书与冻结清单保留原始字节。

从 GitHub 克隆后，用下列入口读取历史 E3 归档提交 `9ea38ce89afd36a5f2fd22110b1c522de0abcafc`。其中 E3/E4 原始输入及基线账本已核对与本地 R1 一致。回放和汇总命令继续使用上方入口。

```powershell
& $py -X utf8 -B "$study/run_published.py" matrix --workers 4
& $py -X utf8 -B "$study/run_published.py" verify-baseline
```

矩阵入口会读取已经完成的运行记录。首次复跑时，可在独立工作树做稀疏检出，保留源码和输入，省略该实验的 `runs/`。逐轮历史校验需要非浅克隆。
