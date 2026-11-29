"""Commit new local R8 code once; no remote operation."""
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
from capra.protocol_copack_r8 import *
def main():
    b=load(RUN/'budget_ledger.json');test=next(a for a in reversed(b['attempts']) if a['kind']=='tests' and a['state']=='PASS');receipt=load(ROOT/test['output']/'artifacts/tests_receipt.json');assert receipt['status']=='PASS'
    git('add','--','src/capra/*r8.py','scripts/*r8.py','tests/*r8.py','configs/protocol_copack_r8.json','docs/CAPRA_COPACK_R8_DESIGN.md')
    changes=git('diff','--cached','--name-status',BASE).decode().splitlines();assert changes and all(x.startswith('A\t') for x in changes),'OLD_FILE_CHANGE_FORBIDDEN'
    git('commit','-q','-m','CAPRA-CoPack R8: bounded complete grouping with profile and shape controls')
    head=git('rev-parse','HEAD').decode().strip();dump(RUN/'code_commit_receipt.json',dict(status='PASS',actual_execution_head=head,algorithm_base_commit=BASE,validation_output=test['output'],no_remote_push=True,utc=utc()));print('R8_CODE_COMMIT',head)
if __name__=='__main__':main()
