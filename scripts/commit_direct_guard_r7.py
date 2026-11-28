"""Local code commit before formal execution; never pushes or stages old results."""
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
from capra.protocol_direct_guard_r7 import RUN,BASE,git,dump,utc
def main():
    from capra.protocol_direct_guard_r7 import load
    b=load(RUN/'budget_ledger.json');test=next(a for a in reversed(b['attempts']) if a['kind']=='tests' and a['state']=='PASS');art=ROOT/test['output']/'artifacts';receipt=load(art/'tests_receipt.json');diags=load(art/'diagnostics_index.json')
    report=ROOT/'docs/CAPRA_DIRECT_R7_IMPLEMENTATION_REPORT.md'
    report.write_bytes(('# CAPRA Direct R7 实现与有限验证\n\n'+str(receipt)+'\n\n固定8个历史状态均为放置级重建；未恢复完整Job或训练闭环。R107 A/B必须通过；C记录完整D_L真实表现而不要求最优。\n\n原D构造与新D_L的最小复制差异仅为试放后添加remaining-loss DP及Q比较器，排序、锁起点、allocator、完成性规则不变。独立审计保留原资源/费用/训练账本数学，并显式审核K/C及新DP。\n\n验证原始证据：`'+test['output']+'/artifacts/`，包含32个微状态穷举、8个完整诊断输入/候选/轨迹以及所属进程树清理。完整smoke=0，Job.step=0。\n\n正式性能结果另见CAPRA_DIRECT_R7_RESULTS.md；验证通过不表示性能胜出。\n').encode('utf8'))
    names=['docs/CAPRA_DIRECT_R7_IMPLEMENTATION_REPORT.md','src/capra/*r7.py','scripts/*r7.py','tests/test_direct_guard_r7.py','configs/protocol_direct_guard_r7.json','docs/CAPRA_DIRECT_R7_DESIGN.md']
    git('add','--',*names)
    changes=git('diff','--cached','--name-status',BASE).decode().splitlines();assert changes and all(x.startswith('A\t') for x in changes),'OLD_BASE_FILE_MODIFICATION_FORBIDDEN'
    if git('diff','--cached','--name-only'):git('commit','-q','-m','CAPRA Direct Guard R7: frozen evaluation adapters and preregistered pipeline')
    head=git('rev-parse','HEAD').decode().strip();dump(RUN/'code_commit_receipt.json',dict(status='PASS',actual_execution_head=head,algorithm_base_commit=BASE,utc=utc(),no_remote_push=True))
    print('R7_CODE_COMMIT',head)
if __name__=='__main__':main()
