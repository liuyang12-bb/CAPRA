"""Compact factual readout of sealed R10 results; no optimizer or simulation."""
from pathlib import Path
import json,csv,time,shutil
from collections import defaultdict,Counter
R=Path('D:/科研启航/CAPRA-copack-opportunity-r10');RUN=R/'runs/copack_opportunity_r10';A=RUN/'analysis'
def load(p):return json.loads(p.read_text('utf8'))
def read(name):
    with (A/name).open(encoding='utf8',newline='') as f:return list(csv.DictReader(f))
def packed(rows,keys):return dict(columns=keys,rows=[[q.get(k) for k in keys] for q in rows])
def main():
    b=load(RUN/'budget_ledger.json');assert not any(q['state']=='RUNNING' for q in b['attempts']);m=load(RUN/'matrix_ledger.json');ms=load(A/'mechanisms.json');out={}
    out['states']=load(RUN/'batch_completion.json')
    out['main']=packed(read('main_results.csv'),['index','scenario','workload_seed','method','status','completed','mean_jct','p95_jct','p99_jct','total_recovery','pure_node_migrations','decision_p95','logical_wall_seconds'])
    out['comparisons']=packed(read('comparisons.csv'),['scenario','seed','baseline','method','pair_status','improvement_pct'])
    out['families']=packed(read('aggregate_by_scenario_family.csv'),['group','baseline','method','coverage','planned','conditional_reduction_pct','planned_reduction_pct'])
    out['mechanisms']=[dict(scenario=q['scenario'],seed=q['seed'],method=q['method'],qualification=q['qualification'],selection=q['selection'],pool=q['pool'],coverage=q['coverage_normalized'],opportunity_counts=q['opportunity']['counts'] if q['opportunity'] else None,decision=q['timing']['decision_seconds']) for q in ms]
    groups=defaultdict(Counter)
    for q in read('application_resource_response.csv'):
        if q['application']=='bert':continue
        key=(q['scenario'],q['method'],q['qualification'],q['application']);g=groups[key]
        for k in ('training_seconds','CPU_conditional_delta_rho_integral','RAM_conditional_delta_rho_integral','CPU_positive_actual_training_seconds','RAM_positive_actual_training_seconds','rho_training_integral','proportional_rho_training_integral'):g[k]+=float(q.get(k) or 0)
    out['resource_sensitive']=[dict(scenario=s,method=me,qualification=qu,application=ap,**dict(v),CPU_mean_delta=v['CPU_conditional_delta_rho_integral']/v['training_seconds'],RAM_mean_delta=v['RAM_conditional_delta_rho_integral']/v['training_seconds'],mean_rho=v['rho_training_integral']/v['training_seconds'],mean_proportional_rho=v['proportional_rho_training_integral']/v['training_seconds']) for (s,me,qu,ap),v in groups.items() if v['training_seconds']]
    out['budget']=dict(preparation=b['preparation_elapsed_seconds'],phase01=b['phase01_elapsed_seconds'],command_seconds_by_kind={k:sum(q['charged_seconds'] for q in b['attempts'] if q['kind']==k) for k in sorted({q['kind'] for q in b['attempts']})},closed_owned_attempts=len(b['attempts']),all_cleanup_zero=all(q['cleanup']['active_after_cleanup']==0 for q in b['attempts']))
    out['remaining']=load(A/'remaining_cells.json');out['statistics']=load(A/'aggregate_statistics.json')
    p=A/'compact_final_readout.json';p.write_text(json.dumps(out,ensure_ascii=False,indent=2)+'\n',encoding='utf8');own=RUN/'analysis_tools';own.mkdir(exist_ok=True);shutil.copyfile(__file__,own/Path(__file__).name);print(json.dumps({k:v for k,v in out.items() if k not in ('mechanisms','resource_sensitive','statistics')},ensure_ascii=False))
if __name__=='__main__':main()
