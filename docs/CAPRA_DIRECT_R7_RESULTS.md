# CAPRA Direct R7：稳定候选保护与剩余恢复损失前瞻



有效新正式单元 **8/8**，合格复用 **20/20**。固定R6基线 `46b4d891a0fd7fd6466f1ed0bd1e3ab5a01f66ea`，执行提交 `d32239aa088727bfa75232322e24859fcc152679`；交付SHA另行报告。两算法在第一格之前同时冻结。



## 方法与正确语义



G完整比较F/K/C/原R5 D；GL完整比较同一F/K/C/D_L，在线不额外运行原D或R。D/D_L都从真实locks起步，K/C只作完整保护，不初始化构造。K只调用原retained并保留finish/identity语义，独立allocator；C在整个作业集合、GPU与实际batch合约匹配时原样保持真实current，不调用allocator/identity/can_finish。每轮一次GpuStage.choose、一次commit_v2。完整决策计时从真实GPU前快照开始。



GL沿用原排序/压力/完成性/节点内分配。试放使用同一次can_finish返回的有效GPU/CPU/RAM容量、allowed_nodes；两节点最小代价DP得到剩余恢复加权损失LB。Q=原前缀delta-LB，平局沿用new_cost/keep/node规则。完整候选最终仍用原真实evaluate，既不从最终Phi再扣LB，也不把LB写入commit费用。该界只覆盖比例可补全域的剩余恢复损失，不是Phi/JCT界，不预测前缀未来CPU配额回落或后续GPU反馈。



## R107三层结果



A保护：PASS。原current（不是历史K）raw sumrho=Phi=21.59008、delay=0；G winner=K、Phi=21.590080000，GL winner=K、Phi=21.590080000。



B原D固定前缀：PASS



|80试放节点|原delta|剩余LB|Q|
|---|---|---|---|
|dgx-ext:0|0.100|0.000|0.100|
|dgx-ext:1|0.164|0.278|-0.114|



C完整构造：原D Phi=21.034524444，完整D_L Phi=21.590080000。A/B通过不表示D_L已最优；完整候选、原样CPU/RAM/rho、锁、费用、节点轨迹见固定诊断JSON。



## 完整80作业结果及来源



REUSED_R6为原F-only/Direct；REUSED_R4为原Smart/FK/FKR。Smart为冻结的smart placement适配+比例配额，不冒称官方完整系统。只有逐格资格通过才比较；本轮最多28行、仅8格新执行。



|场景|方法|来源|状态/审计|加载/到达/提交/完成|mean|median|P95|P99|makespan|
|---|---|---|---|---|---|---|---|---|---|
|saturn7_dense05_original|CAPRA-Direct-G|NEW_EXECUTION_R7|COMPLETE/PASS|80/80/80/80|921.550|724.750|2673.425|3839.620|11716.000|
|saturn7_dense05_cm|CAPRA-Direct-G|NEW_EXECUTION_R7|COMPLETE/PASS|80/80/80/80|893.850|776.750|2353.100|2917.010|11716.000|
|saturn8_dense05_original|CAPRA-Direct-G|NEW_EXECUTION_R7|COMPLETE/PASS|80/80/80/80|1120.675|891.500|3186.800|4397.315|11671.000|
|saturn8_dense05_cm|CAPRA-Direct-G|NEW_EXECUTION_R7|COMPLETE/PASS|80/80/80/80|999.612|799.000|2766.900|3595.125|11671.000|
|saturn7_dense05_original|CAPRA-Direct-GL|NEW_EXECUTION_R7|COMPLETE/PASS|80/80/80/80|921.550|724.750|2673.425|3839.620|11716.000|
|saturn7_dense05_cm|CAPRA-Direct-GL|NEW_EXECUTION_R7|COMPLETE/PASS|80/80/80/80|917.650|779.250|2355.700|3024.300|11716.000|
|saturn8_dense05_original|CAPRA-Direct-GL|NEW_EXECUTION_R7|COMPLETE/PASS|80/80/80/80|1128.325|903.000|3045.050|4423.765|11671.000|
|saturn8_dense05_cm|CAPRA-Direct-GL|NEW_EXECUTION_R7|COMPLETE/PASS|80/80/80/80|1012.975|805.500|2717.600|3899.225|11671.000|
|saturn7_dense05_original|CAPRA-F-Only|REUSED_R6|COMPLETE/PASS|80/80/80/80|1103.838|969.500|2670.850|4177.300|11716.000|
|saturn7_dense05_original|CAPRA-Direct|REUSED_R6|COMPLETE/PASS|80/80/80/80|932.500|793.250|2665.850|3857.810|11716.000|
|saturn7_dense05_original|SIA-SMART-P|REUSED_R4|COMPLETE/PASS|80/80/80/80|1012.100|830.000|2672.050|3760.330|11902.000|
|saturn7_dense05_original|CAPRA-FK|REUSED_R4|COMPLETE/PASS|80/80/80/80|926.525|784.750|2665.850|3748.980|11716.000|
|saturn7_dense05_original|CAPRA-FKR|REUSED_R4|COMPLETE/PASS|80/80/80/80|920.688|741.250|2673.425|3704.240|11716.000|
|saturn7_dense05_cm|CAPRA-F-Only|REUSED_R6|COMPLETE/PASS|80/80/80/80|1092.850|996.750|2348.300|3973.200|11716.000|
|saturn7_dense05_cm|CAPRA-Direct|REUSED_R6|COMPLETE/PASS|80/80/80/80|981.675|868.500|2348.800|3497.390|11716.000|
|saturn7_dense05_cm|SIA-SMART-P|REUSED_R4|COMPLETE/PASS|80/80/80/80|1012.100|830.000|2672.050|3760.330|11902.000|
|saturn7_dense05_cm|CAPRA-FK|REUSED_R4|COMPLETE/PASS|80/80/80/80|922.925|771.000|2360.300|3256.690|11716.000|
|saturn7_dense05_cm|CAPRA-FKR|REUSED_R4|COMPLETE/PASS|80/80/80/80|909.850|766.500|2347.850|3152.410|11716.000|
|saturn8_dense05_original|CAPRA-F-Only|REUSED_R6|COMPLETE/PASS|80/80/80/80|1191.550|965.250|3243.350|4424.010|11766.000|
|saturn8_dense05_original|CAPRA-Direct|REUSED_R6|COMPLETE/PASS|80/80/80/80|1126.312|879.750|3380.900|4157.320|11671.000|
|saturn8_dense05_original|SIA-SMART-P|REUSED_R4|COMPLETE/PASS|80/80/80/80|1138.888|869.500|3359.500|4329.720|11857.000|
|saturn8_dense05_original|CAPRA-FK|REUSED_R4|COMPLETE/PASS|80/80/80/80|1109.912|897.500|3113.450|4176.055|11671.000|
|saturn8_dense05_original|CAPRA-FKR|REUSED_R4|COMPLETE/PASS|80/80/80/80|1124.625|874.250|3089.700|4601.485|11671.000|
|saturn8_dense05_cm|CAPRA-F-Only|REUSED_R6|COMPLETE/PASS|80/80/80/80|1137.825|974.000|2901.600|3455.605|11671.000|
|saturn8_dense05_cm|CAPRA-Direct|REUSED_R6|COMPLETE/PASS|80/80/80/80|1103.850|978.250|2743.250|3647.865|11671.000|
|saturn8_dense05_cm|SIA-SMART-P|REUSED_R4|COMPLETE/PASS|80/80/80/80|1138.888|869.500|3359.500|4329.720|11857.000|
|saturn8_dense05_cm|CAPRA-FK|REUSED_R4|COMPLETE/PASS|80/80/80/80|1027.987|850.250|2776.250|3525.695|11671.000|
|saturn8_dense05_cm|CAPRA-FKR|REUSED_R4|COMPLETE/PASS|80/80/80/80|1004.750|791.750|2743.950|3492.835|11671.000|



![完整结果与尾部](../runs/direct_guard_r7/analysis/figures/jct_and_tails.png)



未80/80或审计未通过的总体JCT/分位数/makespan留空，不用完成子集冒充全体。没有自动补跑旧20格。完整资格、失败原因与哈希见historical_reuse。



## 共同保护与前瞻增量



G相对R6 Direct可比4场景；GL相对G可比4场景。以下正值表示改善。G属于共同F/K/C保护包对照，不能未经单独消融拆成K或C的独立因果贡献。GL对G才是相同保护下的前瞻增量。



|场景|方法/基线|状态|mean%|P95%|P99%|快/平/慢|最差绝对退化秒|
|---|---|---|---|---|---|---|---|
|saturn7_dense05_original|CAPRA-Direct-G/CAPRA-F-Only|COMPARED|16.514|-0.096|8.084|57/9/14|424.000|
|saturn7_dense05_original|CAPRA-Direct-G/CAPRA-Direct|COMPARED|1.174|-0.284|0.472|27/26/27|526.000|
|saturn7_dense05_original|CAPRA-Direct-G/SIA-SMART-P|COMPARED|8.947|-0.051|-2.109|63/1/16|315.000|
|saturn7_dense05_original|CAPRA-Direct-G/CAPRA-FK|COMPARED|0.537|-0.284|-2.418|35/13/32|366.000|
|saturn7_dense05_original|CAPRA-Direct-G/CAPRA|COMPARED|-0.094|0.000|-3.655|30/21/29|421.000|
|saturn7_dense05_original|CAPRA-Direct-GL/CAPRA-F-Only|COMPARED|16.514|-0.096|8.084|57/9/14|424.000|
|saturn7_dense05_original|CAPRA-Direct-GL/CAPRA-Direct|COMPARED|1.174|-0.284|0.472|27/26/27|526.000|
|saturn7_dense05_original|CAPRA-Direct-GL/SIA-SMART-P|COMPARED|8.947|-0.051|-2.109|63/1/16|315.000|
|saturn7_dense05_original|CAPRA-Direct-GL/CAPRA-FK|COMPARED|0.537|-0.284|-2.418|35/13/32|366.000|
|saturn7_dense05_original|CAPRA-Direct-GL/CAPRA|COMPARED|-0.094|0.000|-3.655|30/21/29|421.000|
|saturn7_dense05_original|CAPRA-Direct-GL/CAPRA-Direct-G|COMPARED|0.000|0.000|0.000|0/80/0|0.000|
|saturn7_dense05_cm|CAPRA-Direct-G/CAPRA-F-Only|COMPARED|18.209|-0.204|26.583|58/6/16|443.000|
|saturn7_dense05_cm|CAPRA-Direct-G/CAPRA-Direct|COMPARED|8.946|-0.183|16.595|47/12/21|320.000|
|saturn7_dense05_cm|CAPRA-Direct-G/SIA-SMART-P|COMPARED|11.684|11.937|22.427|63/1/16|498.000|
|saturn7_dense05_cm|CAPRA-Direct-G/CAPRA-FK|COMPARED|3.150|0.305|10.430|37/13/30|609.000|
|saturn7_dense05_cm|CAPRA-Direct-G/CAPRA|COMPARED|1.759|-0.224|7.467|32/17/31|699.000|
|saturn7_dense05_cm|CAPRA-Direct-GL/CAPRA-F-Only|COMPARED|16.031|-0.315|23.883|59/7/14|148.000|
|saturn7_dense05_cm|CAPRA-Direct-GL/CAPRA-Direct|COMPARED|6.522|-0.294|13.527|42/13/25|380.000|
|saturn7_dense05_cm|CAPRA-Direct-GL/SIA-SMART-P|COMPARED|9.332|11.839|19.574|62/1/17|428.000|
|saturn7_dense05_cm|CAPRA-Direct-GL/CAPRA-FK|COMPARED|0.572|0.195|7.136|34/13/33|518.000|
|saturn7_dense05_cm|CAPRA-Direct-GL/CAPRA|COMPARED|-0.857|-0.334|4.064|27/20/33|608.000|
|saturn7_dense05_cm|CAPRA-Direct-GL/CAPRA-Direct-G|COMPARED|-2.663|-0.110|-3.678|22/28/30|521.000|
|saturn8_dense05_original|CAPRA-Direct-G/CAPRA-F-Only|COMPARED|5.948|1.744|0.603|53/1/26|837.000|
|saturn8_dense05_original|CAPRA-Direct-G/CAPRA-Direct|COMPARED|0.501|5.741|-5.773|42/7/31|840.000|
|saturn8_dense05_original|CAPRA-Direct-G/SIA-SMART-P|COMPARED|1.599|5.141|-1.561|48/3/29|581.000|
|saturn8_dense05_original|CAPRA-Direct-G/CAPRA-FK|COMPARED|-0.970|-2.356|-5.298|34/7/39|1701.000|
|saturn8_dense05_original|CAPRA-Direct-G/CAPRA|COMPARED|0.351|-3.143|4.437|35/13/32|1775.000|
|saturn8_dense05_original|CAPRA-Direct-GL/CAPRA-F-Only|COMPARED|5.306|6.114|0.006|53/1/26|670.000|
|saturn8_dense05_original|CAPRA-Direct-GL/CAPRA-Direct|COMPARED|-0.179|9.934|-6.409|44/7/29|812.000|
|saturn8_dense05_original|CAPRA-Direct-GL/SIA-SMART-P|COMPARED|0.927|9.360|-2.172|48/2/30|987.000|
|saturn8_dense05_original|CAPRA-Direct-GL/CAPRA-FK|COMPARED|-1.659|2.197|-5.932|38/5/37|1605.000|
|saturn8_dense05_original|CAPRA-Direct-GL/CAPRA|COMPARED|-0.329|1.445|3.862|39/5/36|1679.000|
|saturn8_dense05_original|CAPRA-Direct-GL/CAPRA-Direct-G|COMPARED|-0.683|4.448|-0.602|24/30/26|631.000|
|saturn8_dense05_cm|CAPRA-Direct-G/CAPRA-F-Only|COMPARED|12.147|4.642|-4.037|61/5/14|1161.000|
|saturn8_dense05_cm|CAPRA-Direct-G/CAPRA-Direct|COMPARED|9.443|-0.862|1.446|46/17/17|286.000|
|saturn8_dense05_cm|CAPRA-Direct-G/SIA-SMART-P|COMPARED|12.229|17.640|16.966|59/0/21|305.000|
|saturn8_dense05_cm|CAPRA-Direct-G/CAPRA-FK|COMPARED|2.760|0.337|-1.969|43/6/31|804.000|
|saturn8_dense05_cm|CAPRA-Direct-G/CAPRA|COMPARED|0.511|-0.836|-2.929|39/7/34|802.000|
|saturn8_dense05_cm|CAPRA-Direct-GL/CAPRA-F-Only|COMPARED|10.973|6.341|-12.838|57/6/17|1789.000|
|saturn8_dense05_cm|CAPRA-Direct-GL/CAPRA-Direct|COMPARED|8.233|0.935|-6.891|46/17/17|353.000|
|saturn8_dense05_cm|CAPRA-Direct-GL/SIA-SMART-P|COMPARED|11.056|19.107|9.943|60/0/20|335.000|
|saturn8_dense05_cm|CAPRA-Direct-GL/CAPRA-FK|COMPARED|1.460|2.113|-10.595|45/7/28|1432.000|
|saturn8_dense05_cm|CAPRA-Direct-GL/CAPRA|COMPARED|-0.819|0.960|-11.635|37/8/35|1430.000|
|saturn8_dense05_cm|CAPRA-Direct-GL/CAPRA-Direct-G|COMPARED|-1.337|1.782|-8.459|21/38/21|628.000|



每作业配对与最差任务见paired_jobs.csv、worst_jobs.json；ratio为配对JCT比值，不是独占slowdown。新增G/GL最大退化作业的完整GPU/batch/资源/恢复/训练轨迹见worst_trajectories.json。不同闭环同轮Phi不能当同状态对照；只在固定8个历史状态比较原D和D_L。



## 迁移、实际恢复与训练



|场景|方法|纯节点迁移|waiting|training|recovery|
|---|---|---|---|---|---|
|saturn7_dense05_original|CAPRA-Direct-G|17|2369.000|54120.000|17235.000|
|saturn7_dense05_cm|CAPRA-Direct-G|16|2309.000|51994.000|17205.000|
|saturn8_dense05_original|CAPRA-Direct-G|18|2475.000|70354.000|16825.000|
|saturn8_dense05_cm|CAPRA-Direct-G|21|2655.000|60859.000|16455.000|
|saturn7_dense05_original|CAPRA-Direct-GL|17|2369.000|54120.000|17235.000|
|saturn7_dense05_cm|CAPRA-Direct-GL|16|2189.000|53313.000|17910.000|
|saturn8_dense05_original|CAPRA-Direct-GL|26|2655.000|70931.000|16680.000|
|saturn8_dense05_cm|CAPRA-Direct-GL|18|2475.000|62433.000|16130.000|



恢复来自executions的真实消耗，不累加候选预测delay或跨轮remaining。纯迁移要求GPU类型/数量及batch不变、物理节点变化；其他GPU/组合变化另记metrics.json。账本的训练/恢复差不是某单轮动作的因果百分比；GPU轨迹反馈只在日志支持时解释，其他原因是待证假说。



## 机制、前瞻与完整候选



|场景|方法|非空轮|选F/K/C/D(L)|保护严格Phi胜原F/D|Q改节点|LB非零/调用|DP访问数|
|---|---|---|---|---|---|---|---|
|saturn7_dense05_original|CAPRA-Direct-G|196|124/56/0/16|26|0|0/0|0|
|saturn7_dense05_cm|CAPRA-Direct-G|195|121/62/0/12|43|0|0/0|0|
|saturn8_dense05_original|CAPRA-Direct-G|195|126/60/0/9|45|0|0/0|0|
|saturn8_dense05_cm|CAPRA-Direct-G|195|123/60/0/12|33|0|0/0|0|
|saturn7_dense05_original|CAPRA-Direct-GL|196|124/56/0/16|不适用|29|1518/2089|20844|
|saturn7_dense05_cm|CAPRA-Direct-GL|195|118/66/0/11|不适用|40|1520/2071|24964|
|saturn8_dense05_original|CAPRA-Direct-GL|195|120/63/0/12|不适用|37|1937/2564|39804|
|saturn8_dense05_cm|CAPRA-Direct-GL|195|122/63/0/10|不适用|51|1657/2296|29540|



完整/不可行/不适用/预算未开始/中止/胜出、严格Phi与delay/changes平局及完全平局分别见mechanism_summary.json。正常保护胜出不是预算回退；C不适用不是算法错误。G的同状态F/D与best_guard比较只描述保护包；GL没有在线原D反事实。Q改节点只比较同前缀已有试放选项的原delta排名，不是另一条完整原D构造。raw sumrho、恢复加权损失及真实Phi分别在candidate_mechanisms.csv；raw sumrho不是samples/s或JCT。



![前瞻分数](../runs/direct_guard_r7/analysis/figures/lookahead_scores.png)



## 控制开销与预算



|场景|方法|完整median/P95/P99/max秒|LB嵌套median/P95/P99/max秒|单元wall秒|审计秒|
|---|---|---|---|---|---|
|saturn7_dense05_original|CAPRA-Direct-G|0.068/0.244/0.284/0.351|0.000/0.000/0.000/0.000|220.656|2.466|
|saturn7_dense05_cm|CAPRA-Direct-G|0.070/0.267/0.328/0.348|0.000/0.000/0.000/0.000|231.563|2.435|
|saturn8_dense05_original|CAPRA-Direct-G|0.065/0.311/0.420/0.454|0.000/0.000/0.000/0.000|229.875|3.183|
|saturn8_dense05_cm|CAPRA-Direct-G|0.064/0.296/0.344/0.418|0.000/0.000/0.000/0.000|228.688|2.796|
|saturn7_dense05_original|CAPRA-Direct-GL|0.069/0.256/0.294/0.322|0.001/0.007/0.009/0.066|222.187|3.298|
|saturn7_dense05_cm|CAPRA-Direct-GL|0.067/0.304/0.395/0.448|0.001/0.008/0.011/0.014|232.828|3.542|
|saturn8_dense05_original|CAPRA-Direct-GL|0.066/0.338/0.400/0.435|0.001/0.011/0.013/0.014|234.859|4.575|
|saturn8_dense05_cm|CAPRA-Direct-GL|0.067/0.331/0.426/0.441|0.001/0.009/0.012/0.012|228.891|3.957|



F/K/C/D/LB分项及样本数见stage_overhead.csv，完整决策/placement/LB分位数见overhead.csv；LB为D内部嵌套，不相加计总。完整决策与placement超过5秒分别统计。共享5秒是协作预算，可能被必须完成的保护阶段或单次调用跨过；整格570+30秒由Job Object外层硬限。新计时包含必要GPU前快照；R6保留原计时范围，不制造跨环境加速比。



![控制开销](../runs/direct_guard_r7/analysis/figures/decision_overhead.png)



报告生成时统一窗口已用2009.20/5400秒；最终预算及清理见final_verification.json/budget_ledger.json。必要验证<=300秒、历史核查<=120秒、每逻辑格全部attempt<=600秒。新格启动至少留780秒。失败/负收益/未启动全部保留，不重置时钟，不自动进入下一轮。



## 证据限制与下一步



四场景已用于设计，是开发回归/受控改进验证，不能称新的独立holdout。仅两个trace及其冻结Original/CM条件、seed0、40GPU/6节点；模型驱动画像，不是本轮真实硬件测量。不把轮数当独立样本，不给无依据显著性或泛化主张。保护成功、固定前缀修复、完整构造改变、端到端JCT改善是四个不同层次。若K/C挡住坏决定但D_L仍不优，结论是保护有效、完整构造仍有限制。



下一步只建议依据本轮真实差距预注册独立验证；本轮不扩大场景、seed、GPU规模或调参。



## 交付与复现



基线46b4d891a0fd7fd6466f1ed0bd1e3ab5a01f66ea；执行HEAD d32239aa088727bfa75232322e24859fcc152679；源码包`runs/direct_guard_r7/source_snapshot.zip`及SHA `723838cb603435aef4579b9317c322a0806af3e1cb3962d200ef0944260acfb5`。旧R4/R5/R6字节和预算只读保持，真正交付SHA由最后本地提交给出，避免自引用。



```powershell

.\.venv\Scripts\python.exe -X utf8 -B scripts/verify_direct_guard_r7.py --manifest configs/experiment_manifest_direct_guard_r7.json

.\.venv\Scripts\python.exe -X utf8 -B scripts/report_direct_guard_r7.py --manifest configs/experiment_manifest_direct_guard_r7.json

# 仅未封存且原窗口内续作：

.\.venv\Scripts\python.exe -X utf8 -B scripts/run_direct_guard_r7.py --manifest configs/experiment_manifest_direct_guard_r7.json --resume

git push -u origin capra/direct-guard-r7

```



verify/report只写新衍生目录，不修改封存原始单元或启动生产调度/Job.step。执行入口封存后拒绝续跑。推送仅提供手动命令，本任务未自动推送。
