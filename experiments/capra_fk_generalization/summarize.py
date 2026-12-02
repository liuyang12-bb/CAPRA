"""Summarize finished study phases and retain all observed outcomes."""
from collections import Counter
import csv
from pathlib import Path
from statistics import mean, stdev

import numpy as np

from harness import HERE, PRIOR, csv_file, output, read


def report(name,text):
    with (HERE/name).open("x",encoding="utf8") as f:
        f.write(text.rstrip()+"\n")


def perf(a,b,key="mean_jct"):
    if a.get(key) is None or not b.get(key):
        return None
    return 100*(b[key]-a[key])/b[key]


def fmt(x):
    return f"{x:.2f}" if x is not None else "—"


def lines(table):
    return "\n".join("| "+" | ".join(str(k) for k in r)+" |" for r in table)


def render(stage,rows,x,groups,field="mean_jct",axis_label="Mean JCT (s)"):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig,axs=plt.subplots(len(groups),1,figsize=(9,2.9*len(groups)),squeeze=False,layout="constrained")
    for ax,(title,subset) in zip(axs[:,0],groups):
        for method in dict.fromkeys(r["method"] for r in subset):
            ys=[(x(r),r[field]) for r in subset if r["method"]==method and r.get(field) is not None]
            if ys:
                xx,yy=zip(*ys)
                ax.plot(xx,yy,marker="o",label=method)
        ax.set_title(title)
        ax.set_ylabel(axis_label)
        ax.legend(loc="best",ncols=4)
    fig.savefig(HERE/(stage+".png"),dpi=165)
    plt.close(fig)


def read_jobs(path):
    with (path/"per_job.csv").open(encoding="utf8",newline="") as f:
        return {r["job"]:r for r in csv.DictReader(f)}


def attribution():
    path=HERE/"verified_runs/E1"
    r=read(path/"summary.json")
    fixed=read(HERE/"E1_replay/summary.json")
    cols=("mean_waiting","mean_training","mean_recovery")
    table=[("画像 / 负载","P","F","K","FK","K 零成本","FK 零成本","FK 对 P 改善","FK 对 F 改善"),
           ("---",)*9]
    budgets=[("画像 / 负载","F−P 等待","F−P 训练","F−P 恢复","FK−F 等待","FK−F 训练","FK−F 恢复"),
             ("---",)*7]
    reprise=[("画像 / 负载","轮次","F 对 P 有效进度","FK 对 F 有效进度","迁移 P/F/K/FK","迁移 K₀/FK₀"),("---",)*6]
    pairs=[]
    for panel in fixed:
        profile,trace=panel["profile"],panel["trace"]
        key=(profile,"data/"+trace+".csv")
        t={ (v["method"],v["factor"]):v for v in r if (v["profile"],v["trace"])==key }
        assert len(t)==6
        p,f,k,fk,k0,fk0=(t[s] for s in (("P",1),("F",1),("K",1),("FK",1),("K",0),("FK",0)))
        tag=profile+" / "+trace
        table.append((tag,*[fmt(x["mean_jct"]) for x in (p,f,k,fk,k0,fk0)],fmt(perf(fk,p))+"%",fmt(perf(fk,f))+"%"))
        budgets.append((tag,*[fmt(a[c]-b[c]) for a,b in ((f,p),(fk,f)) for c in cols]))
        u=panel["totals"]
        useful="productive_reference_seconds"
        reprise.append((tag,panel["rounds"],
            fmt(100*(u["F.m1"][useful]/u["P.m1"][useful]-1))+"%",
            fmt(100*(u["FK.m1"][useful]/u["F.m1"][useful]-1))+"%",
            "/".join(str(u[m+".m1"]["migration"]) for m in ("P","F","K","FK")),
            "/".join(str(u[m+".m0"]["migration"]) for m in ("K","FK"))))
        def raw(record):
            return PRIOR/record["archive"] if record.get("archive") else path/record["id"]/"raw"
        for a,b,label in ((f,p,"F-P"),(fk,f,"FK-F"),(k,fk,"K-FK"),(k0,k,"K-zero-cost"),(fk0,fk,"FK-zero-cost")):
            left,right=read_jobs(raw(a)),read_jobs(raw(b))
            assert left.keys()==right.keys()
            for name,v in left.items():
                delta={col:float(v[col])-float(right[name][col]) for col in ("jct","waiting","training","recovery")}
                assert abs(delta["jct"]-sum(delta[x] for x in ("waiting","training","recovery")))<1e-6
                pairs.append(dict(profile=profile,trace=trace,job=name,contrast=label,**delta))
    csv_file(HERE/"E1_paired_jobs.csv",pairs)
    report("CAPRA_F_ATTRIBUTION_REPORT.md","""# E1 · FK 收益归因

同合约回放固定入选作业、GPU 配置、批大小、真实旧节点和恢复锁。以 60 秒内的画像相对速率乘有效训练秒数衡量预计进度。回放时不会改变下一轮的作业状态。额外的恢复反事实只取消新增成本，已锁定的恢复余额一致保留。

"""+lines(reprise)+"""

## 闭环平均 JCT（秒）

每个方法从头推进训练。原 P/F/FK 轨迹按输入校验后复用。K-only 仅在构造失败时用 F 完成本轮。零成本列是反事实，允许原生 Sia 根据处理后的训练历史产生新配置。Sia 原生目标与其重启成本先验沿用基线，因此对照专门测量 CAPRA 的物理恢复及评分成本。

"""+lines(table)+"""

## 按作业分解平均差分（秒）

"""+lines(budgets)+"""

训练、等待与恢复是同一闭环作业的时间账本。它们合计为 JCT 差值，配额和迁移会通过训练历史改变后续合约，闭环差分由此包含配置反馈。公开模板和合成 CN/CM 逐行标注。CM 只计一次。

[重新审计后的汇总](verified_runs/E1/summary.json) · [首次运行日志](runs/E1/) · [共同合约证据](E1_replay/) · [作业配对差分](E1_paired_jobs.csv)
""")


def migration():
    r=read(HERE/"verified_runs/E2/summary.json")
    with_f={(x["trace"],x["factor"],x["horizon"]):x for x in r if x["method"]=="FK"}
    decisions=[("成本系数","H 秒","F/K/R 选中","R 原始 gain>0 轮","R 净 gain>0 轮","FKR 相比 FK 平均 JCT 改善 W2/W6"),
               ("---",)*6]
    for factor,horizon in sorted({(x["factor"],x["horizon"]) for x in r}):
        k=[x for x in r if x["method"]=="FKR" and (x["factor"],x["horizon"])==(factor,horizon)]
        assert len(k)==2
        decisions.append((factor,horizon,"/".join(str(sum(x["selected"].get(c,0) for x in k)) for c in "FKR"),
                          sum(x["r_raw_gain_rounds"] for x in k),sum(x["r_positive_phi_rounds"] for x in k),
                          " / ".join(fmt(perf(x,with_f[x["trace"],factor,horizon]))+"%" for x in k)))
    held=[("同状态改动","改选轮次 / 646"),("---",)*2]
    for param,key,field,label in (("cost","factor","changed_vs_default","成本系数"),
                                  ("window","horizon","changed_vs_H180","窗口")):
        counts=Counter()
        for x in read(HERE/(f"E2_same_state_{param}.json")):
            counts[x[key]]+=x[field]
        held.extend((label+" "+str(v),n) for v,n in sorted(counts.items()))
    table=[("扫参","系数","窗口","负载","方法","平均 JCT","P95","P99","Makespan","迁移","恢复 GPU·秒","F/K/R"),
           ("---",)*12]
    for x in r:
        table.append((x["sweep"],x["factor"],x["horizon"],Path(x["trace"]).stem,x["method"],
                      *[fmt(x.get(f)) for f in ("mean_jct","p95_jct","p99_jct","makespan")],
                      x["migrations"],x["recovery_gpu_seconds"],"/".join(str(x["selected"].get(c,0)) for c in "FKR")))
    report("CAPRA_MIGRATION_COST_REPORT.md","""# E2 · 迁移成本和评分窗口

使用 40 卡、原 W2/W6 到达与公开响应模板。主结果使用系数 1 和 H=180。成本扫参固定 H=180，窗口扫参固定系数 1，因而不估计系数与窗口的交互。系数作用于原模型中一次物理部署的新增恢复值。恢复锁保持实际余额，Sia 看到原生重启先验。F-only 和 K-only 可精确重算不同窗口的 Φ，因为只有一个可提交候选，稳定节点的准则按总延时排列。FK 和 FKR 独立闭环运行。

## 两条负载的候选选择汇总

"""+lines(decisions)+"""

## 固定物理候选的对照

固定历史公开 FKR 决策的候选及恢复余额，并对 646 轮重新评分。从同一状态比较可以隔离 Φ 的变化。闭环同时重新生成候选并改变后续合约，因此闭环差分包含执行反馈。

"""+lines(held)+"""

## 逐格性能

"""+lines(table)+"""

每轮 Φ 和 R 的未扣恢复响应可由可行候选及逐作业 rho 复算。对应原始轨迹或精确重算文件保存在各格。系数 0 是恢复反事实，其他系数与窗口只用于解释敏感性。

[实验汇总和原始结果](verified_runs/E2/) · [同状态成本差分](E2_same_state_cost.csv) · [同状态窗口差分](E2_same_state_window.csv) · [成本图](E2_cost.png) · [窗口图](E2_window.png)
""")
    for sweep,axis,title in (("cost","factor","Restart cost multiplier"),("window","horizon","Scoring horizon (s)")):
        groups=[]
        for trace in sorted({x["trace"] for x in r}):
            group=sorted([x for x in r if x["trace"]==trace and (x["sweep"]==sweep or (x["factor"],x["horizon"])==(1,180))],
                         key=lambda v:v[axis])
            groups.append((Path(trace).stem+" · "+title,group))
        render("E2_"+sweep,r,lambda row:row[axis],groups)


def pressure(source=HERE/"verified_runs/E3/summary.json"):
    r=read(source)
    run_link=source.parent.relative_to(HERE).as_posix()
    by={(x["workload"],x["pressure"],x["method"]):x for x in r}
    keys=list(dict.fromkeys((x["workload"],x["pressure"]) for x in r))
    table=[("负载","压力","P","F","FK","FKR","FK 对 P 改善","FK 对 F 改善","FK 迁移","FK 调额"),("---",)*10]
    by_pressure=[("压力","FK 优于 P / 4","FK 优于 F / 4","FKR 优于 FK / 4","FK 对 P 平均改善 %","FK 调额总数","FK 迁移总数"),
                 ("---",)*7]
    for p in dict.fromkeys(p for _,p in keys):
        ws=[w for w,px in keys if px==p]
        g=lambda m:[by[w,p,m] for w in ws]
        a,b,c,d=(g(m) for m in ("P","F","FK","FKR"))
        deltas=[[v for z,y in zip(left,right) if (v:=perf(z,y)) is not None]
                for left,right in ((c,a),(c,b),(d,c))]
        wins=lambda ds: str(sum(x>1e-9 for x in ds))+f" ({len(ds)} 对完成)"
        by_pressure.append((p,*[wins(ds) for ds in deltas],fmt(mean(deltas[0]) if deltas[0] else None),
                            sum(x.get("aux_updates",0) for x in c),sum(x.get("migrations",0) for x in c)))
    for w,p in keys:
        a,b,c,d=(by[w,p,m] for m in ("P","F","FK","FKR"))
        jct=lambda x:fmt(x.get("mean_jct")) if x.get("mean_jct") is not None else x["status"]
        table.append((w,p,*[jct(x) for x in (a,b,c,d)],fmt(perf(c,a))+"%",fmt(perf(c,b))+"%",
                      c.get("migrations"),c.get("aux_updates")))
    report("CAPRA_RESOURCE_PRESSURE_REPORT.md","""# E3 · 资源压力泛化

实际使用同一份公开 Synergy 映射。按 3 CPU/GPU 与 62.5 GB/GPU 的响应，CPU 侧上探表格上界，RAM 侧降到比例内存的 70%。分组使用响应方向和幅度。各负载在现有到达时刻上重新组合真实请求，其中 W1 保持原 W2。ImageNet 的请求来自公开 Saturn 轨迹。Sia 按冻结目录选可部署的卡数。

CPU/RAM 的 100% 参考取 GPU 权重下达到最大 rho 的最省配额，各配置满足画像最低配额。只有受压的维度缩到 85% 或 70%。100% 时 P2/P3/P4 与 P1 配置相同。压力和优化动作以同一负载为比较单位。

## 各压力下四类负载的汇总

"""+lines(by_pressure)+"""

## 各负载和压力的平均 JCT（秒）

"""+lines(table)+"""

[完整容量与分类](e3_e4_manifest.json) · [原输入与作业来源](inputs/) · [逐格资源账本]("""+run_link+"""/) · [压力性能图](E3_pressure.png)
""")
    groups=[]
    for w in dict.fromkeys(a for a,b in keys):
        groups.append((w,[x for x in r if x["workload"]==w]))
    render("E3_pressure",r,lambda row:row["pressure"],groups)


def generalization(source=HERE/"verified_runs/E4/summary.json"):
    r=read(source)
    run_link=source.parent.relative_to(HERE).as_posix()
    cohorts=[]
    all_metrics={}
    for seed in sorted({x["trace_seed"] for x in r}):
        by={x["method"]:x for x in r if x["trace_seed"]==seed}
        cohorts.append(dict(seed=seed,**{f"{a}_vs_{b}_{k}":perf(by[a],by[b],k)
                                   for a,b in (("FK","P"),("FK","F"),("FKR","FK"))
                                   for k in ("mean_jct","p95_jct","p99_jct","makespan")}))
    rng=np.random.default_rng(8091)
    indices=rng.integers(0,len(cohorts),(10000,len(cohorts)))
    for k in cohorts[0].keys()-{"seed"}:
        values=np.array([x[k] for x in cohorts])
        ci=np.quantile(values[indices].mean(axis=1),(.025,.975))
        all_metrics[k]=dict(wins=int(sum(values>1e-9)),losses=int(sum(values < -1e-9)),
                            mean=float(mean(values)),sd=float(stdev(values)),ci95_mean=ci.tolist())
    output(HERE/"E4_intervals.json",dict(bootstrap_seed=8091,n_boot=10000,cohorts=cohorts,metrics=all_metrics))
    csv_file(HERE/"E4_pairs.csv",cohorts)
    table=[("对照及指标","改善轨迹","退化轨迹","平均改善 %","跨轨迹标准差","均值 95% 区间"),("---",)*6]
    for label,m in sorted(all_metrics.items()):
        table.append((label,m["wins"],m["losses"],fmt(m["mean"]),fmt(m["sd"]),
                      "["+", ".join(fmt(v) for v in m["ci95_mean"])+"]"))
    report("CAPRA_TRACE_GENERALIZATION_REPORT.md","""# E4 · 独立到达序列

十条轨迹从同一批 80 作业出发，独立对原始到达间隔有放回采样，再打乱作业身份与到达时刻的配对。应用、GPU 请求、batch 和应用训练模型按作业保持，新的 Sia 实际 GPU 类型和卡数由运行结果决定。相同轨迹配对比较，保留全部十条。95% 区间通过有放回抽样十条轨迹估计改善率均值，使用固定引导种子 8091 和 10,000 次抽样。

"""+lines(table)+"""

结果衡量相同训练请求分布在不同到达方式下的稳定性，公开映射与合成敏感性的结论见相应阶段。

[逐轨迹差分](E4_pairs.csv) · [区间](E4_intervals.json) · [全部原始结果]("""+run_link+"""/) · [配对改善图](E4_pairing.png)
""")
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig,axes=plt.subplots(1,2,figsize=(10,4),layout="constrained",sharey=True)
    for ax,b in zip(axes,("P","F")):
        names=["mean_jct","p95_jct","p99_jct","makespan"]
        for y,k in enumerate(names):
            field=f"FK_vs_{b}_{k}"
            m=all_metrics[field]
            ax.scatter([c[field] for c in cohorts],[y]*len(cohorts),s=18,alpha=.45)
            ax.errorbar(m["mean"],y,xerr=[[m["mean"]-m["ci95_mean"][0]],[m["ci95_mean"][1]-m["mean"]]],
                        marker="D",capsize=4,color="black")
        ax.axvline(0,color="grey",linewidth=1)
        ax.set_yticks(range(4),["Mean JCT","P95 JCT","P99 JCT","Makespan"])
        ax.set_title("FK vs "+b)
        ax.set_xlabel("Paired improvement (%)")
    fig.savefig(HERE/"E4_pairing.png",dpi=180)
    plt.close(fig)


def oracle_report():
    synthetic=read(HERE/"E5_oracle.json")
    public=read(HERE/"E5_oracle_public.json") if (HERE/"E5_oracle_public.json").is_file() else []
    table=[("响应","构造","状态","作业数","可行布局","现有 FK","现有 FKR","Oracle Φ","FK Gap","FKR Gap"),("---",)*10]
    for label,rows in (("合成",synthetic),("公开映射",public)):
        for x in rows:
            table.append((label,x["case"],x["state"],x["jobs"],x["quota_feasible"],
                          *[fmt(x[k]) for k in ("phi_fk","phi_fkr","oracle_phi")],
                          fmt(100*x["gap_fk"])+"%",fmt(100*x["gap_fkr"])+"%"))
    report("CAPRA_ORACLE_GAP_REPORT.md","""# E5 · 两节点离散 Oracle

枚举每个 4–8 作业的二节点全部布局，先过滤恢复锁和 GPU 容量。每个节点使用精确混合整数求解，从合法 CPU 整数和响应采样轴、RAM 采样轴、比例配额以及实际候选中的配额点里选择每个作业一对 CPU/RAM。现有 FKR 点包含于候选域，容量和比例响应下界均核查。只接受零相对间隙的最优状态，候选得分与联合容量独立复核。结果表示这个有限离散域的放置差距。

"""+lines(table)+"""

Oracle 是局部静态评价，横跨公开映射和合成类别。现有候选还受恢复锁与构造顺序约束，观察到的缺口包括布局和离散配额选择两部分。

[合成原始结果](E5_oracle.json) · [公开映射原始结果](E5_oracle_public.json)
""")


if __name__=="__main__":
    import sys
    items={"E1":attribution,"E2":migration,"E3":pressure,"E4":generalization,"E5":oracle_report}
    for phase in sys.argv[1:] or list(items):
        items[phase]()
