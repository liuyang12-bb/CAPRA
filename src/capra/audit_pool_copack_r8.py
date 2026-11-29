"""Independent full-mask reconstruction. Does not import the production pool."""
import json,hashlib
from .audit_r4 import close
E=1e-9
def wire(x):return json.dumps(x,sort_keys=True,separators=(',',':'),ensure_ascii=False).encode('utf8')
def h(x):return hashlib.sha256(wire(x)).hexdigest()
def canon(x):return tuple((n,tuple(ids)) for n,ids in x)
def legal(g,c,m,n,response):
    ca=response.data['cpu_axis'];ma=response.data['ram_axis']
    return ca[0]*g-E<=c<=min(n['cpu'],ca[-1]*g)+E and ma[0]*g-E<=m<=min(n['ram'],ma[-1]*g)+E
def reconstruct(contract,nodes,locks,apps,response,typ,scanned=None):
    ns=sorted((n for n in nodes.values() if n['gpu_type']==typ),key=lambda n:n['id']);names=[n['id'] for n in ns];jobs=sorted(k for k,p in contract.items() if p['gpu_type']==typ);free=[k for k in jobs if k not in locks];locked=[k for k in jobs if k in locks];refs={};allowed=[];tables=[];fixed=0;use=[[0.,0.,0.] for n in ns]
    for k in locked:
        a=locks[k];ni=names.index(a['node']);assert a['gpu_type']==typ and a['gpus']==contract[k]['gpus'];fixed|=ni<<jobs.index(k)
        for j,f in enumerate(('gpus','cpu','ram')):use[ni][j]+=a[f]
    size=2**len(free);upper=size if len(ns)==2 else 1
    for n in ns:
        ok=0;vec=[]
        for i,k in enumerate(free):
            g=contract[k]['gpus'];c=n['cpu']*g/n['gpus'];m=n['ram']*g/n['gpus'];good=g<=n['gpus'] and legal(g,c,m,n,response)
            if good:
                ok|=1<<i;refs[k+'|'+n['id']]=dict(node=n['id'],gpu_type=typ,gpus=g,cpu=c,ram=m,rho=response.rho(apps[k],g,c,m))
            vec.append((g,c,m) if good else (0,0.,0.))
        tab=[(0.,0.,0.)]*size
        for z in range(1,size):
            bit=z&-z;v=vec[bit.bit_length()-1];old=tab[z-bit];tab[z]=tuple(a+b for a,b in zip(old,v))
        allowed.append(ok);tables.append(tab)
    payload=dict(salt='COPACK_R8_POOL_V1',gpu_type=typ,contract={k:contract[k] for k in jobs},nodes=ns,jobs=jobs,locks_without_rho={k:{f:locks[k][f] for f in ('node','gpu_type','gpus','cpu','ram')} for k in locked},mask=None)
    # Encoding is independently reconstructed; only the numeric mask changes.
    b=wire(payload);left,right=b.split(b'"mask":null');prefix=left+b'"mask":';found=[]
    for scan in range(upper if scanned is None else scanned):
        parts=[size-1-scan,scan] if len(ns)==2 else [size-1]
        if any(parts[i]&~allowed[i] or any(use[i][j]+tables[i][parts[i]][j]>n[f]+1e-7 for j,f in enumerate(('gpus','cpu','ram'))) for i,n in enumerate(ns)):continue
        mask=fixed
        for i,k in enumerate(free):mask|=((scan>>i)&1)<<jobs.index(k)
        layout=tuple((nid,tuple(k for i,k in enumerate(jobs) if ((mask>>i)&1 if len(ns)==2 else 0)==ni)) for ni,nid in enumerate(names))
        found.append((hashlib.sha256(prefix+str(mask).encode()+right).hexdigest(),layout,mask,scan))
    found.sort();pool=[dict(hash=key,canonical=layout,mask=mask,scan_mask=scan) for key,layout,mask,scan in found[:256]]
    return dict(pool=pool,count=len(found),upper=upper,names=names,jobs=jobs,free=free,refs=refs)
def verify_pool(t,contract,nodes,locks,apps,response):
    assert 0<=t['scanned']<=t['raw_masks_upper']
    x=reconstruct(contract,nodes,locks,apps,response,t['gpu_type'],t['scanned'])
    assert t['raw_masks_upper']==x['upper'] and t['nodes']==x['names'] and t['jobs']==x['jobs'] and t['free_jobs']==x['free']
    assert t['feasible_count']==x['count']
    if t['enumeration_complete']:
        assert t['scanned']==x['upper'] and t['pool_count']==min(256,x['count']) and x['count']>0
        assert wire(t['pool'])==wire(x['pool']) and t['pool_hash']==h(x['pool']) and t['pool_limit_hit']==(x['count']>256)
    else:assert t['pool'] is None and t['pool_hash'] is None
    return x['refs']
