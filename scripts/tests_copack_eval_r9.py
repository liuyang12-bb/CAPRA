from pathlib import Path
import sys,time,os,unittest,argparse
ROOT=Path(__file__).resolve().parents[1];sys.path[:0]=[str(ROOT/'src'),str(ROOT/'tests')]
from capra.protocol_copack_eval_r9 import dump
for d in ('src/capra','scripts','tests'):
    for p in (ROOT/d).glob('*r9.py'):compile(p.read_text('utf8'),str(p),'exec')
import test_copack_eval_r9
p=argparse.ArgumentParser();p.add_argument('--only');a=p.parse_args();suite=unittest.defaultTestLoader.loadTestsFromNames(['test_copack_eval_r9.R9Tests.'+a.only]) if a.only else unittest.defaultTestLoader.loadTestsFromModule(test_copack_eval_r9)
start=time.perf_counter();result=unittest.TextTestRunner(verbosity=2).run(suite);dump(Path(os.environ['R9_VALIDATION_ARTIFACTS'])/'tests_receipt.json',dict(status='PASS' if result.wasSuccessful() else 'FAIL',groups=result.testsRun,only=a.only,failures=len(result.failures),errors=len(result.errors),wall_seconds=time.perf_counter()-start,new_smokes_in_this_command=0,old_log_replays=0 if a.only else 1));raise SystemExit(0 if result.wasSuccessful() else 1)
