# 联合画像的资源参考需求

`ResourceReferences.get_resource_reference(job, sia_decision)` 接受应用名或 Sia Job。GPU 类型、总卡数、节点和已选微批大小由 `JobGpuPlan` 携带。角色与 batch 保持在候选和日志里。Synergy 映射共享卡型和批大小维度，因此查询结果由应用、参考节点和节点上的卡数决定。分片查询须显式传入 `gpus_on_node`，并按本节点卡数将每 GPU CPU/RAM 各乘一次。

用冻结的 `Responses.preferred` 从同一个 CPU/RAM 配额对取得最高响应。平局依次取最小的 CPU 与 RAM 归一化占用之和、配额坐标字典序。参考点用于预计需求，容量与 lock 的硬约束仍使用独立的比例配额账本。

以 Sia 参考节点的比例配额为锚点，分别增加到下一条 CPU/RAM 画像轴或该维度的节点上界。三项收益为 `max(0, rho_C − rho_0)`、`max(0, rho_M − rho_0)` 和 `max(0, rho_CM − rho_C − rho_M + rho_0)`，分别除以这四个点的最大 rho。边界饱和时该维有限差分为零。RA 将这三项再归一成总和为 1 的压力权重。纯双维正边际与正交互都标记双敏感。

画像源为仓库的 `data/responses.json`，对应 Synergy `1bb2bed6edc9c5f953d0b7f0a40e4fdad053489c`。CIFAR-10、DeepSpeech2、ImageNet 和 BERT 分别关联 ResNet18、DeepSpeech、ResNet50 和 BERT。每份引用写入原模板源码路径、`public_synergy_normalized_gpu_and_batch_shared` 和 `mapped_public`。

未知画像独立标记 `UNKNOWN_PROFILE`，回落到合法比例配额和 neutral rho=1。配额求解器仅给该作业提供比例这一资源对，保护精确恢复锁以原锁为准。RA 对未知项使用低容量占用机会的排序，避免凭未知响应争取敏感作业优先节点。真实四类轨迹均有公开模板映射。
