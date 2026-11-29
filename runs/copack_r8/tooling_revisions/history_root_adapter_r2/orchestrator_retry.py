from pathlib import Path
import sys,os,shutil
R=Path('D:/科研启航/CAPRA-copack-r8');sys.path[:0]=[str(R/'src'),str(R/'scripts')]
from capra.protocol_copack_r8 import *
from budget_copack_r8 import Budget
b=Budget(resume=True);b.start();folder=RUN/'tooling_revisions/history_root_adapter_r2';copy=folder/'repair_r8_history.py';assert copy.exists() and sha(copy)==sha(Path(__file__).with_name('repair_r8_history_r2.py'))
assert not (folder/'initial_eligibility_index.json').exists();shutil.copyfile(__file__,folder/'orchestrator_retry.py')
failure=RUN/'development/history_qualification_wrapper_failure/attempt01';failure.mkdir(parents=True,exist_ok=False)
row=dict(kind='history_qualification_wrapper_failure',cell=None,state='FAILED',charged_seconds=2.0240953,measurement='Exact exec_command wall_time_seconds; wrapper exited1 before spawning a child',error='Existing history_qualification_correction/attempt01 was correctly refused; immutable worker snapshot retained and a new control directory will be used',no_owned_process_started=True,output=failure.relative_to(R).as_posix(),cleanup=dict(active_before_cleanup=0,active_after_cleanup=0,mechanism='No child spawned: uniqueness assertion fired before Owned construction'))
b.data['attempts'].append(row);dump(failure/'process.json',row);b.save()
left=120-sum(a.get('charged_seconds',0) for a in b.data['attempts'] if a['kind'].startswith('history_qualification'));assert left>=31
result=b.run('history_qualification_correction_r2',[sys.executable,'-X','utf8','-B',str(copy),'--worker'],RUN/'development/history_qualification_correction_r2/attempt01',left);assert result['state']=='PASS';b.save();print('HISTORY_R2_FINISHED',load(RUN/'historical_reuse/receipt.json'))
