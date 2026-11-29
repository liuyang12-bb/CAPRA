"""Ordered complete physical groups; deterministic profile-blind SHA256 pool."""
import json,hashlib,heapq
from dataclasses import asdict
from .tune import proportional
POOL_LIMIT=256
SALT='COPACK_R8_POOL_V1'
CAP=1e-7
def encode(x):return json.dumps(x,sort_keys=True,separators=(',',':'),ensure_ascii=False).encode('utf8')
def canonical(ids,members):return tuple((nid,tuple(sorted(members[nid]))) for nid in ids)
class Worst:
    def __init__(self,key,item):self.key=key;self.item=item
    def __lt__(self,other):return self.key>other.key

def scope(contract,nodes):
    if len({n.gpu_type for n in nodes})>3:return False
    if any(n.gpus>8 or n.gpus<1 or not isinstance(n.gpus,int) for n in nodes):return False
    if any(p['nodes']!=1 or not isinstance(p['gpus'],int) or p['gpus']<1 for p in contract.values()):return False
    return all(sum(n.gpu_type==t for n in nodes)<=2 and sum(p['gpu_type']==t for p in contract.values())<=16 for t in {n.gpu_type for n in nodes})

def build_type(owner,typ):
    ns=sorted([n for n in owner.nodes if n.gpu_type==typ],key=lambda n:n.id);ids=[n.id for n in ns];jobs=sorted(k for k,p in owner.contract.items() if p['gpu_type']==typ);free=[k for k in jobs if k not in owner.locks];locked=[k for k in jobs if k in owner.locks]
    upper=(1<<len(free)) if len(ids)==2 else 1
    tr=dict(gpu_type=typ,nodes=ids,jobs=jobs,free_jobs=free,raw_masks_upper=upper,scanned=0,feasible_count=0,enumeration_complete=False,pool_limit_hit=False,pool=None,pool_hash=None)
    owner.trace['types'].append(tr);owner.check('enumeration','type_begin')
    lock_use=[[0,0.,0.] for n in ns];fixed=0
    for k in locked:
        a=owner.locks[k];index=ids.index(a.node);fixed|=index<<jobs.index(k)
        for j,v in enumerate((a.gpus,a.cpu,a.ram)):lock_use[index][j]+=v
    legal=[0 for n in ns];refs={};totals=[[0,0.,0.] for n in ns]
    for i,k in enumerate(free):
        for ni,n in enumerate(ns):
            p=owner.plan[k];g=p.gpus;c=g*n.cpu/n.gpus;m=g*n.ram/n.gpus
            if g<=n.gpus and owner.response.legal(g,c,m,n):
                a=proportional(p,n,owner.response,owner.apps[k]);refs[k,n.id]=a;legal[ni]|=1<<i
                owner.trace['references'][k+'|'+n.id]=asdict(a)
    # Each side has its own subset sums; locks use actual quotas.
    size=1<<len(free);sums=[]
    for ni,n in enumerate(ns):
        vectors=[(owner.contract[k]['gpus'],refs[k,n.id].cpu,refs[k,n.id].ram) if (k,n.id) in refs else (0,0.,0.) for k in free]
        tab=[(0,0.,0.)]*size
        for mask in range(1,size):
            if mask%256==0:owner.check('enumeration','subset_boundary')
            bit=mask&-mask;i=bit.bit_length()-1;prev=tab[mask^bit];v=vectors[i];tab[mask]=tuple(prev[j]+v[j] for j in range(3))
        sums.append(tab)
    payload=dict(salt=SALT,gpu_type=typ,contract={k:owner.contract[k] for k in jobs},nodes=[asdict(n) for n in ns],jobs=jobs,locks_without_rho={k:{f:getattr(owner.locks[k],f) for f in ('node','gpu_type','gpus','cpu','ram')} for k in locked},mask=None)
    serialized=encode(payload);left,right=serialized.split(b'"mask":null');prefix=left+b'"mask":';heap=[];allbits=size-1
    for mask in range(upper):
        if mask%256==0:owner.check('enumeration','mask_boundary')
        parts=[allbits^mask,mask] if len(ns)==2 else [allbits];valid=True
        for ni,n in enumerate(ns):
            if parts[ni]&~legal[ni]:valid=False;break
            if any(lock_use[ni][j]+sums[ni][parts[ni]][j]>cap+CAP for j,cap in enumerate((n.gpus,n.cpu,n.ram))):valid=False;break
        tr['scanned']+=1
        if not valid:continue
        tr['feasible_count']+=1;full=fixed
        for i,k in enumerate(free):full|=((mask>>i)&1)<<jobs.index(k)
        digest=hashlib.sha256(prefix+str(full).encode()+right).hexdigest()
        if len(heap)<POOL_LIMIT or digest<=heap[0].key[0]:
            members={nid:[] for nid in ids}
            for i,k in enumerate(jobs):members[ids[(full>>i)&1] if len(ids)==2 else ids[0]].append(k)
            can=canonical(ids,members);item=dict(mask=full,scan_mask=mask,hash=digest,canonical=can);key=(digest,can)
            if len(heap)<POOL_LIMIT:heapq.heappush(heap,Worst(key,item))
            elif key<heap[0].key:heapq.heapreplace(heap,Worst(key,item))
    owner.check('enumeration','scan_finished');assert tr['feasible_count']>0,'NO_PROPORTIONAL_COMPLETE_GROUP_IN_SUPPORTED_SCOPE'
    pool=[v.item for v in sorted(heap,key=lambda v:v.key)];tr.update(pool=pool,pool_count=len(pool),pool_hash=hashlib.sha256(encode(pool)).hexdigest(),pool_limit_hit=tr['feasible_count']>POOL_LIMIT,enumeration_complete=True)
    return tr
