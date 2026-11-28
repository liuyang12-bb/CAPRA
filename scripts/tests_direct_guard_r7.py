from pathlib import Path
import sys,time,unittest,os,json
ROOT=Path(__file__).resolve().parents[1];sys.path[:0]=[str(ROOT/'tests'),str(ROOT/'scripts')]
for folder in ('src/capra','scripts','tests'):
    for path in (ROOT/folder).glob('*r7.py'):compile(path.read_text(encoding='utf8'),str(path),'exec')
import test_direct_guard_r7
began=time.perf_counter();result=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromModule(test_direct_guard_r7));out=Path(os.environ['R7_VALIDATION_ARTIFACTS']);out.mkdir(parents=True,exist_ok=True)
(out/'tests_receipt.json').write_text(json.dumps(dict(status='PASS' if result.wasSuccessful() else 'FAILED',groups=result.testsRun,failures=len(result.failures),errors=len(result.errors),wall_seconds=time.perf_counter()-began,new_closed_loop_smokes=0,training_steps=0,fixed_placement_diagnostics=8,cost_DP_microstates=32),indent=2),encoding='utf8');raise SystemExit(0 if result.wasSuccessful() else 1)
