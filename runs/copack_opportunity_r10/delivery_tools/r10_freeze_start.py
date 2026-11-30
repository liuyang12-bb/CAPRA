from pathlib import Path
import sys,ast,shutil,subprocess
R=Path('D:/科研启航/CAPRA-copack-opportunity-r10');HERE=Path(__file__).resolve().parent;sys.path[:0]=[str(R/'src'),str(R/'scripts')]
from capra.r10.common import *
from capra.r10.control import Budget
began=time.monotonic();b=Budget();assert load(RUN/'validation/validation_gate.json')['status']=='PASS' and load(RUN/'mechanism/independent_audit.json')['status']=='PASS';assert all(not c['attempts'] for c in load(RUN/'matrix_ledger.json')['cells'])
checked=[]
for p in list((ROOT/'src/capra/r10').glob('*.py'))+list((ROOT/'scripts').glob('*r10.py')):ast.parse(p.read_text('utf8'),filename=str(p));checked.append(p.relative_to(ROOT).as_posix())
dump(RUN/'validation/syntax_gate.json',dict(status='PASS',files=checked,no_execution=True));own=RUN/'delivery_tools';own.mkdir(exist_ok=True)
for name in ('r10_setup.py','r10_environment.py','r10_phase0.py','r10_preflight_retry.py','r10_phase1_run.py','r10_phase1_audit.py','r10_retry_mechanism_audit.py','r10_validate.py','r10_validate_continue.py','r10_freeze_start.py'):
    if (HERE/name).exists():shutil.copyfile(HERE/name,own/name)
for p,h in load(RUN/'protected_baseline_sha256.json').items():assert sha(ROOT/p)==h
git('add','--','src/capra/r10','scripts/*r10.py','configs/copack_opportunity_r10','configs/protocol_copack_opportunity_r10.json','data/copack_opportunity_r10','docs/CAPRA_COPACK_R10*.md','runs/copack_opportunity_r10');changes=git('diff','--cached','--name-status',BASE).decode().splitlines();assert changes and all(q.startswith('A\t') for q in changes),'OLD_BASELINE_EDIT';git('-c','core.whitespace=blank-at-eol,blank-at-eof,space-before-tab,cr-at-eol','diff','--check',BASE,'--','src/capra/r10','scripts/*r10.py','docs/CAPRA_COPACK_R10*.md','configs/copack_opportunity_r10','configs/protocol_copack_opportunity_r10.json');git('commit','-q','-m','CAPRA CoPack R10: frozen opportunity protocol, mechanism oracle, independent audit and42-cell tools');head=git('rev-parse','HEAD').decode().strip();print('R10_EXECUTION_CODE_COMMIT',head,flush=True)
import freeze_copack_opportunity_r10
freeze_copack_opportunity_r10.main();b.data['phase01_end_monotonic']=time.monotonic();b.data['phase01_elapsed_seconds']=time.monotonic()-b.data['phase01_start_monotonic'];b.data['controller_pid']=None;b.save();print('R10_STARTING_FROZEN42_CELL_CONTROLLER',flush=True);result=subprocess.run([sys.executable,'-X','utf8','-B','scripts/run_copack_opportunity_r10.py','--manifest','configs/experiment_manifest_copack_opportunity_r10.json'],cwd=ROOT);raise SystemExit(result.returncode)
