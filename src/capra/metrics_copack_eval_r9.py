"""Dynamic N complete/censored summaries, detached from any production scheduler."""
import numpy as np
def metrics(rows,N,status,audited=True):
    assert len(rows)==N and len({r['job'] for r in rows})==N
    complete=[r for r in rows if r['completion'] is not None];valid=audited and status=='ALL_COMPLETE' and len(complete)==N
    for r in complete:assert abs(r['completion']-r['arrival']-r['waiting']-r['training']-r['recovery'])<=1e-7
    xs=[r['completion']-r['arrival'] for r in complete];out=dict(completed_count=len(complete),censored_count=N-len(complete),expected_job_count=N)
    for key,q in (('mean_jct',None),('median_jct',.5),('p95_jct',.95),('p99_jct',.99)):out[key]=(float(np.mean(xs)) if q is None else float(np.quantile(xs,q,method='linear'))) if valid else None
    out['makespan']=max(r['completion'] for r in rows)-min(r['arrival'] for r in rows) if valid else None
    for k in ('waiting','training','recovery'):out['total_'+k]=sum(r[k] for r in rows) if valid else None
    return out
