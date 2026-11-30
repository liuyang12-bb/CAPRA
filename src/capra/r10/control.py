"""Persistent original deadlines and owned Windows process trees; serial commands."""
from .common import *
import sys,ctypes,subprocess
sys.path.insert(0,str(ROOT/'scripts'))
from scenario_control import Owned,env
def live(pid):
    k=ctypes.WinDLL('kernel32',use_last_error=True);k.OpenProcess.argtypes=[ctypes.c_ulong,ctypes.c_int,ctypes.c_ulong];k.OpenProcess.restype=ctypes.c_void_p;k.CloseHandle.argtypes=[ctypes.c_void_p];k.GetExitCodeProcess.argtypes=[ctypes.c_void_p,ctypes.POINTER(ctypes.c_ulong)];h=k.OpenProcess(0x1000,False,pid)
    if not h:return False
    v=ctypes.c_ulong()
    try:return bool(k.GetExitCodeProcess(h,ctypes.byref(v))) and v.value==259
    finally:k.CloseHandle(h)
def tail_progress(p):
    if not p.exists():return {}
    with p.open('rb') as f:f.seek(0,2);n=f.tell();f.seek(max(0,n-131072));data=f.read()
    for line in reversed(data.split(b'\n')[:-1]):
        try:q=json.loads(line)
        except (ValueError,UnicodeDecodeError):continue
        if isinstance(q,dict) and 'round' in q and 'completed' in q:return q
    return {}
class Budget:
    def __init__(self):
        self.path=RUN/'budget_ledger.json';self.data=load(self.path) if self.path.exists() else dict(**load(RUN/'task_clock.json'),attempts=[],phase01_start_monotonic=None,formal_start_monotonic=None)
        old=self.data.get('controller_pid');assert not old or old==os.getpid() or not live(old),'R10_CONTROLLER_ALREADY_ALIVE'
        assert not any(a['state']=='RUNNING' for a in self.data['attempts']),'UNCLOSED_ATTEMPT_REQUIRES_EXPLICIT_ACCOUNTING';self.data['controller_pid']=os.getpid();self.save()
    def left(self,kind):return min(self.data[kind+'_deadline_monotonic']-time.monotonic(),self.data[kind+'_deadline_epoch']-time.time())
    def phase01(self):
        if self.data['phase01_start_monotonic'] is None:self.data.update(phase01_start_monotonic=time.monotonic(),phase01_start_epoch=time.time(),phase01_deadline_monotonic=min(time.monotonic()+2700,self.data['task_deadline_monotonic']),phase01_deadline_epoch=min(time.time()+2700,self.data['task_deadline_epoch']));self.save()
    def formal(self):
        if self.data['formal_start_monotonic'] is None:
            assert self.left('preparation')>0
            n=time.monotonic();e=time.time();self.data.update(formal_start_monotonic=n,formal_start_epoch=e,formal_deadline_monotonic=min(n+28800,self.data['task_deadline_monotonic']),formal_deadline_epoch=min(e+28800,self.data['task_deadline_epoch']),preparation_elapsed_seconds=n-self.data['task_start_monotonic']);self.save()
    def simulation_left(self):return min(self.left('formal')-1200,self.left('task'))
    def save(self):self.data['task_elapsed_seconds']=time.monotonic()-self.data['task_start_monotonic'];dump(self.path,self.data)
    def run(self,kind,cmd,folder,cap,cell=None):
        assert self.left('task')>31
        if kind.startswith('phase01'):self.phase01();cap=min(cap,self.left('phase01'))
        if self.data['formal_start_monotonic'] is not None:cap=min(cap,self.left('formal'))
        else:cap=min(cap,self.left('preparation'))
        cap=min(cap,self.left('task'));assert cap>31;folder=Path(folder);assert not folder.exists(),'NO_ATTEMPT_OVERWRITE';folder.mkdir(parents=True);begin=time.monotonic();hard=begin+cap;soft=hard-30;row=dict(kind=kind,cell=cell,state='RUNNING',command=cmd,output=folder.relative_to(ROOT).as_posix(),start_monotonic=begin,start_epoch=time.time(),start_utc=utc(),hard_seconds=cap);self.data['attempts'].append(row);self.save();print(json.dumps(dict(event='R10_COMMAND_START',kind=kind,cell=cell,cap=cap,task_left=self.left('task'))),flush=True);timed=False;worker=None
        try:
            with (folder/'stdout.log').open('w',encoding='utf8') as log:
                worker=Owned(cmd,log,env());row['pid']=worker.child.pid;self.save();beat=begin
                try:
                    while worker.child.poll() is None:
                        n=time.monotonic()
                        if n>=soft and not (folder/'cooperative_stop.json').exists():dump(folder/'cooperative_stop.json',dict(reason='COMMAND_DEADLINE',utc=utc()))
                        if n>=hard:timed=True;break
                        if n-beat>=55:
                            matrix=load(RUN/'matrix_ledger.json')['cells'] if (RUN/'matrix_ledger.json').exists() else [];q=dict(event='R10_HEARTBEAT',kind=kind,cell=cell,complete_pass=sum(c['status']=='COMPLETE_PASS' for c in matrix),total=42,command_wall=n-begin,formal_wall=n-self.data['formal_start_monotonic'] if self.data['formal_start_monotonic'] is not None else None,formal_left=self.left('formal') if self.data['formal_start_monotonic'] is not None else None,task_left=self.left('task'),progress=tail_progress(folder/'stdout.log'));print(json.dumps(q),flush=True);dump(RUN/'controller_progress.json',q);self.save();beat=n
                        try:worker.child.wait(timeout=.2)
                        except subprocess.TimeoutExpired:pass
                    code=worker.child.poll()
                finally:row['cleanup']=worker.close()
            row.update(state='EXTERNAL_TIMEOUT' if timed else 'PASS' if code==0 else 'FAILED',exit_code=code,external_timeout=timed)
        except BaseException as e:row.update(state='FAILED',error=repr(e));raise
        finally:row.update(charged_seconds=time.monotonic()-begin,end_monotonic=time.monotonic(),end_epoch=time.time(),end_utc=utc());self.save();dump(folder/'process.json',row)
        assert row['charged_seconds']<=cap+.1 and row['cleanup']['active_after_cleanup']==0;print(json.dumps(dict(event='R10_COMMAND_END',kind=kind,cell=cell,state=row['state'],seconds=row['charged_seconds'])),flush=True);return row
