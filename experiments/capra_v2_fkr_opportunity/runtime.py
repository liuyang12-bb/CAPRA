"""Materialize and execute the immutable CAPRA v2 reference with a scoped accounting fix."""
import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
from zipfile import ZipFile

from run_static import BASE, ROOT, git

HERE = Path(__file__).resolve().parent
JOB = "third_party/sia/sia-simulator/job.py"
TRACES = ("saturn-2-supported80", "saturn-6-supported80")
METHODS = ("SIA-P", "CAPRA-Fixed", "CAPRA-FK", "CAPRA")
THREADS = dict(OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1", MKL_NUM_THREADS="1",
               NUMEXPR_NUM_THREADS="1", PYTHONHASHSEED="0", PYTHONDONTWRITEBYTECODE="1")


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f,"sha256").hexdigest() if hasattr(hashlib,"file_digest") else hashlib.sha256(f.read()).hexdigest()


def edit(path, replacements):
    src = path.read_bytes()
    sep = "\r\n" if b"\r\n" in src else "\n"
    for before,after in replacements:
        before,after = (s.replace("\n",sep).encode() for s in (before,after))
        assert src.count(before)==1,(path,before)
        src = src.replace(before,after,1)
    path.write_bytes(src)


def materialize(root):
    root.mkdir(parents=True,exist_ok=False)
    archive = git("archive","--format=zip",BASE,"src/capra","third_party/sia",
                  "configs/cluster.json","data","requirements_v2.lock.txt","tests")
    with ZipFile(io.BytesIO(archive)) as sealed:
        sealed.extractall(root)
    for name in ("public","cn","cm"):
        p = HERE/"static"/(name+".json")
        entry = json.loads((HERE/"static/provenance.json").read_bytes())[name]
        assert digest(p)==entry["sha256"]
        (root/"data"/p.name).write_bytes(p.read_bytes())
    original = root/JOB
    edit(original, [
        ("        if seconds > 0:\n            self.used_gpu_seconds += (seconds * sum(self.placement))\n", ""),
        ("                self.execution_time += seconds\n", "                self.execution_time += seconds\n                self.used_gpu_seconds += seconds * num_gpus\n"),
        ("                self.execution_time += delta\n", "                self.execution_time += delta\n                self.used_gpu_seconds += delta * num_gpus\n"),
    ])
    capra = root/"src/capra"
    edit(capra/"placement.py", [
        ("            if method=='CAPRA':\n                for label,fn in (('K',self.retained),('R',self.reordered)):",
         "            if method in ('CAPRA','CAPRA-FK'):\n                builders = [('K', self.retained)]\n                if method == 'CAPRA':\n                    builders.append(('R', self.reordered))\n                for label,fn in builders:"),
    ])
    edit(capra/"runner_v2.py", [
        ("neutral=False,max_jobs=None):","neutral=False,max_jobs=None,responses=None):"),
        ("output.is_relative_to(ROOT.resolve()) and not output.exists()","not output.exists()"),
        ("    response=Responses(ROOT/'data/responses.json',neutral=neutral)",
         "    responses=Path(responses).resolve() if responses else ROOT/'data/responses.json'\n    response=Responses(responses,neutral=neutral)"),
        ("responses_sha256=sha(ROOT/'data/responses.json')","responses=str(responses),responses_sha256=sha(responses)"),
        ("                    a=allocations.get(j.name)\n                    j.step(end-start)",
         "                    a=allocations.get(j.name)\n                    before_used=j.used_gpu_seconds; before_wasted=j.wasted_gpu_seconds\n                    j.step(end-start)"),
        ("                        segments=j.capra_segments,",
         "                        used_gpu_seconds=j.used_gpu_seconds-before_used, recovery_gpu_seconds=j.wasted_gpu_seconds-before_wasted,\n                        allocated_gpu_seconds=(end-start)*a.gpus if a else 0.0, segments=j.capra_segments,"),
        ("choices=['SIA-P','CAPRA-Fixed','CAPRA']","choices=['SIA-P','CAPRA-Fixed','CAPRA-FK','CAPRA']"),
        ("    a=p.parse_args();run(a.input,a.method,a.output,a.interval,a.max_rounds,a.wall_limit,a.neutral,a.max_jobs)",
         "    p.add_argument('--responses')\n    a=p.parse_args();run(a.input,a.method,a.output,a.interval,a.max_rounds,a.wall_limit,a.neutral,a.max_jobs,a.responses)"),
    ])
    edit(capra/"upstream.py", [
        ("            if p.drive.lower()=='d:':",
         "            if p.drive.lower()=='d:' and not p.is_relative_to(Path(sys.prefix).resolve()):"),
        ("    assert Path(sys.prefix).resolve()==(ROOT/'.venv').resolve(),('FOREIGN_ENV',sys.prefix)",
         "    assert Path(sys.prefix).resolve()==Path(__import__('os').environ['CAPRA_V2_EXPERIMENT_ENV']).resolve(),('FOREIGN_ENV',sys.prefix)"),
    ])
    edit(capra/"audit.py", [
        ("    assert sha(ROOT/'data/responses.json')==start['responses_sha256']",
         "    response_path=Path(start.get('responses', ROOT/'data/responses.json'))\n    assert sha(response_path)==start['responses_sha256']"),
        ("Responses(ROOT/'data/responses.json',start['neutral'])", "Responses(response_path,start['neutral'])"),
    ])
    edit(capra/"audit_v2.py", [
        ("Responses(ROOT/'data/responses.json',start['neutral'])",
         "Responses(Path(start.get('responses', ROOT/'data/responses.json')),start['neutral'])"),
        ("assert labels==(['P'] if start['method']=='SIA-P' else (['F'] if start['method']=='CAPRA-Fixed' else ['F','K','R']))",
         "assert labels=={'SIA-P':['P'],'CAPRA-Fixed':['F'],'CAPRA-FK':['F','K'],'CAPRA':['F','K','R']}[start['method']]"),
    ])
    edit(root/"tests/test_contracts.py", [
        ("(ROOT/'.venv').resolve())", "Path(__import__('os').environ['CAPRA_V2_EXPERIMENT_ENV']).resolve())"),
    ])


def environment(root):
    return dict(os.environ,**THREADS,PYTHONPATH=str(root/"src"),CAPRA_V2_EXPERIMENT_ENV=sys.prefix)


def child(root, command, **kwargs):
    return subprocess.run([sys.executable,"-X","utf8","-B",*command],cwd=root,
                          env=environment(root),**kwargs)


def make_receipt(root):
    from importlib.metadata import version
    return dict(base=BASE, python=sys.version, platform=platform.platform(),
                packages={k:version(k) for k in ("numpy","scipy","cvxpy","pandas","autograd","matplotlib")},
                threads=THREADS, runtime={p.relative_to(root).as_posix():digest(p)
                                          for p in sorted(root.rglob("*")) if p.is_file()},
                harness={p.name:digest(p) for p in sorted(HERE.glob("*.py"))},
                scenarios={p.name:digest(p) for p in sorted((HERE/"static").glob("S?.json"))})


def verify(root,receipt):
    current = make_receipt(root)
    assert current==receipt, "FROZEN_CODE_OR_CONFIG_CHANGED"


def get_cell(root, trace, method, profile, output):
    command = ["-m","capra.runner_v2","--input",str(root/"data"/(trace+".csv")),
               "--method",method,"--responses",str(root/"data"/(profile+".json")),
               "--output",str(output.resolve())]
    output.parent.mkdir(parents=True,exist_ok=True)
    with output.with_suffix(".log").open("xb") as log:
        try:
            process = child(root,command,stdout=log,stderr=subprocess.STDOUT,timeout=960)
            status = {"exit_code":process.returncode}
        except subprocess.TimeoutExpired:
            status = {"exit_code":None,"process_timeout":True}
    output.with_suffix(".process.json").write_text(json.dumps(status)+"\n",encoding="utf8")
    return status


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--root",type=Path,required=True)
    parser.add_argument("--prepare",action="store_true")
    parser.add_argument("--trace",choices=TRACES)
    parser.add_argument("--profile",choices=("public","cn","cm"),default="public")
    parser.add_argument("--method",choices=METHODS)
    parser.add_argument("--output",type=Path)
    args = parser.parse_args()
    root = args.root.resolve()
    if args.prepare:
        materialize(root)
    else:
        status = get_cell(root,args.trace,args.method,args.profile,args.output)
        print(json.dumps(status))
        sys.exit(status["exit_code"] or int(status.get("process_timeout",False)))
