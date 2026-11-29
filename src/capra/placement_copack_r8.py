"""Frozen G plus independently generated complete groups, top4 exact, <=64 merges."""
import time,json,hashlib,itertools
from dataclasses import dataclass,asdict
from .contracts import JobGpuPlan,Allocation,serialized,validate
from .placement_direct_r5 import gpu_contract,fingerprint,better_complete
from .placement_direct_guard_r7 import select_guard
from .ram_slack import RepairAllocator
from .costs import evaluate,EPS
from .pool_copack_r8 import build_type,scope,encode
from .proxy_copack_r8 import Proxy
from .runner_direct_r5 import convert

def sealed_hash(x):return hashlib.sha256(json.dumps(x,sort_keys=True,separators=(',',':'),ensure_ascii=False,default=convert).encode('utf8')).hexdigest()
def compact(score):return {k:score[k] for k in ('phi','total_delay','total_new_cost','changes')}
class RecordingClock:
    def __init__(self,base=time.perf_counter):self.base=base;self.first=None;self.calls=0
    def __call__(self):
        value=self.base();self.calls+=1
        if self.first is None:self.first=value
        return value
class PDeadline(Exception):
    def __init__(self,phase):self.phase=phase
@dataclass
class Result:
    allocations:dict
    guard_allocations:dict
    trace:dict

def check_alloc(plan,a,nodes,apps,response,locks):
    validate(plan,a,nodes,locks);nm={n.id:n for n in nodes}
    for k,x in a.items():
        n=nm[x.node];assert response.legal(x.gpus,x.cpu,x.ram,n);assert abs(x.rho-response.rho(apps[k],x.gpus,x.cpu,x.ram))<=1e-7
        if k not in locks:assert x.rho>=response.rho(apps[k],x.gpus,n.cpu*x.gpus/n.gpus,n.ram*x.gpus/n.gpus)-EPS

class Packing:
    def __init__(self,witness,nodes,apps,response,current,locks,remaining,costs,started,deadline,clock,method):
        self.contract=gpu_contract(witness);self.plan={k:JobGpuPlan(**p,node=locks[k].node if k in locks else '') for k,p in self.contract.items()};self.nodes=sorted(nodes,key=lambda n:n.id);self.nm={n.id:n for n in nodes};self.apps=apps;self.response=response;self.current=current;self.locks=locks;self.remaining=remaining;self.costs=costs;self.started=started;self.deadline=deadline;self.clock=clock;self.method=method
        self.trace=dict(status='P_NOT_STARTED',online_eligible=False,types=[],references={},job_node={},proxy_groups=[],proxy_requests=[],exact_requests=[],combinations=[],phase_times=dict(enumeration=0.,proxy=0.,exact=0.,merge=0.),budget_checks=0,budget_event=None,deadline=deadline,qualified_at=None,complete_at=None)
        self.proxy=Proxy(self);self.allocator=None
    def check(self,phase,boundary):
        now=self.clock();self.trace['budget_checks']+=1;self.trace['last_check']=dict(phase=phase,boundary=boundary,time=now)
        if now>=self.deadline:
            self.trace['budget_event']=dict(phase=phase,boundary=boundary,time=now,overrun_seconds=now-self.deadline);raise PDeadline(phase)
    def reference(self,k,nid):return Allocation(**self.trace['references'][k+'|'+nid])
    def execute(self):
        if not self.contract:self.trace['status']='P_EMPTY_PLAN';return None,None
        if self.clock()>=self.deadline:self.trace['status']='P_NOT_STARTED_BUDGET';self.trace['budget_event']=dict(phase='not_started',time=self.clock(),overrun_seconds=max(0.,self.clock()-self.deadline));return None,None
        if not scope(self.contract,self.nodes):self.trace['status']='P_UNSUPPORTED_SCOPE';return None,None
        phase='enumeration';before=self.clock();a=None;score=None
        try:
            for typ in sorted({n.gpu_type for n in self.nodes}):build_type(self,typ)
            self.trace['phase_times'][phase]=self.clock()-before;phase='proxy';before=self.clock()
            for typ in self.trace['types']:
                ranked=[]
                for item in typ['pool']:
                    self.check('proxy','candidate_begin');delay=0.;changes=0;phi=0.;proxy_ids={}
                    for nid,members in item['canonical']:
                        if self.method=='CAPRA-CoPack':
                            group=self.proxy.group(nid,members);phi+=group['phi'];proxy_ids[nid]=group['id']
                        for k in members:
                            data=self.proxy.data(k,nid,False);delay+=data['transition']['delay'];changes+=data['transition']['gpu_change']
                            if self.method=='CAPRA-CoPack-Shape':phi+=data['alpha']
                    ranked.append(dict(mask=item['mask'],hash=item['hash'],canonical=item['canonical'],proxy_phi=phi,total_delay=delay,changes=changes,proxy_ids=proxy_ids));self.check('proxy','candidate_finished')
                ranked.sort(key=lambda x:(-round(x['proxy_phi'],12),round(x['total_delay'],12),x['changes'],x['canonical']));typ['ranked']=ranked;typ['top_masks']=[x['mask'] for x in ranked[:4]];typ['exact']=[]
            self.trace['phase_times'][phase]=self.clock()-before;phase='exact';before=self.clock();self.allocator=RepairAllocator(self.plan,self.nodes,self.apps,self.response,self.current,self.locks);actual={}
            for ti,typ in enumerate(self.trace['types']):
                for index,row in enumerate(typ['ranked'][:4]):
                    rec=dict(index=index,mask=row['mask'],canonical=row['canonical'],requests=[],complete=False);typ['exact'].append(rec);allocation={}
                    for nid,ids in row['canonical']:
                        if not ids:continue
                        self.check('exact','request_begin');began=self.clock();warm=('ram_slack_v1',nid,tuple(ids)) in self.allocator.cache
                        part,meta=self.allocator.solve(nid,ids);end=self.clock();request=dict(id=len(self.trace['exact_requests']),node=nid,jobs=ids,cache_hit=warm,ram_trace_id=meta['ram_trace_id'],start=began,end=end);self.trace['exact_requests'].append(request);rec['requests'].append(request['id']);allocation.update(part);self.check('exact','request_finished')
                    check_alloc({k:self.plan[k] for k in allocation},allocation,[self.nm[nid] for nid in typ['nodes']],self.apps,self.response,{k:v for k,v in self.locks.items() if k in allocation})
                    assert set(allocation)==set(typ['jobs']);value=evaluate(allocation,self.current,self.locks,self.remaining,self.apps,self.costs,self.started,180.)
                    rec.update(complete=True,allocations=serialized(allocation),score=value);actual[ti,index]=allocation;self.check('exact','type_candidate_finished')
            assert self.allocator.requests<=24;self.trace['phase_times'][phase]=self.clock()-before;phase='merge';before=self.clock()
            lists=[t['exact'] for t in self.trace['types']];combinations=sorted(itertools.product(*lists),key=lambda values:tuple(x['canonical'] for x in values));best=None
            for values in combinations:
                self.check('merge','combination_begin');indices=[x['index'] for x in values];allocation={}
                for ti,index in enumerate(indices):
                    assert not set(allocation)&set(actual[ti,index]);allocation.update(actual[ti,index])
                allocation={k:allocation[k] for k in sorted(allocation)};check_alloc(self.plan,allocation,self.nodes,self.apps,self.response,self.locks);value=evaluate(allocation,self.current,self.locks,self.remaining,self.apps,self.costs,self.started,180.)
                rec=dict(indices=indices,canonical=[x['canonical'] for x in values],score=compact(value));self.trace['combinations'].append(rec)
                if best is None or better_complete(value,best):a,score,best=allocation,value,value;self.trace['chosen_combination']=len(self.trace['combinations'])-1
                self.check('merge','combination_finished')
            assert len(combinations)<=64 and len(self.trace['combinations'])==len(combinations);self.check('merge','complete_qualification');self.trace.update(status='P_COMPLETE',online_eligible=True,complete_at=self.clock(),allocations=serialized(a),score=score)
            self.check('merge','final_qualification');self.trace['qualified_at']=self.clock()
        except PDeadline as error:
            self.trace.update(status={'enumeration':'P_ENUMERATION_BUDGET','proxy':'P_PROXY_BUDGET','exact':'P_EXACT_BUDGET','merge':'P_MERGE_BUDGET'}[error.phase],online_eligible=False)
        except Exception as error:
            self.trace['status']='P_IMPLEMENTATION_ERROR';error.copack_diagnostic=self.trace;raise
        finally:
            self.trace['phase_times'][phase]=self.clock()-before;self.trace['proxy_stats']=dict(self.proxy.stats);self.trace['allocator']=self.allocator.stats() if self.allocator is not None else None
        return (a,score) if self.trace['status']=='P_COMPLETE' else (None,None)

def select_copack(witness,nodes,apps,response,current,locks,remaining,costs,started,pre,method,clock=time.perf_counter):
    assert method in ('CAPRA-CoPack','CAPRA-CoPack-Shape');contract=gpu_contract(witness)
    snapshot=lambda:sealed_hash(dict(witness=serialized(witness),current=serialized(current),locks=serialized(locks),remaining=remaining,started=sorted(started),nodes=[asdict(n) for n in nodes],apps=apps,response=response.data,pre_gpu=pre,costs=costs))
    initial=snapshot();checks=[dict(where='BEFORE_G',fingerprint=fingerprint(contract),state=initial)];recording=RecordingClock(clock);before=clock()
    ga,g=select_guard(witness,nodes,apps,response,current,locks,remaining,costs,started,pre,variant='R5',clock=recording)
    g_seconds=clock()-before;assert recording.first is not None and snapshot()==initial;gh=sealed_hash(g);checks.append(dict(where='AFTER_G',fingerprint=fingerprint(contract),state=snapshot()));gc=next(c for c in g['candidates'] if c['label']==g['selected'])
    p=Packing(witness,nodes,apps,response,current,locks,remaining,costs,started,recording.first+5.,clock,method);before=clock();pa,ps=p.execute();p_seconds=clock()-before
    assert snapshot()==initial and sealed_hash(g)==gh;checks.append(dict(where='AFTER_P',fingerprint=fingerprint(contract),state=snapshot()));actual=ga;selected='G'
    if pa is not None and better_complete(ps,gc['score']):actual=pa;selected='P'
    outer=dict(contract=contract,contract_fingerprint=fingerprint(contract),contract_checks=checks,g_trace=g,g_trace_hash=gh,G_allocations=serialized(ga),G_score=gc['score'],G_internal_winner=g['selected'],P=p.trace,P_status=p.trace['status'],selected=selected,phi=(ps if selected=='P' else gc['score'])['phi'],horizon=180.,placement_start=recording.first,placement_deadline=recording.first+5.,recording_clock_calls=recording.calls,timing=dict(G=g_seconds,P=p_seconds,proxy_nested=p.trace['phase_times']['proxy'],exact_nested=p.trace['phase_times']['exact']),candidate_seconds=clock()-recording.first)
    return Result(actual,ga,outer)
