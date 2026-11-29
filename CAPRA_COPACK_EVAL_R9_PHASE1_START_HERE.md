# CAPRA-CoPack R9 Phase1 总入口

固定算法起点：513f17245cb94c1a1c7cf7cdda264588606a2f51；执行源码提交：f283858fb775bf836b3383870c4f6d712f537451。COMPLETE_PASS 23/24；主配对9/10。

- [中文设计](docs/CAPRA_COPACK_EVAL_R9_PHASE1_DESIGN.md)
- [实际结果报告](docs/CAPRA_COPACK_EVAL_R9_PHASE1_RESULTS.md)
- [未执行后续计划](docs/CAPRA_COPACK_EVAL_R9_NEXT_PLAN.md)
- [24格矩阵](runs/copack_eval_r9_phase1/matrix_ledger.json)
- [预算与attempt](runs/copack_eval_r9_phase1/budget_ledger.json)
- [全部分析](runs/copack_eval_r9_phase1/analysis/)
- [原始执行](runs/copack_eval_r9_phase1/CAPRA_COPACK_EVAL_R9_PHASE1/)
- [输入与溯源](data/copack_eval_r9_phase1/)
- [冻结manifest](configs/experiment_manifest_copack_eval_r9_phase1.json)
- [任务原文](runs/copack_eval_r9_phase1/USER_TASK_R9.txt)
- [图PNG/SVG/PDF](runs/copack_eval_r9_phase1/figures/)

新增实验入口src/capra/runtime_copack_eval_r9.py、runner_copack_eval_r9.py；动态N审计audit_copack_eval_r9.py；原R8文件保持。实际复现/只读核验/原预算内resume命令见结果报告。提交与推送仅本次新分支capra/copack-evaluation-r9。

- [证据解释、局限和下一步](docs/CAPRA_COPACK_EVAL_R9_PHASE1_INTERPRETATION.md)
- [Windows I/O故障与未启动格续批](docs/CAPRA_COPACK_EVAL_R9_IO_CONTINUATION.md)
- [编排修订版本](runs/copack_eval_r9_phase1/orchestration_revision02/execution_revision.json)
- [实际每GPU类型的活跃/选中组成](runs/copack_eval_r9_phase1/analysis/actual_active_selected_summary.csv)

最终为23格PASS、1格IMPLEMENTATION_ERROR、0格未启动，9/10主配对。失败P3从未重跑，十实例计划统计与bootstrap留空。
