"""Independent joint grid, chain, complete-group consumption and top-four math."""
from .audit_pool_copack_r8 import legal,canon,wire
from .audit_loss_direct_r7 import pure_transition
from .audit_r4 import close
E=1e-9
def verify_proxy(p,r,nodes,apps,response,costs,method):
    cur=r['current'];locks=r['locks'];rem=r['lock_remaining'];seen=set(r['started']);contract=r['selection']['contract'];jn=p['job_node']
    for key,d in jn.items():
        k=d['job'];nid=d['node'];n=nodes[nid];assert key==k+'|'+nid and d['locked']==(k in locks)
        a=locks[k] if k in locks else p['references'][key];assert d['reference']==p['references'].get(key)
        expected=pure_transition(k,a,cur,locks,rem,apps,costs,seen);assert d['transition']==expected;close(d['alpha'],max(0,1-expected['delay']/180))
        if method.endswith('-Shape'):assert 'grid' not in d
        if 'grid' not in d:continue
        assert k not in locks and method=='CAPRA-CoPack';g=contract[k]['gpus'];ref=d['reference']
        cs=sorted(set(float(c*g) for c in response.data['cpu_axis'])|{ref['cpu']});ms=sorted(set(float(m*g) for m in response.data['ram_axis'])|{ref['ram']});points=[(c,m) for c in cs for m in ms if legal(g,c,m,n,response)]
        assert len(points)==len(d['grid'])<=60
        for (c,m),q in zip(points,d['grid']):assert (c,m)==(q['cpu'],q['ram']);close(q['rho'],response.rho(apps[k],g,c,m))
        grid=d['grid'];ret=[i for i,q in enumerate(grid) if q['rho']>=ref['rho']-E];assert ret==d['retained']
        low=[i for i in ret if grid[i]['cpu']<=ref['cpu']+E and grid[i]['ram']<=ref['ram']+E]
        best=min(low,key=lambda i:(round(grid[i]['cpu']/n['cpu']+grid[i]['ram']/n['ram'],12),-round(grid[i]['rho'],12),grid[i]['cpu'],grid[i]['ram']))
        chain=[best]
        for _ in range(4):
            a=grid[chain[-1]];choices=[]
            for i in ret:
                b=grid[i];dc=b['cpu']-a['cpu'];dm=b['ram']-a['ram'];den=dc/n['cpu']+dm/n['ram']
                if dc>=0 and dm>=0 and b['rho']>a['rho']+E and den>E:choices.append(((-round((b['rho']-a['rho'])/den,12),round(den,12),b['cpu'],b['ram']),i))
            if not choices:break
            chain.append(min(choices)[1])
        assert d['chain']==chain if d['grid_complete'] else d['chain']==chain[:len(d['chain'])]
    cache={};requests=p['proxy_requests'];groups=p['proxy_groups'];cold=hits=0
    for req in requests:
        key=(req['node'],tuple(req['jobs']));assert req['cache_hit']==(key in cache)
        if key in cache:assert req['id']==cache[key];hits+=1
        else:assert req['id']==cold;cache[key]=cold;cold+=1
        group=groups[req['id']];assert key==(group['node'],tuple(group['jobs']))
    assert len(requests)<=1536 and len(groups)==cold
    upgrades=checks=0
    for gi,g in enumerate(groups):
        assert g['id']==gi and g['jobs']==sorted(g['jobs']);nid=g['node'];n=nodes[nid];ids=g['jobs'];quota={};ptr={};data={}
        if not g['complete']:continue
        for k in ids:
            d=jn[k+'|'+nid];data[k]=d
            if k in locks:quota[k]=locks[k]
            else:assert d['grid_complete'];ptr[k]=0;quota[k]=d['grid'][d['chain'][0]]
        c=sum(q['cpu'] for q in quota.values());m=sum(q['ram'] for q in quota.values());assert c<=n['cpu']+1e-7 and m<=n['ram']+1e-7;steps=[];nc=0
        while True:
            options=[]
            for k in sorted(ptr):
                nc+=1;d=data[k];i=ptr[k]+1
                if i==len(d['chain']):continue
                a=quota[k];b=d['grid'][d['chain'][i]];dc=b['cpu']-a['cpu'];dm=b['ram']-a['ram'];delta=d['alpha']*(b['rho']-a['rho']);den=dc/n['cpu']+dm/n['ram']
                if delta>E and c+dc<=n['cpu']+1e-7 and m+dm<=n['ram']+1e-7:options.append(((-round(delta/den,12),round(den,12),k,i),k,i,b))
            if not options:break
            _,k,i,b=min(options);a=quota[k];c+=b['cpu']-a['cpu'];m+=b['ram']-a['ram'];ptr[k]=i;quota[k]=b;steps.append(dict(job=k,index=i))
        assert steps==g['steps'] and ptr==g['pointers'] and nc==g['next_checks']<=len(ptr)*(4*len(ptr)+1) and len(steps)<=4*len(ptr)
        close(c,g['used_cpu']);close(m,g['used_ram']);close(sum(data[k]['alpha']*quota[k]['rho'] for k in ids),g['phi']);upgrades+=len(steps);checks+=nc
    stats=p.get('proxy_stats')
    if stats:
        assert (stats['requests'],stats['cold'],stats['hits'])==(len(requests),cold,hits)
        assert stats['joint_queries']==sum(len(d.get('grid',[])) for d in jn.values())
        if all(g['complete'] for g in groups):assert (stats['upgrades'],stats['next_checks'])==(upgrades,checks)
    for t in p['types']:
        if 'ranked' not in t:continue
        rows=t['ranked'];assert len(rows)==len(t['pool']);assert {x['mask'] for x in rows}=={x['mask'] for x in t['pool']};lookup={x['mask']:x for x in t['pool']}
        for row in rows:
            item=lookup[row['mask']];assert canon(row['canonical'])==canon(item['canonical']) and row['hash']==item['hash'];phi=delay=0.;changes=0;proxyids={}
            for nid,ids in row['canonical']:
                if method=='CAPRA-CoPack':
                    g=groups[cache[nid,tuple(ids)]];assert g['complete'];phi+=g['phi'];proxyids[nid]=g['id']
                for k in ids:
                    d=jn[k+'|'+nid];delay+=d['transition']['delay'];changes+=d['transition']['gpu_change']
                    if method.endswith('-Shape'):phi+=max(0,1-d['transition']['delay']/180)
            close(phi,row['proxy_phi']);close(delay,row['total_delay']);assert changes==row['changes'] and proxyids==row['proxy_ids']
        expect=sorted(rows,key=lambda x:(-round(x['proxy_phi'],12),round(x['total_delay'],12),x['changes'],canon(x['canonical'])))
        assert rows==expect and t['top_masks']==[x['mask'] for x in expect[:4]]
