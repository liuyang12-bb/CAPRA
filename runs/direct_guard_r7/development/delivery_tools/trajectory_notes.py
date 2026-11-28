"""Only compare actual recorded trajectories; never reconstruct candidates."""
from pathlib import Path
import sys
R=Path.cwd() if (Path.cwd()/'configs/experiment_manifest_direct_guard_r7.json').exists() else Path('D:/科研启航/CAPRA-direct-guard-r7');sys.path[:0]=[str(R/'src'),str(R/'scripts')]
from capra.protocol_direct_guard_r7 import *
from budget_direct_guard_r7 import assert_window
assert_window();out=RUN/'analysis';records=load(out/'worst_trajectories.json');notes=[]
for entry in records:
    a={r['round']:r for r in entry['trajectories']['CAPRA-Direct-G']};b={r['round']:r for r in entry['trajectories']['CAPRA-Direct-GL']};counts=dict(common_recorded_rounds=0,both_allocated=0,GPU_type_or_count_diff=0,batch_contract_diff=0,node_diff_same_GPU_and_batch=0,only_one_allocated=0);first=None
    for rid in sorted(set(a)&set(b)):
        counts['common_recorded_rounds']+=1;x,y=a[rid],b[rid];px,py=x['plan'],y['plan']
        if (px is None)!=(py is None):counts['only_one_allocated']+=1;first=first or dict(round=rid,G_plan=px,GL_plan=py)
        if px is None or py is None:continue
        counts['both_allocated']+=1;gpu=(px['gpu_type'],px['gpus'])!=(py['gpu_type'],py['gpus']);batch=(px['atomic_bsz'],px['accum_steps'])!=(py['atomic_bsz'],py['accum_steps']);counts['GPU_type_or_count_diff']+=gpu;counts['batch_contract_diff']+=batch
        if not gpu and not batch and x['allocation']['node']!=y['allocation']['node']:counts['node_diff_same_GPU_and_batch']+=1
        if gpu or batch:first=first or dict(round=rid,G_plan=px,GL_plan=py)
    notes.append(dict(scenario=entry['comparison']['scenario'],worst_job=entry['comparison']['worst_absolute'],counts=counts,first_observed_allocation_or_GPU_batch_difference=first,scope='Observed divergent GPU/batch/placement trajectories for preregistered worst absolute degradation job; not a same-state Phi counterfactual or single-action causal attribution'))
generator=RUN/'development/delivery_tools/trajectory_notes.py';generator.parent.mkdir(parents=True,exist_ok=True);source=Path(__file__).read_bytes()
if generator.exists():assert generator.read_bytes()==source
else:generator.write_bytes(source)
dump(out/'worst_trajectory_observations.json',dict(notes=notes,generator=generator.relative_to(R).as_posix(),generator_sha256=sha(generator),no_new_candidates_or_training=True));print('R7_RECORDED_TRAJECTORIES_COMPARED',len(notes))
