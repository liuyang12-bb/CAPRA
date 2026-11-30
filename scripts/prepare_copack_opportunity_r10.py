from pathlib import Path
import sys,random,argparse
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
from capra.r10.common import *
def main():
    p=argparse.ArgumentParser();p.add_argument('--check',action='store_true');args=p.parse_args();base=load(ROOT/'configs/cluster.json');source=dict(application_definition='third_party/sia/sia-simulator/applications.py',application_definition_sha256=sha(ROOT/'third_party/sia/sia-simulator/applications.py'),job_definition_sha256=sha(ROOT/'third_party/sia/sia-simulator/job.py'),batch=BATCH,requested_num_replicas=2,no_epoch_or_training_target_change=True);all_inputs=[]
    if args.check:
        saved=load(DATA/'generation_index.json')
        for item in saved['files']:
            assert sha(ROOT/item['path'])==item['sha256']
        print(json.dumps(dict(status='PASS',files=len(saved['files']))));return
    assert not DATA.exists(),'NO_INPUT_OVERWRITE';DATA.mkdir(parents=True)
    for scene,spec in SCENARIOS.items():
        cfg=[dict(n,cpu=n['gpus']*spec['CPU_per_GPU'],ram=n['gpus']*spec['RAM_per_GPU']) for n in base];dump(ROOT/cluster(scene),cfg)
        if scene in ('E5','E6'):continue
        for seed in spec['seeds']:
            rng=random.Random(seed);rows=[];prov=[];seen={}
            for batch_i in range(8):
                size=24 if batch_i==0 else 8;c=(size//4 if spec['sensitive_count']==20 else size//2);app_list=[spec['sensitive']]*c+['bert']*(size-c);rng.shuffle(app_list)
                for app in app_list:
                    n=seen.get(app,0);seen[app]=n+1;name=f'{app}-r10-{scene.lower()}-s{seed}-{n:03d}';row=dict(name=name,time=0 if batch_i==0 else batch_i*600,application=app,num_replicas=2,batch_size=BATCH[app]);rows.append(row);prov.append(dict(**row,batch_index=batch_i,workload_seed=seed,source_template=source))
            path=ROOT/workload(scene,seed);table(path,rows,['name','time','application','num_replicas','batch_size']);dump(DATA/f'provenance/{scene}_seed{seed}.json',dict(scenario=scene,seed=seed,semantics='Controlled synthetic resource complementarity; no production-trace or hardware claim',jobs=prov,sha256=sha(path)));all_inputs.append(dict(path=path.relative_to(ROOT).as_posix(),sha256=sha(path)))
    original=read_csv(ROOT/workload('E1',0));by={a:[q for q in original if q['application']==a] for a in ('cifar10','bert')};rows=[];transform=[];rng=random.Random(0)
    for i in range(20):
        group=by['cifar10'][2*i:2*i+2]+by['bert'][2*i:2*i+2];rng.shuffle(group)
        for q in group:
            new=dict(q,time=i*2400);rows.append(new);transform.append(dict(name=q['name'],original_time=q['time'],sparse_time=new['time'],batch_index=i))
    sparse=ROOT/workload('E6',0);table(sparse,rows,['name','time','application','num_replicas','batch_size']);dump(DATA/'provenance/E6_seed0.json',dict(source=workload('E1',0),source_sha256=sha(ROOT/workload('E1',0)),jobs=rows,arrival_transformation=transform,sha256=sha(sparse)));all_inputs.append(dict(path=sparse.relative_to(ROOT).as_posix(),sha256=sha(sparse)));dump(DATA/'provenance/E5_seed0.json',dict(same_workload_path=workload('E1',0),sha256=sha(ROOT/workload('E1',0)),only_change='9 CPU/GPU, RAM unchanged'));dump(DATA/'generation_index.json',dict(status='GENERATED_NOT_YET_VALIDATED',source=source,files=all_inputs,E5_reuses_E1_seed0=True,all_seeds_generated_before_results=True));dump(ROOT/'configs/protocol_copack_opportunity_r10.json',dict(version=VERSION,baseline=BASE,algorithm=ALGORITHM,scenarios=SCENARIOS,methods=METHODS,batch=BATCH,interval=60,H=180,seed_definition='Only within-arrival-batch shuffle and names; runtime seed stays0 for every method',response=RESPONSE,anchor=dict(CPU_per_GPU=3,RAM_per_GPU=62.5),time_limits=load(RUN/'task_clock.json'),order=cells(),GL=False,algorithm_changed=False));dump(RUN/'matrix_ledger.json',dict(cells=[dict(c,status='NOT_STARTED',attempts=[],reason='PREFLIGHT_NOT_YET_PASSED') for c in cells()]));print(json.dumps(dict(status='GENERATED',inputs=len(all_inputs),cells=42)),flush=True)
if __name__=='__main__':main()
