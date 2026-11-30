from pathlib import Path
import sys,json
R=Path('D:/科研启航/CAPRA-copack-opportunity-r10');sys.path[:0]=[str(R/'src'),str(R/'scripts')]
from capra.r10.common import *
from capra.r10.control import Budget
b=Budget();r=b.run('prepare_inputs',[sys.executable,'-X','utf8','-B','scripts/prepare_copack_opportunity_r10.py'],RUN/'control/preparation_inputs/attempt01',300);assert r['state']=='PASS';r=b.run('phase01_preflight',[sys.executable,'-X','utf8','-B','scripts/preflight_copack_opportunity_r10.py'],RUN/'control/preflight/attempt01',600);print('PREFLIGHT_PROCESS',r['state']);print((RUN/'preflight/preflight.json').read_text('utf8')[-1500:] if (RUN/'preflight/preflight.json').exists() else (RUN/'control/preflight/attempt01/stdout.log').read_text('utf8')[-6000:])
