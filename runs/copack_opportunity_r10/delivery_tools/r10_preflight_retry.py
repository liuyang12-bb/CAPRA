from pathlib import Path
import sys,zipfile,json,shutil
R=Path('D:/科研启航/CAPRA-copack-opportunity-r10');sys.path[:0]=[str(R/'src'),str(R/'scripts')]
from capra.r10.common import *
from capra.r10.control import Budget
archive=RUN/'preflight/attempt01_source.zip'
with zipfile.ZipFile(archive,'w',zipfile.ZIP_DEFLATED) as z:
    for name in ('src/capra/r10/preflight.py','scripts/preflight_copack_opportunity_r10.py'):z.write(ROOT/name,name)
for p in (Path(__file__).resolve().parent/'r10_src').rglob('*'):
    if p.is_file():target=R/p.relative_to(Path(__file__).resolve().parent/'r10_src');assert target.relative_to(R).as_posix() not in load(RUN/'protected_baseline_sha256.json');target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(p,target)
dump(RUN/'preflight/attempt01_correction.json',dict(cause='Preflight assertion compared three-decimal prompt witness against full interpolation with overly strict1e-6. Original20.83 RAM-axis value yields3.3250539956803458, which rounds to3.325.',change='Compare at stated three decimal precision, preserve full values/differences; no profile, allocator, algorithm, input change.',before_any_dryrun_or_training=True,failed_source_sha256=sha(archive)))
b=Budget();res=b.run('phase01_preflight',[sys.executable,'-X','utf8','-B','scripts/preflight_copack_opportunity_r10.py','--attempt','2'],RUN/'control/preflight/attempt02',600);print('PREFLIGHT_PROCESS',res['state']);print((RUN/'control/preflight/attempt02/stdout.log').read_text('utf8')[-7000:])
