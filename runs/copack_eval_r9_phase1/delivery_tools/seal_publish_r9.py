"""Final R9 metadata seal and authorized non-forced push; no simulations."""
from pathlib import Path
import sys,time,json,hashlib,shutil,subprocess,os
R=Path('D:/科研启航/CAPRA-copack-evaluation-r9');HERE=Path(__file__).resolve().parent;sys.path[:0]=[str(R/'src'),str(R/'scripts')]
from capra.protocol_copack_eval_r9 import *
from budget_copack_eval_r9 import Budget
def remote_refs():return {line.split()[1]:line.split()[0] for line in git('ls-remote','--heads','--tags','origin').decode().splitlines()}
class FrozenBudget:
    def __init__(self):self.data=load(RUN/'budget_ledger.json')
    def task_left(self):return remaining_to(self.data['task_deadline_monotonic'],self.data['task_deadline_epoch'])
    def formal_left(self):return remaining_to(self.data['formal_deadline_monotonic'],self.data['formal_deadline_epoch'])
def check_deadline(b):assert b.task_left()>0 and b.formal_left()>0,'ORIGINAL_TASK_OR_FORMAL_DEADLINE_EXPIRED'
def seal():
    begin=time.monotonic();b=Budget();check_deadline(b);assert not any(a['state']=='RUNNING' for a in b.data['attempts']);m=load(R/'configs/experiment_manifest_copack_eval_r9_phase1.json');latest=load(RUN/'latest_verification_receipt.json');assert sha(R/latest['path'])==latest['sha256'];v=load(R/latest['path']);assert v['status']=='PASS';matrix=load(RUN/'matrix_ledger.json')['cells']
    for p,h in m['source_files_sha256'].items():assert sha(R/p)==h
    for p,h in m['validation_files_sha256'].items():assert sha(R/p)==h
    for p,h in load(RUN/'protected_base_sha256.json').items():assert sha(R/p)==h
    io=load(RUN/'orchestration_revision02/io_continuation_manifest.json');ioexec=load(RUN/'orchestration_revision02/execution_revision.json');assert load(RUN/'orchestration_revision02/validation_gate.json')['status']=='PASS'
    assert sha(RUN/'orchestration_revision02/io_continuation_manifest.json')==ioexec['revision_manifest_sha256']
    for p,h in io['revision_files_sha256'].items():assert sha(R/p)==h
    assert matrix[11]['status']=='IMPLEMENTATION_ERROR' and len(matrix[11]['attempts'])==1 and matrix[11]['completed_count']==15
    assert sha(R/matrix[11]['output']/'failure.json')==io['failed_cell_failure_sha256']
    assert git('merge-base','--is-ancestor',ioexec['orchestration_execution_commit'],git('rev-parse','HEAD').decode().strip(),check=False).returncode==0
    for c in matrix:
        for p,h in c.get('sealed_files_sha256',{}).items():assert sha(R/c['output']/p)==h
    assert all(a.get('cleanup',{}).get('active_after_cleanup')==0 for a in b.data['attempts']);qa=load(RUN/'figure_review.json');assert qa['status']=='PASS'
    for p,h in qa['files_sha256'].items():assert sha(R/p)==h
    own=RUN/'delivery_tools';own.mkdir(exist_ok=True);shutil.copyfile(__file__,own/'seal_publish_r9.py')
    old=load(RUN/'old_local_refs.json');local_changes=[]
    for ref,oid in old.items():
        current=git('rev-parse',ref,check=False);now=current.stdout.decode().strip() if current.returncode==0 else None
        if now!=oid:local_changes.append(dict(ref=ref,before=oid,after=now))
    record=dict(status='PASS',algorithm_base_commit=BASE,frozen_execution_code_commit=m['actual_execution_head'],valid_cells=v['valid_cells'],expected_cells=24,main_pairs=v['main_pairs'],old_algorithm_files_unchanged=True,old_base_files_unchanged=len(load(RUN/'protected_base_sha256.json')),old_local_ref_changes_observed_not_rolled_back=local_changes,all_owned_job_objects_closed_zero=True,verification=latest,source_fingerprint=m['source_fingerprint'],source_snapshot_sha256=m['source_snapshot_sha256'],figure_review=qa,preparation_elapsed_seconds=b.data['preparation_elapsed_seconds'],validation_command_seconds=b.validation_used(),formal_simulation_seconds=sum(a['charged_seconds'] for a in b.data['attempts'] if a['kind']=='formal_simulation'),formal_audit_seconds=sum(a['charged_seconds'] for a in b.data['attempts'] if a['kind']=='formal_audit'),analysis_command_seconds=sum(a['charged_seconds'] for a in b.data['attempts'] if a['kind']=='formal_analysis'),formal_elapsed_at_seal=time.monotonic()-b.data['formal_start_monotonic'],task_elapsed_at_seal=time.monotonic()-b.data['task_start_monotonic'],push_pending=True)
    record.update(orchestration_revision=ioexec,failed_cell12_preserved_without_retry=True,io_continuation_scope=io['scope']);dump(RUN/'final_verification.json',record);b.data['phase']='SEALED_LOCAL';b.data['sealing_metadata_seconds']=time.monotonic()-begin;b.save()
    artifact=[p for p in RUN.rglob('*') if p.is_file() and p.name!='final_artifact_manifest.json']+[R/'CAPRA_COPACK_EVAL_R9_PHASE1_START_HERE.md',R/'configs/experiment_manifest_copack_eval_r9_phase1.json']+list((R/'docs').glob('CAPRA_COPACK_EVAL_R9*.md'))+list((R/'data/copack_eval_r9_phase1').glob('*'))
    dump(RUN/'final_artifact_manifest.json',dict(files_sha256={p.relative_to(R).as_posix():sha(p) for p in sorted(set(artifact))},self_excluded=True,delivery_commit_recorded_outside_commit=True,utc=utc()))
    large=[(p.relative_to(R).as_posix(),p.stat().st_size) for p in artifact if p.stat().st_size>=95*1024*1024];assert not large,('GITHUB_SINGLE_FILE_CHUNKING_REQUIRED_PRESERVE_ORIGINALS',large)
    git('add','--','src/capra/*r9.py','scripts/*r9.py','tests/*r9.py','configs/*copack_eval_r9*.json','data/copack_eval_r9_phase1','docs/CAPRA_COPACK_EVAL_R9*.md','CAPRA_COPACK_EVAL_R9_PHASE1_START_HERE.md','runs/copack_eval_r9_phase1');assert all(x.startswith('A\t') for x in git('diff','--cached','--name-status',BASE).decode().splitlines()),'OLD_BASELINE_EDIT';git('diff','--check',BASE,'--','src','scripts','tests');git('commit','-q','-m','CAPRA CoPack R9 phase1: controlled 24-cell evidence, AUX ablations and independent audits');assert not git('status','--porcelain')
    for p,h in load(RUN/'final_artifact_manifest.json')['files_sha256'].items():assert sha(R/p)==h
    check_deadline(b);receipt=dict(status='PASS',branch=git('branch','--show-current').decode().strip(),delivery_commit=git('rev-parse','HEAD').decode().strip(),execution_code_commit=m['actual_execution_head'],algorithm_base_commit=BASE,valid_cells=v['valid_cells'],main_pairs=v['main_pairs'],artifact_manifest_sha256=sha(RUN/'final_artifact_manifest.json'),worktree_clean=True,all_owned_cleanup_zero=True,preparation_seconds=b.data['preparation_elapsed_seconds'],formal_elapsed_seconds=time.monotonic()-b.data['formal_start_monotonic'],task_elapsed_seconds=time.monotonic()-b.data['task_start_monotonic']);dump(HERE/'r9_local_delivery_receipt.json',receipt);print(json.dumps(receipt),flush=True)
def push():
    b=FrozenBudget();check_deadline(b);assert git('remote','get-url','origin').decode().strip().rstrip('/').removesuffix('.git')=='https://github.com/liuyang12-bb/CAPRA','ORIGIN_CHANGED_NO_PUSH';local=load(HERE/'r9_local_delivery_receipt.json');head=git('rev-parse','HEAD').decode().strip();assert head==local['delivery_commit'] and not git('status','--porcelain');assert sha(RUN/'final_artifact_manifest.json')==local['artifact_manifest_sha256'];before=remote_refs();dump(HERE/'r9_remote_refs_before_push.json',before);branch=local['branch'];ref='refs/heads/'+branch
    if ref in before and before[ref] not in (head,BASE,local['execution_code_commit']):
        branch=branch+'-delivery-'+head[:8];ref='refs/heads/'+branch;assert ref not in before or before[ref]==head;git('branch',branch,head)
    print('R9_PUSHING_ONLY',branch,head,flush=True)
    env={k:v for k,v in os.environ.items() if k!='GIT_CONFIG_COUNT' and not k.startswith(('GIT_CONFIG_KEY_','GIT_CONFIG_VALUE_'))};env['GIT_TERMINAL_PROMPT']='0'
    assert min(b.task_left(),b.formal_left())>30,'NOT_ENOUGH_BUDGET_FOR_PUSH';p=subprocess.run(['git','-C',str(R),'push','origin',head+':'+ref],env=env,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=min(600,int(min(b.task_left(),b.formal_left())-10)))
    if p.returncode:raise RuntimeError(dict(action='push R9 branch',exit_code=p.returncode,stderr=p.stderr.decode('utf8',errors='replace')))
    after=remote_refs();assert after.get(ref)==head;initial=load(RUN/'old_remote_refs.json');changes=[dict(ref=k,before=v,after=after.get(k)) for k,v in initial.items() if after.get(k)!=v];check_deadline(b)
    receipt=dict(**local,published_branch=branch,verified_remote_sha=after[ref],remote_other_ref_changes_observed_not_rolled_back=changes,remote_prior_ref_count=len(initial),no_force_push=True,no_merge=True,repository='https://github.com/liuyang12-bb/CAPRA',entry_url=f'https://github.com/liuyang12-bb/CAPRA/blob/{head}/CAPRA_COPACK_EVAL_R9_PHASE1_START_HERE.md',branch_url='https://github.com/liuyang12-bb/CAPRA/tree/'+branch,push_stdout=p.stdout.decode('utf8',errors='replace'),formal_elapsed_at_remote_verification=time.monotonic()-b.data['formal_start_monotonic'],task_elapsed_at_remote_verification=time.monotonic()-b.data['task_start_monotonic']);dump(HERE/'r9_github_push_receipt.json',receipt);print(json.dumps(receipt,ensure_ascii=False),flush=True)
if __name__=='__main__':push() if '--push' in sys.argv else seal()
