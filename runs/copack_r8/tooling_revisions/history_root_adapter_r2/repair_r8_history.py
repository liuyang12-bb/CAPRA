"""R8 qualification-only correction; execute after the fixed controller finishes."""
from pathlib import Path,PureWindowsPath
import sys,time,json,csv,shutil,traceback
R=Path(__file__).resolve().parents[4] if Path(__file__).parent.name=='history_root_adapter_r2' else Path('D:/科研启航/CAPRA-copack-r8');sys.path[:0]=[str(R/'src'),str(R/'scripts')]
from capra.protocol_copack_r8 import *
from capra.audit_direct_eval_r6 import audit_records,write_table
from budget_copack_r8 import Budget
def worker():
    began=time.monotonic();oldindex=load(RUN/'historical_reuse/eligibility_index.json');saved=RUN/'tooling_revisions/history_root_adapter_r2';assert not (saved/'initial_eligibility_index.json').exists();dump(saved/'initial_eligibility_index.json',oldindex);m=load(R/'configs/experiment_manifest_copack_r8.json');index=[]
    dump(saved/'initial_qualification_receipt.json',load(RUN/'historical_reuse/receipt.json'));hm=load(R/'configs/experiment_manifest_pressure_r4.json');hmhash=sha(R/'configs/experiment_manifest_pressure_r4.json');assert sha(R/hm['source_snapshot'])==hm['source_snapshot_sha256']
    for p,h in hm['files_sha256'].items():
        if p.startswith(('src/capra/','third_party/sia/')):assert sha(R/p)==h,('R4_EXECUTION_BYTES_CHANGED',p)
    for original in oldindex:
        if original['method']=='CAPRA-Direct-G':index.append(original);continue
        q=dict(original);scenario=q['scenario'];method=q['method'];d=R/q['source_directory'];dst=RUN/'historical_reuse'/scenario/method;dump(saved/scenario/method/'initial_eligibility.json',original)
        try:
            assert original['state']=='INCOMPATIBLE' and original['reason']=="KeyError('median_jct')"
            start=load(d/'start.json');prior=load(R/'runs/direct_guard_r7/historical_reuse'/scenario/method/'reuse_eligibility.json');assert prior['state']=='ELIGIBLE';assert start['manifest_sha256']==hmhash and start['source_snapshot_sha256']==hm['source_snapshot_sha256']
            for name,h in prior['source_files_sha256'].items():assert sha(d/name)==h
            spec=next(c for c in m['cells'] if c['scenario']==scenario)
            for kind,key in (('workload','workload'),('cluster','cluster'),('responses','responses')):assert start['inputs'][kind]['relative']==spec[key] and start['inputs'][kind]['sha256']==INPUTS[spec[key]]
            # R4 did not record ROOT; infer the root from recorded prefix, then check
            # executable and all same-drive modules directly, without changing start.
            info=start['import_audit'];prefix=PureWindowsPath(info['prefix']);root=prefix.parent;assert prefix.name=='.venv';assert PureWindowsPath(info['executable'])==prefix/'Scripts/python.exe'
            for name in info['module_files'].values():
                path=PureWindowsPath(name)
                if path.drive.lower()==root.drive.lower():assert path.is_relative_to(root),('FOREIGN_RECORDED_IMPORT',name)
            proc=load(d/'process.json');assert proc['exit_code']==0 and not proc['external_timeout'] and proc['cleanup']['active_after_cleanup']==0
            s,j,n,ch=audit_records(d,historical=True);stored=load(d/'summary.json');assert s['audit_status']=='PASS' and s['execution_status']=='COMPLETE' and s['completed_count']==s['arrived_count']==80
            for key in ('mean_jct','p95_jct','p99_jct','makespan'):assert abs(s[key]-stored[key])<1e-7
            assert abs(s['median_jct']-stored['p50_jct'])<1e-7
            for name in ('waiting','training','recovery'):assert abs(s['total_'+name]-80*stored['mean_'+name])<1e-7
            prior_metrics=load(R/'runs/direct_guard_r7/historical_reuse'/scenario/method/'recomputed_summary.json')
            for key in ('mean_jct','median_jct','p95_jct','p99_jct','makespan','total_waiting','total_training','total_recovery'):assert abs(s[key]-prior_metrics[key])<1e-7
            s['result_origin']='REUSED_R4';dump(dst/'recomputed_summary.json',s);dump(dst/'independent_audit.json',ch);write_table(dst/'per_job_recomputed.csv',j,list(j[0]))
            q.pop('traceback',None);q.update(state='ELIGIBLE',reason='Read-only R4 raw resource/transition/recovery/rho-once/JCT replay passed; legacy ROOT omission handled by checking recorded prefix, executable and same-drive module ownership, no raw log edited',source_execution_head=start['base_commit'],source_files_sha256={p.name:sha(p) for p in d.iterdir() if p.is_file()},source_input_hashes={k:v['sha256'] for k,v in start['inputs'].items()},source_config_sha256=hmhash,source_fingerprint=hm['source_snapshot_sha256'],source_fingerprint_kind='SOURCE_SNAPSHOT_SHA256',source_snapshot=hm['source_snapshot'],source_snapshot_sha256=hm['source_snapshot_sha256'],source_code_hash_map_sha256=digest(hm['files_sha256']),prior_eligibility_sha256=sha(R/'runs/direct_guard_r7/historical_reuse'/scenario/method/'reuse_eligibility.json'),independent_audit_sha256=sha(dst/'independent_audit.json'),legacy_import_root=str(root),import_root_derived_from_recorded_prefix=True,qualification_revision='HISTORY_ROOT_ADAPTER_R2',source_version=start['version'])
        except Exception as e:q.update(state='INCOMPATIBLE',reason=repr(e),traceback=traceback.format_exc())
        dump(dst/'reuse_eligibility.json',q);index.append(q);print(json.dumps({k:q[k] for k in ('scenario','method','state','reason')}),flush=True)
    dump(RUN/'historical_reuse/eligibility_index.json',index);dump(saved/'qualification_revision_receipt.json',dict(status='PASS' if sum(q['state']=='ELIGIBLE' for q in index)==16 else 'PARTIAL',eligible=sum(q['state']=='ELIGIBLE' for q in index),original_eligibility_preserved=True,raw_unchanged=True,no_algorithm_or_training_calls=True,wall_seconds=time.monotonic()-began));dump(RUN/'historical_reuse/receipt.json',dict(status='FINISHED_WITH_METADATA_ADAPTER_R2',eligible=sum(q['state']=='ELIGIBLE' for q in index),expected=16,initial_qualification_receipt=(saved/'initial_qualification_receipt.json').relative_to(R).as_posix(),correction_receipt=(saved/'qualification_revision_receipt.json').relative_to(R).as_posix(),cumulative_command_timing='budget_ledger.json: history_qualification + history_qualification_correction, <=120s',no_old_writes=True,no_historical_runs=True,no_GL_replay=True));return 0
def main():
    b=Budget(resume=True);b.start();assert not any(a['state']=='RUNNING' for a in b.data['attempts']);left=120.-sum(a.get('charged_seconds',0) for a in b.data['attempts'] if a['kind'].startswith('history_qualification'));assert left>=31
    m=load(R/'configs/experiment_manifest_copack_r8.json')
    for p,h in m['source_files_sha256'].items():assert sha(R/p)==h
    folder=RUN/'tooling_revisions/history_root_adapter_r2';folder.mkdir(parents=True,exist_ok=True);copy=folder/'repair_r8_history.py';assert not copy.exists();shutil.copyfile(__file__,copy)
    dump(folder/'source_revision.json',dict(scope='HISTORY_METADATA_ADAPTER_ONLY',reason='Preserve R1 partial receipt; R4 legacy summary uses p50_jct and mean_waiting/training/recovery rather than later median/total fields; compare exact equivalent legacy metrics and prior R7 full raw-derived metrics',source_sha256=sha(copy),parent_manifest_sha256=sha(R/'configs/experiment_manifest_copack_r8.json'),all_frozen_files_unchanged=True,execution_unchanged=True))
    result=b.run('history_qualification_correction',[sys.executable,'-X','utf8','-B',str(copy),'--worker'],RUN/'development/history_qualification_correction/attempt01',left)
    assert result['state']=='PASS';b.save();print('HISTORY_CORRECTION_COMPLETED',left)
if __name__=='__main__':raise SystemExit(worker() if '--worker' in sys.argv else main())
