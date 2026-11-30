"""Immutable code/input snapshot after bounded validation, before first formal cell."""
from pathlib import Path
import sys,argparse,zipfile
ROOT=Path(__file__).resolve().parents[1];sys.path[:0]=[str(ROOT/'src'),str(ROOT/'scripts')]
from capra.r10.common import *
def main():
    p=argparse.ArgumentParser();p.add_argument('--check',action='store_true');a=p.parse_args();mp=ROOT/'configs/experiment_manifest_copack_opportunity_r10.json'
    if a.check:
        m=load(mp)
        for n,h in m['source_files_sha256'].items():assert sha(ROOT/n)==h
        assert sha(ROOT/m['source_snapshot'])==m['source_snapshot_sha256'];print(json.dumps({'status':'PASS','execution_code_commit':m['execution_code_commit']}));return
    assert not mp.exists(),'NO_MANIFEST_OVERWRITE';assert load(RUN/'validation/validation_gate.json')['status']=='PASS' and load(RUN/'mechanism/independent_audit.json')['status']=='PASS' and load(RUN/'preflight/preflight.json')['formal_gate'];b=load(RUN/'budget_ledger.json');assert not any(q['state']=='RUNNING' for q in b['attempts']);assert time.monotonic()-b['task_start_monotonic']<=5400 and time.monotonic()-b['phase01_start_monotonic']<=2700
    for n,h in load(RUN/'protected_baseline_sha256.json').items():assert sha(ROOT/n)==h
    critical=load(RUN/'validation/validation_gate.json')['source_hashes']
    for n in ('runner.py','audit.py','opportunity.py','opportunity_log.py','common.py'):path='src/capra/r10/'+n;assert sha(ROOT/path)==critical[path],('VALIDATED_RUNTIME_CHANGED',path)
    sources=source_hashes();snapshot=RUN/'execution_source_snapshot.zip'
    with zipfile.ZipFile(snapshot,'w',zipfile.ZIP_DEFLATED) as z:
        for name in sources:z.write(ROOT/name,name)
    specs=cells()
    for c in specs:
        for k in ('workload','cluster','responses'):c[k+'_sha256']=sha(ROOT/c[k])
    validation={p.relative_to(ROOT).as_posix():sha(p) for folder in ('validation','development/smoke','preflight','mechanism') for p in (RUN/folder).rglob('*') if p.is_file()};m=dict(version=VERSION,baseline=BASE,algorithm=ALGORITHM,execution_code_commit=git('rev-parse','HEAD').decode().strip(),cells=specs,source_files_sha256=sources,source_fingerprint=digest(sources),source_snapshot=snapshot.relative_to(ROOT).as_posix(),source_snapshot_sha256=sha(snapshot),validation_evidence_sha256=validation,phase01_elapsed_seconds=time.monotonic()-b['phase01_start_monotonic'],runtime_seed=0,workload_seeds=[0,1,2],interval=60,horizon=180,max_rounds=6000,logical_cell_limit_seconds=600,simulation_command_cap_seconds=420,audit_command_cap_seconds=180,cell_postprocessing_reserve_seconds=15,time_accounting='Simulation and audit command caps include30s cleanup. Audit cap is further reduced to leave15s within600s logical cell. Original task/formal deadlines always take precedence.',formal_window_seconds=28800,global_task_seconds=36000,closure_reserve_seconds=1200,stop_rules='Original StopTracker30 actual-progress rounds after all arrivals;3 full decisions>30s. Any shared correctness/audit failure stops. Normal timeout/negative/P-rate is not a retry.',seed0_gate='Independent prefix audit PASS, actual profile-complementary selected type rounds in every E1-E4, no correctness/no-progress/control-overhead failure; never gate on wins. Ordinary audited timeouts remain partial and do not trigger tuning.',numeric=NUMERIC,GL=False,old_algorithm_files_modified=False)
    dump(mp,m);dump(RUN/'freeze_receipt.json',dict(status='FROZEN',manifest_sha256=sha(mp),execution_code_commit=m['execution_code_commit'],source_fingerprint=m['source_fingerprint'],source_file_count=len(sources),source_snapshot_sha256=m['source_snapshot_sha256'],phase01_elapsed_seconds=m['phase01_elapsed_seconds'],utc=utc()));dump(RUN/'matrix_ledger.json',dict(cells=[dict(c,status='NOT_STARTED',attempts=[],reason='FROZEN_PENDING_EXECUTION') for c in specs]));print(json.dumps(dict(event='R10_FROZEN',execution_code_commit=m['execution_code_commit'],source_files=len(sources),cells=42,phase01_seconds=m['phase01_elapsed_seconds'])),flush=True)
if __name__=='__main__':main()
