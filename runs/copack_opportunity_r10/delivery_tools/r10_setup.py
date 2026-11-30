from pathlib import Path
import os,sys,json,time,subprocess,hashlib,shutil
HERE=Path(__file__).resolve().parent;OLD=Path('D:/科研启航/CAPRA-copack-evaluation-r9');R=Path('D:/科研启航/CAPRA-copack-opportunity-r10');BASE='ca5436c51dd1d4386a780655b46c47ba0ed03f70';BRANCH='capra/copack-opportunity-r10'
ENV={k:v for k,v in os.environ.items() if k!='GIT_CONFIG_COUNT' and not k.startswith(('GIT_CONFIG_KEY_','GIT_CONFIG_VALUE_'))};ENV['GIT_TERMINAL_PROMPT']='0'
def git(root,*args):
 p=subprocess.run(['git','-C',str(root),*args],env=ENV,capture_output=True,timeout=180);assert p.returncode==0,(args,p.stderr.decode('utf8',errors='replace'));return p.stdout
def dump(p,x):p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(x,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
origin=git(OLD,'remote','get-url','origin').decode().strip();assert origin.rstrip('/').removesuffix('.git')=='https://github.com/liuyang12-bb/CAPRA'
refs={q.split()[1]:q.split()[0] for q in git(OLD,'ls-remote','--heads','--tags','origin').decode().splitlines()};dump(HERE/'r10_old_remote_refs_initial.json',refs);print('R10_FETCH_START',flush=True);git(OLD,'fetch','origin');print('R10_FETCH_COMPLETE',flush=True)
for commit in (BASE,'513f17245cb94c1a1c7cf7cdda264588606a2f51','f283858fb775bf836b3383870c4f6d712f537451','06e9a174249d57f93fbf61891a14dbf1e14ba963'):
 assert git(OLD,'cat-file','-t',commit).strip()==b'commit';git(OLD,'merge-base','--is-ancestor',commit,BASE)
assert not R.exists(),'R10_TARGET_ALREADY_EXISTS_INSPECT_FIRST';existing=git(OLD,'for-each-ref','--format=%(refname)','refs/heads/'+BRANCH).decode().strip();assert not existing,'R10_BRANCH_ALREADY_EXISTS_INSPECT_FIRST';localrefs={q.split()[0]:q.split()[1] for q in git(OLD,'for-each-ref','--format=%(refname) %(objectname)','refs/heads','refs/tags').decode().splitlines()}
git(OLD,'worktree','add','-b',BRANCH,str(R),BASE);assert git(R,'rev-parse','HEAD').decode().strip()==BASE and not git(R,'status','--porcelain');run=R/'runs/copack_opportunity_r10';run.mkdir();clock=json.loads((HERE/'r10_task_clock_initial.json').read_text('utf8'));dump(run/'task_clock.json',clock);dump(run/'old_remote_refs.json',refs);dump(run/'old_local_refs.json',localrefs)
tracked=git(R,'ls-tree','-rz','--full-tree',BASE).split(b'\0');objects={}
for line in tracked:
 if not line:continue
 meta,name=line.split(b'\t',1);mode,typ,oid=meta.decode().split();objects[name.decode('utf8')]=dict(mode=mode,type=typ,oid=oid)
protected={p:hashlib.sha256((R/p).read_bytes()).hexdigest() for p,v in objects.items() if v['type']=='blob'};dump(run/'protected_baseline_sha256.json',protected);dump(run/'baseline_git_objects.json',objects)
shutil.copyfile('C:/Users/88534/.codex/attachments/48d6fad1-28bc-490e-8676-de21b474742f/已粘贴的文本.txt',run/'USER_TASK_R10.txt');dump(run/'setup.json',dict(origin=origin,branch=BRANCH,baseline=BASE,root=str(R),protected_files=len(protected),python='D:/科研启航/CAPRA-copack-evaluation-r9/.venv/Scripts/python.exe',environment_policy='Existing locked R9 interpreter used read-only; every R10 process inserts R10/src first and import origins are checked; no environment mutation.',old_worktree_status_preserved=git(OLD,'status','--porcelain').decode(),utc_epoch=time.time()))
print(json.dumps(dict(status='READY',root=str(R),branch=BRANCH,baseline=BASE,protected_files=len(protected),old_remote_refs=len(refs),preparation_elapsed=(time.monotonic()-clock['task_start_monotonic']))),flush=True)
