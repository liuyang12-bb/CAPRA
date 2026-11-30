# CAPRA-CoPack R10 总入口

实际状态：37/42 COMPLETE_PASS；{'COMPLETE_PASS': 37, 'CELL_TIMEOUT': 5}。所有性能仅完整审计合格格；不足12主实例时不冒充全体。

- [设计](docs/CAPRA_COPACK_R10_OPPORTUNITY_DESIGN.md)
- [预检](docs/CAPRA_COPACK_R10_PREFLIGHT.md)
- [固定合约机制](docs/CAPRA_COPACK_R10_MECHANISM.md)
- [实际结果](docs/CAPRA_COPACK_R10_OPPORTUNITY_RESULTS.md)
- [全部原始与分析](runs/copack_opportunity_r10/)
- [42格状态](runs/copack_opportunity_r10/matrix_ledger.json)
- [预算及每次命令](runs/copack_opportunity_r10/budget_ledger.json)
- [冻结manifest](configs/experiment_manifest_copack_opportunity_r10.json)
- [输入及溯源](data/copack_opportunity_r10/)
- [未完成清单](runs/copack_opportunity_r10/analysis/remaining_cells.json)
- [原始用户任务](runs/copack_opportunity_r10/USER_TASK_R10.txt)

R9基线ca5436c51dd1d4386a780655b46c47ba0ed03f70；算法513f17245cb94c1a1c7cf7cdda264588606a2f51；执行源码提交与快照见freeze_receipt，最终交付与远端验证另见Git及交付回执。复现/核验/续批规则见结果报告。


## 证据解释补充

优先阅读[九项问题的证据解释与限制](docs/CAPRA_COPACK_R10_INTERPRETATION.md)，其中分开CPU/RAM、AUX/P、删失、恢复与长尾，并链接全部配对极值和资源供给诊断。
