from pathlib import Path
import sys,json
R=Path('D:/科研启航/CAPRA-copack-opportunity-r10');sys.path[:0]=[str(R/'src'),str(R/'scripts')]
from capra.r10.common import *
from capra.r10.control import Budget
assert load(RUN/'preflight/preflight.json')['contracts_pass'];b=Budget();v=b.run('phase01_mechanism',[sys.executable,'-X','utf8','-B','scripts/mechanism_copack_opportunity_r10.py'],RUN/'control/mechanism/attempt01',600);print(json.dumps({'mechanism_process':v['state']}));print((RUN/'control/mechanism/attempt01/stdout.log').read_text('utf8')[-5000:])
