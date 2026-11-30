from pathlib import Path
import sys,time,zipfile
R=Path('D:/科研启航/CAPRA-copack-opportunity-r10');sys.path[:0]=[str(R/'src'),str(R/'scripts')]
from capra.r10.common import *
from capra.r10.control import Budget
b=Budget();assert load(RUN/'mechanism/independent_audit.json')['status']=='PASS';specs=cells()
for q in specs:
    for k in ('workload','cluster','responses'):q[k+'_sha256']=sha(ROOT/q[k])
dev=ROOT/'configs/copack_opportunity_r10/development_manifest.json';assert not dev.exists();dump(dev,dict(version=VERSION,baseline=BASE,algorithm=ALGORITHM,development=True,cells=specs));source={p.relative_to(ROOT).as_posix():sha(p) for p in (ROOT/'src/capra/r10').glob('*.py')};dump(RUN/'validation/development_source_hashes.json',source)
with zipfile.ZipFile(RUN/'validation/development_source_snapshot.zip','w',zipfile.ZIP_DEFLATED) as z:
    for p in source:z.write(ROOT/p,p)
res=b.run('phase01_targeted_validation',[sys.executable,'-X','utf8','-B','scripts/validate_copack_opportunity_r10.py'],RUN/'control/targeted_validation/attempt01',180);assert res['state']=='PASS';index=[]
for spec in [q for q in specs if q['scenario']=='E3' and q['seed']==0]:
    path=RUN/'development/smoke'/spec['method']/'attempt01';folder=RUN/'control/smoke'/spec['method']/'simulation_attempt01';deadline=time.monotonic()+270;cmd=[sys.executable,'-X','utf8','-B','scripts/simulate_copack_opportunity_r10.py','--manifest',dev.relative_to(ROOT).as_posix(),'--cell',str(spec['index']),'--output',str(path),'--deadline-monotonic',str(deadline),'--stop-file',str(folder/'cooperative_stop.json'),'--smoke','--max-rounds','8'];sim=b.run('phase01_smoke_simulation',cmd,folder,300,cell=spec['index']);assert sim['state']=='PASS';auditout=path/'independent_audit_attempt01';audit=b.run('phase01_smoke_audit',[sys.executable,'-X','utf8','-B','scripts/audit_copack_opportunity_r10.py','--directory',str(path),'--output',str(auditout)],RUN/'control/smoke'/spec['method']/'audit_attempt01',180,cell=spec['index']);assert audit['state']=='PASS';s=load(auditout/'summary.json');assert s['audit_status']=='PASS' and s['mean_jct'] is None and s['expected_job_count']==80;index.append(dict(method=spec['method'],directory=path.relative_to(ROOT).as_posix(),simulation=sim,audit=audit,completed=s['completed_count'],expected=80,full_JCT=None));print(json.dumps(dict(event='R10_SMOKE_PASS',method=spec['method'],completed=s['completed_count'],expected=80)),flush=True)
dump(RUN/'validation/smoke_index.json',index);dump(RUN/'validation/validation_gate.json',dict(status='PASS',units='validation/unit_gate.json',smokes=3,low_RAM=True,source_hashes=source,all_actual_method_paths_audited=True));print('R10_MINIMUM_VALIDATION_PASSED',flush=True)
