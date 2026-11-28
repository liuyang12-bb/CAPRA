"""Minimal R5 construct_d copy: only trial loss score and node comparator change."""
from .placement_direct_r5 import DirectPlacement,better_node
from .contracts import serialized
from .remaining_loss_direct_r7 import remaining_loss
def timed_loss(p,legal,U):
    before=p.clock()
    try:return remaining_loss(p.contract,p.nodes,p.apps,p.response,p.current,p.locks,p.remaining,p.costs,p.started,legal,U,p.budget_check)
    finally:p.trace['timing']['LB_nested']=p.trace['timing'].get('LB_nested',0.)+p.clock()-before
def better_lookahead(a,b):
    return better_node(dict(a,delta=a['Q']),dict(b,delta=b['Q']))
class LookaheadPlacement(DirectPlacement):
    def construct_d(self):
        self.trace['D_status']='CONSTRUCTING';layout=dict(self.trace['prefix_layout']);todo=sorted(set(self.contract)-set(self.locks))
        self.budget_check();initial=self.check(layout,todo);self.trace['initial_check']=initial
        assert initial['feasible'],'INITIAL_CAN_FINISH_CONTRADICTS_VALID_F'
        for n in self.nodes:
            self.budget_check();tid=self.solve(n.id,[k for k,v in layout.items() if v==n.id],'LOCK_INITIAL')
            self.trace['prefix_trace_ids'][n.id]=tid
        ordering=[]
        for k in todo:
            self.budget_check();row=dict(job=k,candidates=[],legal_nodes=[],pressure=None,complete=False);self.trace['ordering'].append(row);pressures=[]
            for n in self.nodes:
                if n.gpu_type!=self.contract[k]['gpu_type']:continue
                self.budget_check();trial=dict(layout);trial[k]=n.id;result=self.check(trial,[j for j in todo if j!=k])
                item=dict(node=n.id,can_finish=result);row['candidates'].append(item)
                if result['feasible']:
                    self.budget_check();c,m=self.response.preferred(self.apps[k],self.contract[k]['gpus'],n);self.trace['counts']['preferred_queries']+=1
                    assert self.response.legal(self.contract[k]['gpus'],c,m,n)
                    pressure=max(0.,c/n.cpu-self.contract[k]['gpus']/n.gpus,m/n.ram-self.contract[k]['gpus']/n.gpus)
                    item.update(preferred_cpu=c,preferred_ram=m,pressure=pressure);row['legal_nodes'].append(n.id);pressures.append(pressure)
            self.budget_check();assert pressures,'EMPTY_INITIAL_A_WITH_VALID_F'
            row.update(pressure=max(pressures),complete=True);ordering.append((len(row['legal_nodes']),-self.contract[k]['gpus'],-round(max(pressures),12),k))
        self.budget_check();order=[x[-1] for x in sorted(ordering)];self.trace['order']=order
        for i,k in enumerate(order):
            self.budget_check();step=dict(job=k,index=i,candidates=[],complete=False,chosen_node=None);self.trace['steps'].append(step);remaining=order[i+1:]
            options=[]
            for n in self.nodes:
                if n.gpu_type!=self.contract[k]['gpu_type']:continue
                self.budget_check();trial=dict(layout);trial[k]=n.id;legal=self.check(trial,remaining)
                option=dict(node=n.id,can_finish=legal,remaining_jobs=list(remaining),loss_lower_bound=None,Q=None,lb_status='NOT_STARTED' if legal['feasible'] else 'CAN_FINISH_REJECTED');step['candidates'].append(option)
                if not legal['feasible']:continue
                before_id=self.trace['prefix_trace_ids'][n.id];self.budget_check()
                after_id=self.solve(n.id,[j for j,v in trial.items() if v==n.id],'D_AFTER')
                bs=self.trace['allocation_traces'][before_id]['score'];ats=self.trace['allocation_traces'][after_id]['score']
                option.update(before_trace_id=before_id,after_trace_id=after_id,delta=ats['phi']-bs['phi'],inserted_new_cost=ats['jobs'][k]['new_cost'],keeps_current_node=self.current.get(k) is not None and self.current[k].node==n.id)
                lb=timed_loss(self,legal,remaining)
                option.update(lookahead=lb,loss_lower_bound=lb['loss_lower_bound'],Q=option['delta']-lb['loss_lower_bound'],lb_status='COMPLETE')
                options.append(option)
            self.budget_check();assert options,'NO_EXTENSION_AFTER_TRUE_CAN_FINISH'
            chosen=options[0]
            for option in options[1:]:
                if better_lookahead(option,chosen):chosen=option
            layout[k]=chosen['node'];self.trace['prefix_trace_ids'][chosen['node']]=chosen['after_trace_id']
            step.update(complete=True,chosen_node=chosen['node'],choice_rule='Q_EPS_NEW_COST_KEEP_CURRENT_NODE_ID')
            self.trace['prefix_layout']=dict(layout)
        self.budget_check();a={}
        for tid in self.trace['prefix_trace_ids'].values():a.update(self.vectors[tid])
        self.check_alloc(a,True);s=self.score(a)
        node_sum=sum(self.trace['allocation_traces'][tid]['score']['phi'] for tid in self.trace['prefix_trace_ids'].values())
        assert abs(s['phi']-node_sum)<=1e-7,'NODE_UTILITY_SUM'
        assert {k:x.node for k,x in a.items()}==layout,'D_POST_IDENTITY_TRANSFORM'
        self.budget_check();self.trace['D_status']='COMPLETE'
        return dict(label='D',feasible=True,trace_ids=dict(self.trace['prefix_trace_ids']),allocations=serialized(a),score=s),a
