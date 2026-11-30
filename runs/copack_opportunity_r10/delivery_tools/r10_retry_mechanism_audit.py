from pathlib import Path
import sys,json,shutil,zipfile
R=Path('D:/科研启航/CAPRA-copack-opportunity-r10');HERE=Path(__file__).resolve().parent;sys.path[:0]=[str(R/'src'),str(R/'scripts')]
from capra.r10.common import *
from capra.r10.control import Budget
with zipfile.ZipFile(RUN/'control/mechanism_audit/attempt01_source.zip','w',zipfile.ZIP_DEFLATED) as z:z.write(ROOT/'src/capra/r10/audit.py','src/capra/r10/audit.py')
hashes={p.relative_to(ROOT).as_posix():sha(p) for p in (RUN/'mechanism').rglob('*') if p.is_file()};shutil.copyfile(HERE/'r10_src/src/capra/r10/audit.py',ROOT/'src/capra/r10/audit.py');dump(RUN/'control/mechanism_audit/correction.json',dict(reason='Pure inherited G/proxy audit expects lock_remaining; raw mechanism uses remaining. Add explicit metadata alias in audit view only; no scoring/resources/assertions changed.',same_raw_sha256=hashes,no_mechanism_rerun=True));b=Budget();v=b.run('phase01_mechanism_audit',[sys.executable,'-X','utf8','-B','scripts/audit_copack_opportunity_r10.py','--mechanism'],RUN/'control/mechanism_audit/attempt02',180);print('MECHANISM_AUDIT',v['state']);print((RUN/'control/mechanism_audit/attempt02/stdout.log').read_text('utf8')[-6500:])
