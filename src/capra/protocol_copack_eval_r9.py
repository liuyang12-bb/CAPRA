"""R9 experimental shell only. Frozen R8 algorithms are inherited byte for byte."""
from pathlib import Path
import os,json,hashlib,csv,subprocess,time
from decimal import Decimal
from datetime import datetime,timezone
ROOT=Path(__file__).resolve().parents[2];RUN=ROOT/'runs/copack_eval_r9_phase1';DATA=ROOT/'data/copack_eval_r9_phase1'
BASE='513f17245cb94c1a1c7cf7cdda264588606a2f51';VERSION='CAPRA_COPACK_EVAL_R9_PHASE1'
METHODS=('SIA-SMART-P','CAPRA-CoPack','SIA-SMART-AUX');EPS=1e-9;CAP_EPS=1e-7
NUMERIC=dict(OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',MKL_NUM_THREADS='1',NUMEXPR_NUM_THREADS='1',PYTHONHASHSEED='0')
SOURCE_SHA=['57464732e9312955814270871ff5b74698fc5008c74b776e7a4eff2d7e031b5a','4c470d8930a9f26486a6921e65ed30824d51171bf64f63b67cae4d6070613f47','5b53b2c362f614dd6fd55601e7ae6c0debf30cc388504f686aeb0aab6c59bf67','44bf2d9867d9acdafb9be712279c113840a7e8d0b28b5547321d937bb91f6afd','a7e8617149bf06e34c99c8021658ba2dc187bb6ba8a35f748e32dbe80ed23e3c','d5784170a1f0fa0607a9dabf902523b7d1a28a1b91df69803ead629884852933','4e1b05a28dd0bbe8c281e75421ddd56344530f7a597907ec4ce73d11a8839039','41e72fc2e3575cde258a553aca2ffdbdafe988cecc8f959a98ef2abaa8344fa6','1ef283bcd56f4635a9def33790ee4aabe63b0739239d48846751e96cec0453a2','e02b9e7e2a23b996eaa125c91265d224fe581328aed9dd075b2b1da57748e8d6']
INDEX_SHA=['ccd47875a2091bbeef8d9b8453befec48c2683a94d671e4362aa44c6e10bb9ec','57d52da533a6a0d6c90701c20910ba647ffe413106b121a8f15f2af1d3b0fef8','b8d357d04c4acd5cdd7385260f5134073368516882d3377e1c71aa00f2890b83','7479b726c78101ead26732420c30b9c113fee28b0a54d47ec9bc820860ad78e2','419e8c2a7981ef12f6031dfe64aa827c1db95620199a102548932900d3f27407','b4d319240f8d02da52b9c7cb5a3addce96b6fdd8d302cc878e85181167c41652','c73ab9ce3f0a9dd7044474b1cd3ca0ac0262155c15f0b6597db1cca00782545b','8df9d3ed5c34c18d0819d86245ff06335ab20487b1b1fd4088afa52c4dccd013','fd96be85c7e0a74b8ac9a324e6313eaacf8b95631f66ec9ba02195c1939d52fd','f622bd2611f113d70ed39750fcd32b2035961a2e87fed71fd356d31a2a58d1ea']
COUNTS=[80]*6+[78,78,75,78];ELIGIBLE=[502,512,506,510,510,521,78,78,75,78]
COMPOSITION=[(45,20,15),(46,11,23),(52,13,15),(42,15,23),(43,11,26),(46,16,18),(68,2,8),(64,4,10),(63,6,6),(65,5,8)]
IDS=[f'N{i}' for i in range(1,7)]+[f'P{i}' for i in range(1,5)]
SOURCES={k:dict(id=k,family='newtrace' if k[0]=='N' else 'philly',source=f'third_party/sia/sia-simulator/workloads/{"newtrace" if k[0]=="N" else "philly"}/workload-{k[1:]}.csv',source_sha256=SOURCE_SHA[i],retained_indices_sha256=INDEX_SHA[i],expected=COUNTS[i],eligible=ELIGIBLE[i],source_rows=960 if k[0]=='N' else 160,composition=dict(zip(('cifar10','bert','deepspeech2'),COMPOSITION[i])),input=f'data/copack_eval_r9_phase1/{k}.csv') for i,k in enumerate(IDS)}
ORDER=[('N1','SIA-SMART-P'),('N1','CAPRA-CoPack'),('P1','CAPRA-CoPack'),('P1','SIA-SMART-P'),('N2','SIA-SMART-P'),('N2','CAPRA-CoPack'),('P2','CAPRA-CoPack'),('P2','SIA-SMART-P'),('N3','SIA-SMART-P'),('N3','CAPRA-CoPack'),('P3','CAPRA-CoPack'),('P3','SIA-SMART-P'),('N4','SIA-SMART-P'),('N4','CAPRA-CoPack'),('P4','CAPRA-CoPack'),('P4','SIA-SMART-P'),('N5','SIA-SMART-P'),('N5','CAPRA-CoPack'),('N6','CAPRA-CoPack'),('N6','SIA-SMART-P'),('N1','SIA-SMART-AUX'),('P1','SIA-SMART-AUX'),('N2','SIA-SMART-AUX'),('P2','SIA-SMART-AUX')]
CLUSTER='configs/cluster.json';RESPONSE='data/scenarios_r1/responses_original.json'
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def digest(x):return hashlib.sha256(json.dumps(x,sort_keys=True,separators=(',',':')).encode()).hexdigest()
def load(p):return json.loads(Path(p).read_text('utf8'))
def dump(p,x):
    p=Path(p);p.parent.mkdir(parents=True,exist_ok=True);tmp=p.with_name(p.name+f'.{os.getpid()}.tmp');tmp.write_bytes((json.dumps(x,ensure_ascii=False,indent=2)+'\n').encode('utf8'));os.replace(tmp,p)
def utc():return datetime.now(timezone.utc).isoformat()
def git(*args,check=True):
    env={k:v for k,v in os.environ.items() if k!='GIT_CONFIG_COUNT' and not k.startswith(('GIT_CONFIG_KEY_','GIT_CONFIG_VALUE_'))};env['GIT_TERMINAL_PROMPT']='0'
    r=subprocess.run(['git','-C',str(ROOT),*args],env=env,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
    if check:assert r.returncode==0,(args,r.stderr.decode('utf8',errors='replace'))
    return r.stdout if check else r
def input_rows(p,expected=None):
    with Path(p).open(encoding='utf8',newline='') as f:rows=list(csv.DictReader(f))
    assert rows and len(rows)==len({r['name'] for r in rows})
    if expected is not None:assert len(rows)==expected,('ACTUAL_N_MISMATCH',p,len(rows),expected)
    for r in rows:
        assert Decimal(r['time']).is_finite() and Decimal(r['time'])>=0;g=Decimal(r['num_replicas']);b=Decimal(r['batch_size']);assert g==int(g) and 1<=g<=8 and b==int(b) and b>0
    return rows
def cells():return [dict(index=i,instance=k,scenario=k,method=m,expected_job_count=SOURCES[k]['expected'],workload=SOURCES[k]['input'],cluster=CLUSTER,responses=RESPONSE,output=f'runs/copack_eval_r9_phase1/{VERSION}/{i:02d}_{k}/{m}') for i,(k,m) in enumerate(ORDER,1)]
def source_files():
    old=load(RUN/'base_git_blobs.json')['objects'];names={p for p in old if p.startswith(('src/capra/','third_party/sia/'))}
    names|={p.relative_to(ROOT).as_posix() for d in ('src/capra','scripts','tests') for p in (ROOT/d).glob('*r9.py')};names|={p.relative_to(ROOT).as_posix() for p in DATA.glob('*') if p.is_file()};names|={CLUSTER,RESPONSE,'requirements_v2.lock.txt','pyproject.toml','scripts/scenario_control.py','configs/protocol_copack_eval_r9_phase1.json','configs/protocol_copack_r8.json','docs/CAPRA_R3_SMART_PROVENANCE.json','docs/CAPRA_R3_SMART.patch','docs/CAPRA_COPACK_EVAL_R9_PHASE1_DESIGN.md'}
    return {p:sha(ROOT/p) for p in sorted(names)}
def remaining_to(monotonic,epoch):return min(monotonic-time.monotonic(),epoch-time.time())
