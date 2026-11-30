from pathlib import Path
import os,time,json,hashlib,subprocess,csv,random
from datetime import datetime,timezone
ROOT=Path(__file__).resolve().parents[3];RUN=ROOT/'runs/copack_opportunity_r10';DATA=ROOT/'data/copack_opportunity_r10'
BASE='ca5436c51dd1d4386a780655b46c47ba0ed03f70';ALGORITHM='513f17245cb94c1a1c7cf7cdda264588606a2f51';VERSION='CAPRA_COPACK_OPPORTUNITY_R10'
METHODS=('SIA-SMART-P','SIA-SMART-AUX','CAPRA-CoPack');BATCH={'cifar10':2048,'bert':384,'deepspeech2':320};NUMERIC=dict(OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',MKL_NUM_THREADS='1',NUMEXPR_NUM_THREADS='1',PYTHONHASHSEED='0');EPS=1e-9;CAP=1e-7;RESPONSE='data/scenarios_r1/responses_original.json'
SCENARIOS={f'E{i}':dict(sensitive='cifar10' if i in (1,2,5,6) else 'deepspeech2',sensitive_count=20 if i in (2,4) else 40,CPU_per_GPU=9 if i==5 else 3,RAM_per_GPU=46.875 if i in (3,4) else 62.5,seeds=[0,1,2] if i<=4 else [0]) for i in range(1,7)}
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def digest(x):return hashlib.sha256(json.dumps(x,sort_keys=True,separators=(',',':'),ensure_ascii=False).encode()).hexdigest()
def load(p):return json.loads(Path(p).read_text('utf8'))
def dump(p,x):
    p=Path(p);p.parent.mkdir(parents=True,exist_ok=True);tmp=p.with_name(p.name+f'.{os.getpid()}.tmp');tmp.write_text(json.dumps(x,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    for n in range(5):
        try:os.replace(tmp,p);return
        except PermissionError:
            if n==4:raise
            time.sleep(.01*(2**n))
def utc():return datetime.now(timezone.utc).isoformat()
def git(*args):
    env={k:v for k,v in os.environ.items() if k!='GIT_CONFIG_COUNT' and not k.startswith(('GIT_CONFIG_KEY_','GIT_CONFIG_VALUE_'))};env['GIT_TERMINAL_PROMPT']='0';p=subprocess.run(['git','-C',str(ROOT),*args],env=env,capture_output=True,timeout=180);assert p.returncode==0,(args,p.stderr.decode('utf8',errors='replace'));return p.stdout
def read_csv(p):
    with Path(p).open(encoding='utf8',newline='') as f:return list(csv.DictReader(f))
def table(p,rs,fields=None):
    p=Path(p);p.parent.mkdir(parents=True,exist_ok=True);fields=fields or list(dict.fromkeys(k for q in rs for k in q))
    with p.open('w',encoding='utf8',newline='') as f:w=csv.DictWriter(f,fields);w.writeheader();w.writerows(rs)
def workload(scene,seed):return f'data/copack_opportunity_r10/{"E1" if scene=="E5" else scene}_seed{seed}.csv'
def cluster(scene):return f'configs/copack_opportunity_r10/cluster_{scene}.json'
def cells():
    order=[(f'E{i}',s) for s in (0,1,2) for i in range(1,5)]+[('E5',0),('E6',0)];out=[]
    for scene,s in order:
        offset=(int(scene[1:])-1+s)%3;methods=METHODS[offset:]+METHODS[:offset]
        for method in methods:
            i=len(out)+1;out.append(dict(index=i,scenario=scene,instance=f'{scene}_seed{s}',seed=s,runtime_seed=0,method=method,expected_job_count=80,workload=workload(scene,s),cluster=cluster(scene),responses=RESPONSE,output=f'runs/copack_opportunity_r10/formal/{scene}/seed{s}/{method}/attempt01'))
    return out
def make_jobs(rows,nodes):
    from capra.upstream import Job,APPLICATIONS
    types=list(dict.fromkeys(n.gpu_type for n in nodes));return [Job(q['name'],{t:APPLICATIONS[t][q['application']] for t in types},float(q['time']),target_num_replicas=int(q['num_replicas']),target_batch_size=int(q['batch_size'])) for q in rows]
def source_hashes():
    old=load(ROOT/'configs/experiment_manifest_copack_eval_r9_phase1.json')['source_files_sha256'];names=set(old)
    names|={p.relative_to(ROOT).as_posix() for p in (ROOT/'src/capra/r10').rglob('*.py')};names|={p.relative_to(ROOT).as_posix() for p in (ROOT/'scripts').glob('*r10.py')};names|={p.relative_to(ROOT).as_posix() for p in DATA.rglob('*') if p.is_file()};names|={p.relative_to(ROOT).as_posix() for p in (ROOT/'configs/copack_opportunity_r10').glob('*.json')};names|={'configs/protocol_copack_opportunity_r10.json','docs/CAPRA_COPACK_R10_OPPORTUNITY_DESIGN.md'};return {p:sha(ROOT/p) for p in sorted(names)}
