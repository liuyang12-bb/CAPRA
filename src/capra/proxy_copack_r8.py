"""Joint q0 and <=4 monotone upgrades; no allocator imports or calls."""
from dataclasses import asdict
from .costs import transition,EPS
CAP=1e-7
class Proxy:
    def __init__(self,owner):self.o=owner;self.grid={};self.group_cache={};self.stats=dict(requests=0,cold=0,hits=0,upgrades=0,next_checks=0,joint_queries=0)
    def data(self,k,nid,need_grid):
        o=self.o;key=k+'|'+nid;n=o.nm[nid];p=o.plan[k]
        if key not in o.trace['job_node']:
            ref=o.trace['references'].get(key);a=o.locks[k] if k in o.locks else o.reference(k,nid)
            t=transition(k,a,o.current,o.locks,o.remaining,o.apps,o.costs,o.started)
            o.trace['job_node'][key]=dict(job=k,node=nid,locked=k in o.locks,reference=ref,transition=t,alpha=max(0.,1-t['delay']/180.))
        rec=o.trace['job_node'][key]
        if not need_grid or rec['locked'] or key in self.grid:return rec
        o.check('proxy','grid_begin');ref=rec['reference'];g=p.gpus
        cs=sorted(set(float(x*g) for x in o.response.data['cpu_axis'])|{ref['cpu']});ms=sorted(set(float(x*g) for x in o.response.data['ram_axis'])|{ref['ram']})
        points=[(c,m) for c in cs for m in ms if o.response.legal(g,c,m,n)];assert len(points)<=60
        values=o.response.rhos(o.apps[k],g,points) if hasattr(o.response,'rhos') else [o.response.rho(o.apps[k],g,c,m) for c,m in points]
        grid=[dict(cpu=c,ram=m,rho=r) for (c,m),r in zip(points,values)];keep=[i for i,x in enumerate(grid) if x['rho']>=ref['rho']-EPS]
        rec.update(grid=grid,retained=keep,chain=[],grid_complete=False);self.grid[key]=rec;self.stats['joint_queries']+=len(points);o.check('proxy','joint_query_finished')
        low=[i for i in keep if grid[i]['cpu']<=ref['cpu']+EPS and grid[i]['ram']<=ref['ram']+EPS]
        q0=min(low,key=lambda i:(round(grid[i]['cpu']/n.cpu+grid[i]['ram']/n.ram,12),-round(grid[i]['rho'],12),grid[i]['cpu'],grid[i]['ram']));rec['chain']=[q0]
        for _ in range(4):
            a=grid[rec['chain'][-1]];options=[]
            for i in keep:
                b=grid[i];den=(b['cpu']-a['cpu'])/n.cpu+(b['ram']-a['ram'])/n.ram
                if b['cpu']>=a['cpu'] and b['ram']>=a['ram'] and b['rho']>a['rho']+EPS and den>EPS:options.append(((-round((b['rho']-a['rho'])/den,12),round(den,12),b['cpu'],b['ram']),i))
            if not options:break
            rec['chain'].append(min(options)[1]);o.check('proxy','chain_step')
        rec['grid_complete']=True;return rec
    def group(self,nid,members):
        o=self.o;ids=tuple(sorted(members));key=(nid,ids);self.stats['requests']+=1;warm=key in self.group_cache
        if warm:
            self.stats['hits']+=1;pid=self.group_cache[key];o.trace['proxy_requests'].append(dict(node=nid,jobs=ids,cache_hit=True,id=pid));return o.trace['proxy_groups'][pid]
        o.check('proxy','group_begin');before=o.clock();pid=len(o.trace['proxy_groups']);rec=dict(id=pid,node=nid,jobs=ids,complete=False,steps=[],next_checks=0);o.trace['proxy_groups'].append(rec);self.group_cache[key]=pid;self.stats['cold']+=1;o.trace['proxy_requests'].append(dict(node=nid,jobs=ids,cache_hit=False,id=pid))
        n=o.nm[nid];pointers={};quota={};data={}
        for k in ids:
            d=self.data(k,nid,True);data[k]=d
            if k in o.locks:quota[k]=asdict(o.locks[k])
            else:pointers[k]=0;quota[k]=dict(d['grid'][d['chain'][0]])
        used_c=sum(x['cpu'] for x in quota.values());used_m=sum(x['ram'] for x in quota.values());assert used_c<=n.cpu+CAP and used_m<=n.ram+CAP
        while True:
            options=[]
            for k in sorted(pointers):
                rec['next_checks']+=1;d=data[k];i=pointers[k]+1
                if i>=len(d['chain']):continue
                a=quota[k];b=d['grid'][d['chain'][i]];dc=b['cpu']-a['cpu'];dm=b['ram']-a['ram'];gain=d['alpha']*(b['rho']-a['rho']);den=dc/n.cpu+dm/n.ram
                if gain>EPS and used_c+dc<=n.cpu+CAP and used_m+dm<=n.ram+CAP:options.append(((-round(gain/den,12),round(den,12),k,i),k,i,b))
            if not options:break
            _,k,i,b=min(options);a=quota[k];used_c+=b['cpu']-a['cpu'];used_m+=b['ram']-a['ram'];quota[k]=dict(b);pointers[k]=i;rec['steps'].append(dict(job=k,index=i));self.stats['upgrades']+=1
            assert len(rec['steps'])<=4*len(pointers) and used_c<=n.cpu+CAP and used_m<=n.ram+CAP;o.check('proxy','group_upgrade')
        assert rec['next_checks']<=len(pointers)*(4*len(pointers)+1)
        rec.update(pointers=pointers,used_cpu=used_c,used_ram=used_m,phi=sum(data[k]['alpha']*quota[k]['rho'] for k in ids),seconds=o.clock()-before,complete=True)
        self.stats['next_checks']+=rec['next_checks'];o.check('proxy','group_finished');return rec
