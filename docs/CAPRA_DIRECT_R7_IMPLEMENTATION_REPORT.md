# CAPRA Direct R7 实现与有限验证

{'status': 'PASS', 'groups': 6, 'failures': 0, 'errors': 0, 'wall_seconds': 3.7932539000175893, 'new_closed_loop_smokes': 0, 'training_steps': 0, 'fixed_placement_diagnostics': 8, 'cost_DP_microstates': 32}

固定8个历史状态均为放置级重建；未恢复完整Job或训练闭环。R107 A/B必须通过；C记录完整D_L真实表现而不要求最优。

原D构造与新D_L的最小复制差异仅为试放后添加remaining-loss DP及Q比较器，排序、锁起点、allocator、完成性规则不变。独立审计保留原资源/费用/训练账本数学，并显式审核K/C及新DP。

验证原始证据：`runs/direct_guard_r7/development/tests/attempt02/artifacts/`，包含32个微状态穷举、8个完整诊断输入/候选/轨迹以及所属进程树清理。完整smoke=0，Job.step=0。

正式性能结果另见CAPRA_DIRECT_R7_RESULTS.md；验证通过不表示性能胜出。
