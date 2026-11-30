# CAPRA-CoPack V1 实验复核

冻结清单 SHA256 为 6be17d43d4fbb0b8150e071eb571f49a2f2ac201f5dd83b0e922c238ad74ea1c。闭环格状态为 {'COMPLETE': 32, 'PENDING': 6}。原始证据完整且通过复核的配对共 18 个。按配对中两格作业全完成的口径统计完整 JCT，求解决策墙钟未加入模拟 JCT。

## 六规模决策快照

fixture 使用经过验证的合成 W，只计 CoPack 附加开销。upstream 计入真实 SmartGpuStage 模拟上游。P 分位数采用 nearest rank。样本少于 100 时 P99 不稳定。CPU 核秒是该规模与口径样本的累计进程 CPU 时间。同一口径的各计时行共享一个 CPU 核秒和进程峰值 RSS。

| GPU | 口径 | 计时 | n | P50 s | P95 s | P99 s | Max s | CPU 核秒 | 峰值 RSS MiB |
|---:|---|---|---:|---:|---:|---:|---:|---:|---:|
| 40 | fixture | copack_seconds | 270 | 0.293 | 0.463 | 0.521 | 0.540 | 82.297 | 24.484 |
| 40 | upstream | gpu_stage_seconds | 270 | 0.090 | 0.228 | 0.282 | 0.287 | 195.734 | 134.254 |
| 40 | upstream | copack_seconds | 270 | 0.522 | 0.866 | 0.902 | 0.907 | 195.734 | 134.254 |
| 40 | upstream | controller_seconds | 270 | 0.663 | 1.041 | 1.132 | 1.154 | 195.734 | 134.254 |
| 128 | fixture | copack_seconds | 270 | 1.015 | 1.022 | 1.025 | 1.029 | 270.438 | 29.719 |
| 128 | upstream | gpu_stage_seconds | 180 | 0.284 | 0.823 | 0.891 | 0.915 | 303.047 | 168.473 |
| 128 | upstream | copack_seconds | 180 | 1.186 | 1.245 | 1.273 | 1.284 | 303.047 | 168.473 |
| 128 | upstream | controller_seconds | 180 | 1.482 | 2.066 | 2.125 | 2.131 | 303.047 | 168.473 |
| 256 | fixture | copack_seconds | 270 | 1.221 | 1.229 | 1.237 | 1.260 | 326.469 | 29.207 |
| 256 | upstream | gpu_stage_seconds | 180 | 0.584 | 2.151 | 2.365 | 2.367 | 501.781 | 214.270 |
| 256 | upstream | copack_seconds | 180 | 1.534 | 1.632 | 1.686 | 1.723 | 501.781 | 214.270 |
| 256 | upstream | controller_seconds | 180 | 2.143 | 3.745 | 4.028 | 4.049 | 501.781 | 214.270 |
| 512 | fixture | copack_seconds | 270 | 1.635 | 1.648 | 1.654 | 1.657 | 437.031 | 29.828 |
| 512 | upstream | gpu_stage_seconds | 180 | 1.268 | 6.620 | 6.899 | 6.940 | 1057.125 | 334.691 |
| 512 | upstream | copack_seconds | 180 | 2.263 | 2.359 | 2.543 | 2.547 | 1057.125 | 334.691 |
| 512 | upstream | controller_seconds | 180 | 3.591 | 8.989 | 9.249 | 9.356 | 1057.125 | 334.691 |
| 1024 | fixture | copack_seconds | 270 | 2.062 | 2.087 | 2.105 | 2.110 | 549.750 | 32.637 |
| 1024 | upstream | gpu_stage_seconds | 120 | 2.653 | 3.290 | 3.380 | 3.415 | 792.688 | 217.559 |
| 1024 | upstream | copack_seconds | 120 | 3.345 | 3.626 | 3.701 | 3.830 | 792.688 | 217.559 |
| 1024 | upstream | controller_seconds | 120 | 6.045 | 6.786 | 6.900 | 7.088 | 792.688 | 217.559 |
| 2048 | fixture | copack_seconds | 270 | 2.516 | 2.549 | 2.569 | 2.576 | 672.188 | 39.324 |
| 2048 | upstream | gpu_stage_seconds | 120 | 6.714 | 9.024 | 9.649 | 9.723 | 1740.734 | 341.367 |
| 2048 | upstream | copack_seconds | 120 | 5.109 | 5.673 | 5.934 | 6.040 | 1740.734 | 341.367 |
| 2048 | upstream | controller_seconds | 120 | 11.867 | 14.395 | 14.885 | 15.107 | 1740.734 | 341.367 |

## 搜索质量和证书覆盖

“已验证改善”在 fixture 中指有效快照输出，在 upstream 中只计成功发布。主分提升统计使用预测模型，实际闭环 JCT 单独给出。

| GPU | 口径 | 样本 | 已验证输出/发布 | 发布/有效改善 | 返回 W | 发布超时 | 完成区域证书 | 未认证区域 |
|---:|---|---:|---:|---:|---:|---:|---:|---:|
| 40 | fixture | 270 | 270 | 180 | 90 | 0 | 60 | 1920 |
| 40 | upstream | 270 | 270 | 180 | 90 | 0 | 0 | 2160 |
| 128 | fixture | 270 | 270 | 180 | 90 | 0 | 519 | 2551 |
| 128 | upstream | 180 | 176 | 117 | 59 | 4 | 353 | 596 |
| 256 | fixture | 270 | 270 | 180 | 90 | 0 | 196 | 1208 |
| 256 | upstream | 180 | 0 | 0 | 0 | 180 | 182 | 492 |
| 512 | fixture | 270 | 270 | 179 | 91 | 0 | 140 | 992 |
| 512 | upstream | 180 | 0 | 0 | 0 | 180 | 51 | 199 |
| 1024 | fixture | 270 | 270 | 82 | 188 | 0 | 0 | 294 |
| 1024 | upstream | 122 | 0 | 0 | 0 | 120 | 0 | 0 |
| 2048 | fixture | 270 | 270 | 0 | 270 | 0 | 0 | 0 |
| 2048 | upstream | 122 | 0 | 0 | 0 | 120 | 0 | 0 |

## 闭环平均 JCT 配对

| 实例 | 方法 | 基线状态 | 方法状态 | 基线 JCT s | 方法 JCT s | 变化 % | 改善/持平/退化作业 |
|---|---|---|---|---:|---:|---:|---|
| E1_seed0 | CAPRA-CoPack | COMPLETE | COMPLETE | 2216.075 | 1899.463 | -14.287 | 59/8/13 |
| E1_seed0 | FIXED-W | COMPLETE | COMPLETE | 2216.075 | 1996.188 | -9.922 | 56/10/14 |
| E2_seed0 | CAPRA-CoPack | COMPLETE | COMPLETE | 2757.438 | 2512.975 | -8.866 | 46/7/27 |
| E2_seed0 | FIXED-W | COMPLETE | COMPLETE | 2757.438 | 2593.625 | -5.941 | 44/9/27 |
| E3_seed0 | CAPRA-CoPack | COMPLETE | COMPLETE | 12358.038 | 11769.562 | -4.762 | 43/13/24 |
| E3_seed0 | FIXED-W | COMPLETE | COMPLETE | 12358.038 | 12352.938 | -0.041 | 39/14/27 |
| E4_seed0 | CAPRA-CoPack | COMPLETE | COMPLETE | 5565.900 | 5170.750 | -7.099 | 42/12/26 |
| E4_seed0 | FIXED-W | COMPLETE | COMPLETE | 5565.900 | 5136.238 | -7.720 | 46/9/25 |
| E1_seed1 | CAPRA-CoPack | COMPLETE | COMPLETE | 2196.438 | 1938.112 | -11.761 | 53/6/21 |
| E2_seed1 | CAPRA-CoPack | COMPLETE | COMPLETE | 2756.938 | 2440.250 | -11.487 | 43/11/26 |
| E3_seed1 | CAPRA-CoPack | COMPLETE | COMPLETE | 12785.350 | 12177.550 | -4.754 | 40/13/27 |
| E4_seed1 | CAPRA-CoPack | COMPLETE | COMPLETE | 5815.900 | 5513.788 | -5.195 | 40/18/22 |
| E1_seed2 | CAPRA-CoPack | COMPLETE | COMPLETE | 2185.875 | 1936.388 | -11.414 | 49/15/16 |
| E2_seed2 | CAPRA-CoPack | COMPLETE | COMPLETE | 2754.750 | 2500.025 | -9.247 | 45/6/29 |
| E3_seed2 | CAPRA-CoPack | COMPLETE | COMPLETE | 11587.475 | 11766.875 | 1.548 | 28/14/38 |
| E4_seed2 | CAPRA-CoPack | COMPLETE | COMPLETE | 5248.512 | 5449.275 | 3.825 | 34/16/30 |
| E5_seed0 | CAPRA-CoPack | COMPLETE | COMPLETE | 1344.700 | 1367.812 | 1.719 | 27/18/35 |
| E6_seed0 | CAPRA-CoPack | COMPLETE | COMPLETE | 801.500 | 701.750 | -12.445 | 40/40/0 |
| LG256_seed20261386 | CAPRA-CoPack | PENDING | PENDING | — | — | — | — |
| LG1024_seed20262154 | CAPRA-CoPack | PENDING | PENDING | — | — | — | — |
| LG2048_seed20263178 | CAPRA-CoPack | PENDING | PENDING | — | — | — | — |

## 闭环单格尾部与删失

| 实例 | 方法 | 状态 | 完成/预期 | P95 JCT s | P99 JCT s | Makespan s | 调度 P95 s |
|---|---|---|---:|---:|---:|---:|---:|
| E1_seed0 | SIA-SMART-P | COMPLETE | 80/80 | 2884.000 | 3152.000 | 6354.000 | 0.399 |
| E1_seed0 | CAPRA-CoPack | COMPLETE | 80/80 | 2725.000 | 2905.000 | 6068.000 | 0.730 |
| E1_seed0 | FIXED-W | COMPLETE | 80/80 | 2605.000 | 2863.000 | 6041.000 | 0.448 |
| E2_seed0 | CAPRA-CoPack | COMPLETE | 80/80 | 4117.000 | 6370.000 | 6870.000 | 0.840 |
| E2_seed0 | SIA-SMART-P | COMPLETE | 80/80 | 4582.000 | 6139.000 | 7084.000 | 0.456 |
| E2_seed0 | FIXED-W | COMPLETE | 80/80 | 4366.000 | 6358.000 | 6975.000 | 0.509 |
| E3_seed0 | CAPRA-CoPack | COMPLETE | 80/80 | 19114.000 | 20934.000 | 22714.000 | 0.715 |
| E3_seed0 | SIA-SMART-P | COMPLETE | 80/80 | 19546.000 | 20989.000 | 23606.000 | 0.364 |
| E3_seed0 | FIXED-W | COMPLETE | 80/80 | 18897.000 | 20029.000 | 23037.000 | 0.437 |
| E4_seed0 | SIA-SMART-P | COMPLETE | 80/80 | 12528.000 | 14563.000 | 14751.000 | 0.395 |
| E4_seed0 | CAPRA-CoPack | COMPLETE | 80/80 | 11577.000 | 13605.000 | 13919.000 | 0.671 |
| E4_seed0 | FIXED-W | COMPLETE | 80/80 | 11223.000 | 13561.000 | 14496.000 | 0.433 |
| E1_seed1 | CAPRA-CoPack | COMPLETE | 80/80 | 2716.000 | 3085.000 | 6090.000 | 0.771 |
| E1_seed1 | SIA-SMART-P | COMPLETE | 80/80 | 2727.000 | 3265.000 | 6228.000 | 0.368 |
| E2_seed1 | CAPRA-CoPack | COMPLETE | 80/80 | 3977.000 | 5456.000 | 6902.000 | 0.780 |
| E2_seed1 | SIA-SMART-P | COMPLETE | 80/80 | 4472.000 | 6314.000 | 7345.000 | 0.391 |
| E3_seed1 | SIA-SMART-P | COMPLETE | 80/80 | 19397.000 | 22647.000 | 23847.000 | 0.370 |
| E3_seed1 | CAPRA-CoPack | COMPLETE | 80/80 | 18831.000 | 19931.000 | 22931.000 | 0.663 |
| E4_seed1 | CAPRA-CoPack | COMPLETE | 80/80 | 11503.000 | 13009.000 | 13897.000 | 0.682 |
| E4_seed1 | SIA-SMART-P | COMPLETE | 80/80 | 12019.000 | 12977.000 | 15092.000 | 0.399 |
| E1_seed2 | CAPRA-CoPack | COMPLETE | 80/80 | 2619.000 | 3325.000 | 6195.000 | 0.792 |
| E1_seed2 | SIA-SMART-P | COMPLETE | 80/80 | 2962.000 | 3472.000 | 6429.000 | 0.385 |
| E2_seed2 | SIA-SMART-P | COMPLETE | 80/80 | 3913.000 | 6018.000 | 7111.000 | 0.438 |
| E2_seed2 | CAPRA-CoPack | COMPLETE | 80/80 | 4193.000 | 5153.000 | 6895.000 | 0.804 |
| E3_seed2 | CAPRA-CoPack | COMPLETE | 80/80 | 19737.000 | 19787.000 | 23005.000 | 0.625 |
| E3_seed2 | SIA-SMART-P | COMPLETE | 80/80 | 19920.000 | 21055.000 | 23717.000 | 0.360 |
| E4_seed2 | CAPRA-CoPack | COMPLETE | 80/80 | 11339.000 | 13209.000 | 13909.000 | 0.658 |
| E4_seed2 | SIA-SMART-P | COMPLETE | 80/80 | 12692.000 | 14306.000 | 14717.000 | 0.319 |
| E5_seed0 | CAPRA-CoPack | COMPLETE | 80/80 | 2365.000 | 2894.000 | 5678.000 | 0.507 |
| E5_seed0 | SIA-SMART-P | COMPLETE | 80/80 | 2278.000 | 2721.000 | 5745.000 | 0.330 |
| E6_seed0 | CAPRA-CoPack | COMPLETE | 80/80 | 982.000 | 982.000 | 46582.000 | 0.137 |
| E6_seed0 | SIA-SMART-P | COMPLETE | 80/80 | 982.000 | 982.000 | 46582.000 | 0.120 |
| LG256_seed20261386 | SIA-SMART-P | PENDING | — | — | — | — | — |
| LG256_seed20261386 | CAPRA-CoPack | PENDING | — | — | — | — | — |
| LG1024_seed20262154 | SIA-SMART-P | PENDING | — | — | — | — | — |
| LG1024_seed20262154 | CAPRA-CoPack | PENDING | — | — | — | — | — |
| LG2048_seed20263178 | SIA-SMART-P | PENDING | — | — | — | — | — |
| LG2048_seed20263178 | CAPRA-CoPack | PENDING | — | — | — | — | — |

## 审计边界

原始文件复核异常计数为 0。JSON 附件逐格记录尝试、删失状态、截断原因、证书、轮次开销、恢复和容量证据。W 返回包含无改进的有效决策。有截断且返回 W 的次数另计。区内证书、配额证书和画像压缩区间分别统计。结果来自模型驱动仿真。

## 结果解读

40 GPU 的 32 格均完成，每格 80 项作业。14 个完整 CoPack 对 SIA-SMART-P 配对中，11 个平均 JCT 下降，3 个上升。先算每个相同输入配对的平均 JCT 比值，再对配对比值取几何均值，E1–E6 合计降幅为 6.89%。各类输入的变化如下。

| 场景 | 完整配对 | 平均 JCT 比值的几何汇总变化 |
|---|---:|---:|
| E1 CPU 互补 | 3 | −12.50% |
| E2 CPU 互补 | 3 | −9.87% |
| E3 RAM 互补 | 3 | −2.70% |
| E4 RAM 互补 | 3 | −2.94% |
| E5 资源充分 | 1 | +1.72% |
| E6 稀疏到达 | 1 | −12.45% |

CPU 互补族六个配对均有收益，汇总降幅 11.19%。RAM 互补族汇总降幅 2.82%，E3 seed 2 和 E4 seed 2 分别退化 1.55% 和 3.83%。固定 W 成员消融仅使用预先选定的各场景 seed 0。完整 CoPack 相对消融在 E1、E2、E3 的平均 JCT 分别下降 4.85%、3.11%、4.72%，在 E4 上升 0.67%。这些对照衡量完整分组相对节点内配额优化在闭环中的增量，范围限于四个预选配对。在闭环中，方法的决定改变后续状态，后续 Sia 合约允许自然分叉。

14 个主配对中，P95 JCT 有 11 降、1 平、2 升，配对比值几何汇总下降 4.18%。P99 有 10 降、1 平、3 升，汇总下降 5.03%。闭环共复核 7,696 轮。CoPack 的 3,368 轮中，1,968 轮发布了严格改善，1,400 轮返回 W，其中 486 轮带有区域预算截断。按全部 CoPack 轮次，返回 W 占 41.57%，带截断的 W 回退占 14.43%。CoPack 和 SIA-SMART-P 的各格决策 P95 范围分别为 0.137–0.840 秒和 0.120–0.456 秒，包含前缀证书刷盘。仿真 JCT 与决策墙钟分别核算。

所有六种规模各完成 270 个合成 W 测量。54 个快照用例中 50 个达到预定重复次数。另外四个 1024/2048 GPU、八倍队列用例各保留 30 个合成 W 样本。1024 GPU 的 44、45 号用例在求解器返回 `optimal_inaccurate` 后，Sia 调试输出读取零刚性作业路径中的 `rigid_X.value`，触发 `AttributeError`。2048 GPU 的 53、54 号用例在 `problem.solve` 处返回 CVXPY/SCIPY 求解器错误。此轮沿用冻结上游。对 1024 GPU 的最小后续修复是对空刚性类别跳过这条调试输出，保留求解与物理校验。对应位置见 [Sia 求解和日志分支](../third_party/sia/sia-simulator/sia.py#L1041)。

256–2048 GPU 的 600 次进入完整控制器计时的测量全部触发发布截止。256、1024、2048 GPU 的六格闭环未达到冻结清单要求的同规模成功发布条件，因此没有启动。独立结果中保留具体原因及原始日志。

发布截止发生在联合搜索之后的完整复验和仿真事务预演路径。搜索截止和发布预留都由同一附加期限控制。运行时会再次读取版本、核对实际作业形状并准备完整安装。没有成功发布的计划不计入改善。观测到的附加墙钟可超过目标，所以本实验只支持截止时拒绝发布这一保证。现有计时未把终检、预演、发布和报告序列化各自拆开，无法用这些数据为每个环节分摊超限时间。

高锁和节点成员大范围变化在合成 W 口径测试。真实 SmartGpuStage 快照从空占用进入，真实运行中的 GPU Stage 及动态锁行为另以 40 GPU 闭环证据为准。8 类设备快照包含人工标签，只有合成 W 口径。更换硬件、引入真实迁移或把决策耗时计入作业可见的生效延迟，都需重新验证。R10 使用过不同 GPU stage 的历史结果，只作为项目背景。

## 复现与证据

- [实现与正确性](CAPRA_COPACK_V1_IMPLEMENTATION_REPORT.md)和 [120 项测试收据](../runs/copack_unified_v1/validation/attempt04/receipt.json)。
- [正式冻结清单](../runs/copack_unified_v1/manifest02.json)、[快照汇总](../runs/copack_unified_v1/formal01/summary01.json)、[闭环汇总 CSV](../runs/copack_unified_v1/formal01/closed_loop_summary.csv)和 [独立原始复核](../runs/copack_unified_v1/formal01/independent_audit.json)。
- [正式运行目录](../runs/copack_unified_v1/formal01/)包含每格作业 CSV、输入与终态、轮级日志、搜索前缀证书和尝试流水。第 42 个快照工况的首次协调进程退出后，保留原目录并使用 `attempt02` 续跑。此前已完成的快照没有重跑。

在 V1 工作树中用 Python 3.10 建立 `.venv`，安装 [锁定依赖](../requirements_v2.lock.txt)。下面使用新的结果目录，冻结输入及复验收据取自本分支。

```powershell
$python = '.\.venv\Scripts\python.exe'
$runner = 'scripts/run_copack_unified_v1.py'
$manifest = 'runs/copack_unified_v1/manifest02.json'
$output = 'runs/copack_unified_v1/reproduction01'
& $python -X utf8 -B $runner benchmark --manifest $manifest --output $output
& $python -X utf8 -B $runner run --manifest $manifest --output $output --benchmark "$output/summary01.json"
& $python -X utf8 -B $runner summarize --manifest $manifest --output $output --summary "$output/closed_loop_summary.json"
& $python -X utf8 -B scripts/audit_copack_unified_v1.py --manifest $manifest --formal $output --output "$output/independent_audit.json"
```
