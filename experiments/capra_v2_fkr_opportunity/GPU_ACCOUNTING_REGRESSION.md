# GPU 用量修复与六格回归

修复基于 CAPRA v2 交付提交 `0b87934ae558960921889b01d14502155fb0c41c`。Sia 作业在每个已执行训练段累加段时间乘配额卡数。跨 epoch 的段使用既有的整数秒 `delta`，最后一个训练段在作业完成时截止。恢复仍使用实际经过的恢复时长乘卡数。固定版本的 Sia 启用了基于作业年龄和重启次数的迁移折扣，另一分支才读取 `used_gpu_seconds`。

双卡 `cifar10-1` 在时刻 1,860 秒开始其最后一轮，并在 1,887 秒完成。旧版本把该轮 60 秒都算入训练，记录 120 GPU·秒。新版本只累计 27 秒、54 GPU·秒。该轮没有恢复时间，60 秒调度租期对应的预留仍为 120 GPU·秒。新旧的 30 轮训练分段、进度、批配置、恢复状态和完成时刻一致。[双卡探针](corrected_probe.json)

三类计量使用同一轮日志：

- **有效训练 GPU·秒**＝每个实际训练段的时长 × 卡数之和，与修复后的计数器逐作业逐轮核对。
- **恢复 GPU·秒**＝实际处于检查点恢复、启动或变配的时长 × 卡数，与恢复计数器逐作业逐轮核对。
- **已分配 GPU·秒**＝调度实际提交的整轮预留时长 × 卡数。轮内作业完成后，其预留到下一轮才重新决定。它等于有效训练、恢复和轮末完成后的预留之和。

**有效 GPU 利用率**的分母是 40 张 GPU × 从模拟时刻零到最后观测轮末的秒数。它衡量模型中的有效训练时间。makespan 则从首个作业到达计至最后完成时刻，沿用历史报告。旧版节点侧统计还提供按完成时刻截断的占用，等于有效训练加恢复。

## 原六格复跑

两个原始 80 作业轨迹 × SIA-P、CAPRA-Fixed、CAPRA，共 6 格。新旧 2,168 轮均通过逐事件比较。比较对象包括 GPU 和批配置、每个候选的可行性与完整配额、F/K/R 选择与所有 Φ、锁和恢复余量、迁移事件、训练分段与进度、逐作业完成时间与 JCT。比较排除实测控制器耗时和新增 GPU 计数字段。回归脚本采用 `1e-9` 的浮点绝对容差，另用严格相等复核了全部 2,168 轮。新六格逐一通过原版独立 v2 审计与新增的 GPU 计数审计。封存索引中 97 项内容通过哈希校验，其中 README 从原交付提交核验。[机器可读回归结果](regression_audit/regression.json) · [历史口径重算](regression_audit/archived/) · [修正后计数](regression_audit/corrected/) · [原版 22 项测试](frozen_tests_reverified.log)

| 负载 | 方法 | 有效训练 GPU·秒 | 恢复 GPU·秒 | 已分配 GPU·秒 |
|---|---|---:|---:|---:|
| W2 | SIA-P | 272,846 | 56,700 | 343,980 |
| W2 | F | 250,243 | 49,575 | 312,000 |
| W2 | FKR | 247,407 | 45,315 | 305,880 |
| W6 | SIA-P | 266,146 | 62,950 | 344,220 |
| W6 | F | 235,482 | 54,520 | 300,360 |
| W6 | FKR | 232,824 | 48,780 | 293,580 |

回归完成后生成 32 格的冻结清单。每格日志保留其候选分数与逐段执行。FK 在候选构造入口只调用 F 和 K，比较继续执行原 v2 规则。[冻结输入、源码与顺序](frozen_manifest.json) · [独立运行入口](matrix.py)

## 复现

以下命令在仓库根执行，用新的输出路径保留归档。运行环境使用 CPython 3.10 及 `requirements_v2.lock.txt` 中的依赖。冻结脚本会核查完整的六格新旧回归。

```powershell
$p = 'experiments/capra_v2_fkr_opportunity'
$py = '.\.venv\Scripts\python.exe'
$runtime = '.cache/capra_fkr_reproduce'
$repro = '.cache/capra_fkr_reproduction'
New-Item -ItemType Directory -Path $repro
& $py -X utf8 -B "$p/runtime.py" --root $runtime --prepare
& $py -X utf8 -B "$p/probe.py" $runtime "$repro/probe.json"
& $py -X utf8 -B "$p/matrix.py" regress $runtime --output "$repro/regression"
& $py -X utf8 -B "$p/metrics.py" "$repro/regression" "$repro/audit"
& $py -X utf8 -B "$p/matrix.py" freeze $runtime "$repro/audit/regression.json" "$repro/frozen.json"
& $py -X utf8 -B "$p/matrix.py" run $runtime "$repro/audit/regression.json" "$repro/frozen.json" --output "$repro/formal"
& $py -X utf8 -B "$p/report.py" "$repro/formal" "$repro/report"
& $py -X utf8 -B "$p/checks/compare_closed_loop.py" "$repro/formal" "$repro/report/details"
```
