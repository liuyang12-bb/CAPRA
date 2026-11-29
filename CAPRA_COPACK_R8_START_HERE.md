# CAPRA-CoPack R8 总入口

资源互补感知完整分组放置；保留完整G。

- 设计：docs/CAPRA_COPACK_R8_DESIGN.md
- 中文结果：docs/CAPRA_COPACK_R8_RESULTS.md
- 方法入口：src/capra/placement_copack_r8.py；完整分组：pool_copack_r8.py；联合代理：proxy_copack_r8.py
- 单次GPU/commit：src/capra/runtime_copack_r8.py
- 独立审计：audit_selection_copack_r8.py、audit_pool_copack_r8.py、audit_proxy_copack_r8.py、audit_copack_r8.py
- 验证与固定诊断：manifest.validation_output/artifacts（历次修复凭证同时保留）
- 冻结：configs/experiment_manifest_copack_r8.json；runs/copack_r8/source_snapshot.zip
- 八格状态：runs/copack_r8/matrix_ledger.json
- 原始执行：runs/copack_r8/CAPRA_V2_COPACK_R8/<场景>/<方法>/attempt01
- 主表/改进/机制/案例：runs/copack_r8/analysis/
- 历史资格：runs/copack_r8/historical_reuse/eligibility_index.json
- 时间与进程：runs/copack_r8/budget_ledger.json；control/与development/的process.json
- 图：runs/copack_r8/figures/*.png和*.svg
- 交付核验：runs/copack_r8/latest_verification_receipt.json；final_verification.json

原README及历史均保留。默认本地交付，不自动推送。手工推送精确命令：`git -C "D:/科研启航/CAPRA-copack-r8" push origin capra/copack-r8`。最终本地交付提交SHA见commit及单独交付回执，不写入自身哈希。

- [机制与验证证据补充](docs/CAPRA_COPACK_R8_MECHANISM_EVIDENCE.md)
- [两个小枚举与固定三状态](runs/copack_r8/development/tests/attempt01/artifacts/)
- [历史资格元数据与旧摘要字段修订](runs/copack_r8/tooling_revisions/history_root_adapter_r2/)
