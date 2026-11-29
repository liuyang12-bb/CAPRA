"""Persistent preparation/formal/task clocks; per-process Windows Job Object ownership."""
from pathlib import Path
import os,sys,time,ctypes
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
from capra.protocol_copack_eval_r9 import *
from scenario_control import Owned,env
def alive(pid):
    k=ctypes.WinDLL('kernel32',use_last_error=True);k.OpenProcess.argtypes=[ctypes.c_ulong,ctypes.c_int,ctypes.c_ulong];k.OpenProcess.restype=ctypes.c_void_p;k.CloseHandle.argtypes=[ctypes.c_void_p];k.GetExitCodeProcess.argtypes=[ctypes.c_void_p,ctypes.POINTER(ctypes.c_ulong)];h=k.OpenProcess(0x1000,False,pid)
    if not h:return False
    code=ctypes.c_ulong()
    try:return bool(k.GetExitCodeProcess(h,ctypes.byref(code))) and code.value==259
    finally:k.CloseHandle(h)
class Budget:
    def __init__(self):
        self.path=RUN/'budget_ledger.json';self.data=load(self.path) if self.path.exists() else dict(**load(RUN/'task_clock.json'),attempts=[],formal_start_monotonic=None,controller_pid=None)
        prior=self.data.get('controller_pid')
        if prior and prior!=os.getpid():assert not alive(prior),'R9_CONTROLLER_ALREADY_ALIVE'
        for a in self.data['attempts']:
            if a['state']=='RUNNING':a.update(state='UNCLOSED_UNVERIFIED',charged_seconds=a['hard_seconds'],reason='Prior unclosed command conservatively charged full cap; no implicit retry')
        self.data['controller_pid']=os.getpid();self.save()
    def task_left(self):return max(0.,remaining_to(self.data['task_deadline_monotonic'],self.data['task_deadline_epoch']))
    def prep_left(self):return max(0.,remaining_to(self.data['preparation_deadline_monotonic'],self.data['preparation_deadline_epoch']))
    def formal_left(self):return max(0.,remaining_to(self.data['formal_deadline_monotonic'],self.data['formal_deadline_epoch'])) if self.data['formal_start_monotonic'] is not None else 21600.
    def sim_left(self):return max(0.,min(self.formal_left()-1200,self.task_left()))
    def validation_used(self):return sum(a.get('charged_seconds',0) for a in self.data['attempts'] if a['kind'].startswith('validation'))
    def save(self):
        self.data.update(task_elapsed_seconds=time.monotonic()-self.data['task_start_monotonic'],task_remaining_seconds=self.task_left());dump(self.path,self.data)
    def start_formal(self):
        assert self.prep_left()>0 and self.validation_used()<=1200
        if self.data['formal_start_monotonic'] is None:
            now=time.monotonic();epoch=time.time();self.data.update(phase='FORMAL',formal_start_monotonic=now,formal_start_epoch=epoch,formal_start_utc=utc(),formal_deadline_monotonic=min(now+21600,self.data['task_deadline_monotonic']),formal_deadline_epoch=min(epoch+21600,self.data['task_deadline_epoch']),preparation_elapsed_seconds=now-self.data['task_start_monotonic'])
            self.save()
    def run(self,kind,cmd,control,seconds,cell=None,progress_path=None):
        control=Path(control);assert not control.exists(),'NO_OUTPUT_OVERWRITE';control.mkdir(parents=True);left=self.task_left()
        if self.data['formal_start_monotonic'] is None:left=min(left,self.prep_left())
        else:left=min(left,self.formal_left())
        if kind.startswith('validation'):left=min(left,1200-self.validation_used())
        seconds=min(seconds,left);assert seconds>=31,'INSUFFICIENT_CLEANUP_RESERVE';begin=time.monotonic();hard=begin+seconds;soft=hard-30
        row=dict(kind=kind,cell=cell,state='RUNNING',command=cmd,output=control.relative_to(ROOT).as_posix(),start_monotonic=begin,start_epoch=time.time(),start_utc=utc(),hard_seconds=seconds,soft_deadline_monotonic=soft,controller_pid=os.getpid());self.data['attempts'].append(row);self.save();print(json.dumps(dict(event='R9_COMMAND_START',kind=kind,cell=cell,cap=seconds,task_left=self.task_left(),formal_left=self.formal_left())),flush=True)
        worker=None;timeout=False;stop_requested=False;heartbeat=begin
        try:
            with (control/'stdout.log').open('w',encoding='utf8') as log:
                worker=Owned(cmd,log,env());row['pid']=worker.child.pid;self.save()
                try:
                    while worker.child.poll() is None:
                        now=time.monotonic()
                        if now>=soft and not stop_requested:dump(control/'cooperative_stop.json',dict(reason='COMMAND_DEADLINE',utc=utc()));stop_requested=True
                        if now>=hard:timeout=True;break
                        if now-heartbeat>=55:
                            progress=load(progress_path) if progress_path and Path(progress_path).exists() else {};matrix=load(RUN/'matrix_ledger.json')['cells'];snapshot=dict(event='R9_HEARTBEAT',kind=kind,cell=cell,complete_pass_count=sum(c['status']=='COMPLETE_PASS' for c in matrix),total_cells=24,command_wall=now-begin,formal_wall=now-self.data['formal_start_monotonic'] if self.data['formal_start_monotonic'] else None,formal_left=self.formal_left(),task_left=self.task_left(),progress=progress);dump(RUN/'controller_progress.json',snapshot);print(json.dumps(snapshot),flush=True);self.save();heartbeat=now
                        try:worker.child.wait(timeout=.2)
                        except __import__('subprocess').TimeoutExpired:pass
                    exit_code=worker.child.poll()
                finally:cleanup=worker.close()
            row.update(state='EXTERNAL_TIMEOUT' if timeout else ('PASS' if exit_code==0 else 'FAILED'),exit_code=exit_code,external_timeout=timeout,cooperative_stop_requested=stop_requested,cleanup=cleanup)
        except BaseException as e:row.update(state='FAILED',error=repr(e));raise
        finally:
            row.update(charged_seconds=time.monotonic()-begin,end_monotonic=time.monotonic(),end_epoch=time.time(),end_utc=utc());self.save();dump(control/'process.json',row)
        assert row['charged_seconds']<=seconds+.05,'COMMAND_AND_CLEANUP_HARD_LIMIT_EXCEEDED';print(json.dumps(dict(event='R9_COMMAND_END',kind=kind,cell=cell,state=row['state'],seconds=row['charged_seconds'],formal_left=self.formal_left())),flush=True);return row
