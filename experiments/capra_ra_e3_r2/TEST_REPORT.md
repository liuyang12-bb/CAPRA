# R2 测试和预检

- 29 项 `test_fk_ra.py` 通过，包含旧 R1 配额恢复锁的原始失败 fixture、旧 F/K 和 Φ 的选择、GPU 装箱以及逐段 GPU-seconds。稀疏检出初次测试缺少两个 R1 fixture，补充原 Git 对象后重跑通过。
- 2 项 `test_ra_e3_r2.py` 通过，验证完整节点的前后联合配额、R2 独立入口、当前物理位置固定以及固定节点 GPU 不可行。
- 原始 W4 P2-85 的 15 轮 RA-R2 预检通过独立账本审计，覆盖试放、GPU 重配置与压力状态更新，配对 JCT 使用正式仿真的完整终点。
- 两个原始场景的六格基线共 24,544 轮与历史账本逐条一致。逐轮比较覆盖 GPU 合约、当前及最终配额、恢复锁、F/K 选择、Φ、训练进度、恢复与完成时刻。冻结的 NodeAllocator、Sia GPU 阶段、训练执行、恢复成本和历史输入与 R1 字节一致。[逐轮回归回执](historical_round_regression.json)

```powershell
python -X utf8 -B -m unittest discover -s tests -p test_fk_ra.py
python -X utf8 -B -m unittest discover -s tests -p test_ra_e3_r2.py
```
