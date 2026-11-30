"""Supplement owned Job Object cleanup receipts with a final read-only OS inventory."""
from pathlib import Path
import json,subprocess,time,shutil
R=Path('D:/科研启航/CAPRA-copack-opportunity-r10');RUN=R/'runs/copack_opportunity_r10'
b=json.loads((RUN/'budget_ledger.json').read_text('utf8'))
assert not any(q['state']=='RUNNING' for q in b['attempts'])
assert all(q['cleanup']['active_after_cleanup']==0 for q in b['attempts'])
script="Get-CimInstance Win32_Process | Where-Object { $_.Name -match '^(python|pythonw|highs|scip|gurobi).*\\.exe$' } | Select-Object ProcessId,ParentProcessId,Name,CommandLine | ConvertTo-Json -Depth 4 -Compress"
p=subprocess.run(['powershell','-NoProfile','-Command',script],capture_output=True,encoding='utf8',errors='replace',timeout=30);assert p.returncode==0,p.stderr
allrows=json.loads(p.stdout) if p.stdout.strip() else [];allrows=allrows if isinstance(allrows,list) else [allrows]
markers=[str(R).lower().replace('\\','/'),'simulate_copack_opportunity_r10.py','run_copack_opportunity_r10.py','audit_copack_opportunity_r10.py','analyze_copack_opportunity_r10.py','verify_copack_opportunity_r10.py']
active=[q for q in allrows if any(s in (q.get('CommandLine') or '').lower().replace('\\','/') for s in markers)]
assert not active,('R10_RELATED_PROCESS_OBSERVED_NO_PID_KILL',active)
receipt=dict(status='PASS',observed_epoch=time.time(),r10_related_python_solver_processes=active,all_closed_owned_job_object_trees_active_zero=True,closed_owned_attempts=len(b['attempts']),note='Owned Job Object active-after-cleanup receipts are authoritative tree cleanup evidence. CIM is supplemental command-line inventory, not PID-based ownership inference. No process was killed by this check.')
(RUN/'process_inventory_final.json').write_text(json.dumps(receipt,ensure_ascii=False,indent=2)+'\n',encoding='utf8');own=RUN/'delivery_tools';own.mkdir(exist_ok=True);shutil.copyfile(__file__,own/Path(__file__).name);print(json.dumps(receipt),flush=True)
