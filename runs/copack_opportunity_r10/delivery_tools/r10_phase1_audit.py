from pathlib import Path
import sys,json
R=Path('D:/科研启航/CAPRA-copack-opportunity-r10');sys.path[:0]=[str(R/'src'),str(R/'scripts')]
from capra.r10.common import *
from capra.r10.control import Budget
b=Budget();a=b.run('phase01_mechanism_audit',[sys.executable,'-X','utf8','-B','scripts/audit_copack_opportunity_r10.py','--mechanism'],RUN/'control/mechanism_audit/attempt01',180);print('MECHANISM_AUDIT',a['state']);print((RUN/'control/mechanism_audit/attempt01/stdout.log').read_text('utf8')[-6500:])
