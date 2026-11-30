# CAPRA-CoPack R10：冻结算法的资源互补机会评估

以R9交付ca5436c51dd1d4386a780655b46c47ba0ed03f70为基线，R8算法513f17245cb94c1a1c7cf7cdda264588606a2f51逐字节继承。不实现GL、不调整pool/proxy/exact、G/P目标、分配器、恢复费用、Job.step、Sia MIP或画像。本轮仅新增R10独立实验工具和数据，不改R4–R9任何文件。

固定异构6节点40GPU，各类型2节点、作业单节点、每节点最多8GPU、每类型最多16选中作业。CPU/RAM容量按GPU数量缩放；RAM为主机内存。Original公开模板向应用的映射是模型假设，不是新硬件测量；全程锚点3 CPU/GPU、62.5GB/GPU，低RAM46.875不重归一化。

三正式方法原样调用R9 runtime adapter：Smart-P=原SmartGpuStage+真实比例查询；Smart-AUX=SmartGpuStage+唯一F稳定参考节点+RepairAllocator/ram_slack，无后续重放置；CoPack=原fast GpuStage+完整R8 G/P。闭环全系统差异不完全因果归于分组P。每轮一次实际choose、一次commit，恢复锁来自真实剩余rescale_time；CPU/RAM-only费用沿用零新增恢复假设，rho只乘训练一次。完整决策墙钟另报不加JCT。

Phase0检查18组应用/设备/2或4GPU/batch合同、实际插值、13份CSV独立生成校验和首批24作业Smart/fast各一次无commit/无训练GPU dry-run。一次三位小数手算校验过严的错误与修正完整保存，实际20.83 RAM轴插值全精度保留。请求num_replicas=2，不强制闭环执行2GPU；CIFAR10/BERT/DeepSpeech2请求batch分别2048/384/320。未缩短epoch或目标。

Phase1固定dgx-ext类型2×8GPU、原有合法batch：M1的2C+6B每作业2GPU完整枚举70个有标签布局；M2的2C+2B每作业4GPU在四容量下枚举24布局；M3分新入场、稳定分离和稳定混合，实际transition/evaluate/H180但不commit。分配器调用与手算见证分开。原CoPack固定合约搜索仅一次，报告pool/top4/最优差距，不以P胜出作为验收。

E1=40C+40B；E2=20C+60B；两者3CPU/62.5RAM每GPU。E3=40DS+40B；E4=20DS+60B；两者3CPU/46.875RAM。每主场景80作业，首批24于0秒、后7批各8于600..4200秒；批内比例与总比例一致。seed0/1/2仅打乱批内顺序和确定性命名，三个方法同CSV，runtime随机种子统一0，所有13份CSV在正式前一次生成/冻结。BERT为中性供给者，不是敏感作业。CPU/RAM两资源族同时改变应用对和RAM容量，非单因素对比。

E5完全引用E1 seed0 CSV，仅CPU提到9/GPU；E6保留同一作业集合、batch、GPU请求，改20批每批2C+2B、间隔2400秒。边界只有各1seed，不混入主场景统计，不跨E6/E1原始JCT判断优劣。

42格固定顺序：先seed0的E1..E4各3方法，再seed1、seed2，最后E5/E6。每实例方法顺序按(scene_index−1+seed)%3旋转，独立进程和全新Job/Stage/Response/缓存。所有格在matrix ledger预登记。先完成seed0的12格，检查独立前缀审计、真实selected互补覆盖与运行健康；不检查获胜或P采用率。普通时间截断但前缀审计通过的格保持部分状态，不自动重试或调参；总体JCT为空。共享资源/锁/GPU/训练/审计错误停止后续；无实际进展或控制超限影响seed0健康门槛。

原任务时钟持久保存：准备90分钟、Phase0/1最多45分钟、正式8小时、任务10小时、正式尾部20分钟收尾。每逻辑格仿真+审计+清理/封存<=600秒；仿真命令最多420秒，审计最多180秒且按实际剩余减去15秒封存余量，命令30秒清理宽限包含在各自cap内。原StopTracker max6000round、全部到达后30轮无实际训练进展、连续3次完整决策>30秒保持。Windows Owned Job Object用于整棵本任务进程树；进度只读取追加stdout，不打开live原子替换progress.json。新IO原子替换有总计150ms的有界文件共享重试，包含墙钟。

未完成/审计失败不写总体mean/median/P95/P99/makespan或总体成本。JCT=completion−原submission；逐作业JCT=waiting+training+实际recovery；分位数linear。实例配对为统计单位；仅主36格全PASS时给完整12实例与场景分层10000次bootstrap（seed20261130），否则条件性覆盖与计划null并列。E5/E6不混入。每有效实例固定选CoPack相对Smart-P差值最大/最小各1作业，复用既有GPU/batch/资源/恢复轨迹，不另做优化。

机会分析在独立审计/离线阶段进行，不参与选择/5秒预算：真实selected合约、同类型敏感/中性对、GPU容量和比例下限、锁定实际配额、带物理节点标签的完整分组计数、单资源供给/需求真实response见证；初始计数已用独立全掩码穷举验证，另测锁和E5负对照。每轮记录G/P成员/节点/CPU/RAM/rho；兼容候选队列、资源持有active和selected分开。配额非硬件利用率，sumrho非samples/s。条件CPU/RAM响应是固定另一资源下的模型分解，不强称精确组件因果归因；预测delay不求和冒充实际恢复。

必要验证复用R9纯审计库和R8 pool/proxy/RAM/费用数学核验，不重执行生产优化器自证。低RAM三方法各8轮前缀运行、原合约/资源/锁/rho-once/执行账本独立核验。首次新增壳在训练前缺少sys导入的包装失败完整保留，单次启动重试无预算重置；没有重跑任何已通过的仿真。

准备/冻结/运行/只读审计/续批命令分别由scripts中的prepare/freeze/run/verify_copack_opportunity_r10.py提供。续批只继续未启动格且沿用原manifest、源码和时限，不能从round恢复，不能重置8小时窗口；部分格新尝试需要明确政策。所有旧文件/引用保存并对照，新分支capra/copack-opportunity-r10提交推送，不强推、不合并main，执行提交与交付提交分开记录。
