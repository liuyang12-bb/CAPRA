"""Isolate the horizon effect on the same saved F/K/R candidates."""
from collections import Counter

from harness import FACTORS, HERE, HORIZONS, PRIOR, TRACES, csv_file, events, output


def score(candidate,horizon,factor):
    pairs=[(j["rho"],j["existing_remaining"]+factor*j["new_cost"])
           for j in candidate["score"]["jobs"].values()]
    return (sum(rho*max(0.,1-delay/horizon) for rho,delay in pairs),
            sum(delay for _,delay in pairs),candidate["score"]["changes"])


def choose(candidates,horizon,factor):
    selected=candidates[0]
    for option in candidates[1:]:
        a,da,ca=score(option,horizon,factor)
        b,db,cb=score(selected,horizon,factor)
        if a>b+1e-9 or (abs(a-b)<=1e-9 and (da<db-1e-9 or (abs(da-db)<=1e-9 and ca<cb))):
            selected=option
    return selected["label"]


if __name__=="__main__":
    import sys
    is_cost="--cost" in sys.argv
    treatments=[(180,f) for f in FACTORS] if is_cost else [(h,1.) for h in HORIZONS]
    prefix="E2_same_state_cost" if is_cost else "E2_same_state_window"
    totals=[]
    raw=[]
    for trace in TRACES:
        table={t:Counter() for t in treatments}
        source=PRIOR/"formal/S4"/trace/"CAPRA"
        for r in events(source):
            if not r["plan"]:
                continue
            candidates=[x for x in r["selection"]["candidates"] if x["feasible"]]
            native=r["selection"]["selected"]
            assert choose(candidates,180,1)==native
            for h,f in treatments:
                m=choose(candidates,h,f)
                table[h,f][m]+=1
                table[h,f]["changed_vs_default" if is_cost else "changed_vs_H180"]+=m!=native
                scores={x["label"]:score(x,h,f)[0] for x in candidates}
                condition={"factor":f,"default":native} if is_cost else {"h180":native}
                raw.append(dict(trace=trace,round=r["round"],horizon=h,winner=m,**condition,
                                phi_f=scores["F"],phi_k=scores.get("K"),phi_r=scores.get("R")))
        totals.extend(dict(trace=trace,horizon=h,**({"factor":f} if is_cost else {}),**counts)
                      for (h,f),counts in table.items())
    output(HERE/(prefix+".json"),totals)
    csv_file(HERE/(prefix+".csv"),raw)
