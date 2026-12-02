"""Generate phase E1 and E5 scientific figures from audited summaries."""
from collections import defaultdict

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from harness import HERE, read


def attribution():
    by=defaultdict(dict)
    for r in read(HERE/"verified_runs/E1/summary.json"):
        by[r["profile"],r["trace"]][r["method"],r["factor"]]=r
    x=np.arange(len(by))
    fig,ax=plt.subplots(figsize=(10,4),layout="constrained")
    trials=(("P",1),("F",1),("K",1),("FK",1),("K",0),("FK",0))
    for i,key in enumerate(trials):
        method,factor=key
        ax.bar(x+(i-2.5)*.13,[sub[key]["mean_jct"] for sub in by.values()],width=.125,
               label=method if factor else method+" (zero cost)",
               hatch="///" if not factor else None)
    ax.set_xticks(x,[f"{p.upper()}\nW{t.split('-')[1]}" for p,t in by])
    ax.set_ylabel("Mean JCT (s)")
    ax.legend(ncols=3,loc="upper center",bbox_to_anchor=(.5,1.20))
    fig.savefig(HERE/"E1_attribution.png",dpi=180)
    fig.savefig(HERE/"E1_attribution.pdf")
    plt.close(fig)


def oracle():
    data=[read(HERE/s) for s in ("E5_oracle_public.json","E5_oracle.json")]
    x=np.arange(len(data[0]))
    fig,axs=plt.subplots(2,1,figsize=(10,5),sharey=True,sharex=True,layout="constrained")
    for ax,rows,title in zip(axs,data,("Public mapped profiles","Synthetic sensitivity")):
        for i,m in enumerate(("fk","fkr")):
            ax.bar(x+(.32*i-.16),[100*v["gap_"+m] for v in rows],width=.3,label=m.upper())
        ax.set_title(title)
        ax.set_ylabel("Oracle gap (%)")
        ax.legend()
    labels=[str(v["jobs"])+" "+v["case"].replace("constructed_", "C")+"\n"+
            ("Locked" if v["state"]=="one_lock" else "Unlocked") for v in data[0]]
    axs[-1].set_xticks(x,labels,fontsize=8)
    fig.savefig(HERE/"E5_oracle_gap.png",dpi=180)
    fig.savefig(HERE/"E5_oracle_gap.pdf")
    plt.close(fig)


if __name__=="__main__":
    attribution()
    oracle()
