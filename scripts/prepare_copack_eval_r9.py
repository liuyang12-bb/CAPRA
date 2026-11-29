"""Generate from fixed Git blobs; original values and job identity are untouched."""
from pathlib import Path
import sys,io,csv,json,hashlib,argparse
from decimal import Decimal
from collections import Counter
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
from capra.protocol_copack_eval_r9 import *
def main():
    ap=argparse.ArgumentParser();ap.add_argument('--check',action='store_true');args=ap.parse_args();DATA.mkdir(parents=True,exist_ok=True);receipts=[]
    for key,s in SOURCES.items():
        raw=git('show',BASE+':'+s['source']);assert hashlib.sha256(raw).hexdigest()==s['source_sha256'];source=list(csv.DictReader(io.StringIO(raw.decode('utf8'),newline='')));assert len(source)==s['source_rows'];valid=[];rejected=[];names=set()
        for i,r in enumerate(source):
            assert set(r)=={'name','time','application','num_replicas','batch_size'};assert r['name'] and r['name'] not in names;names.add(r['name']);assert Decimal(r['time']).is_finite() and Decimal(r['time'])>=0;g=Decimal(r['num_replicas']);b=Decimal(r['batch_size']);assert g==int(g) and b==int(b) and b>0
            reasons=[]
            if r['application'] not in ('cifar10','imagenet','bert','deepspeech2'):reasons.append('APPLICATION_OUTSIDE_DECLARED_FOUR')
            if not 1<=g<=8:reasons.append('REQUEST_GPU_OUTSIDE_1_8')
            if reasons:rejected.append(dict(row=i,reasons=reasons))
            else:valid.append((i,r))
        assert len(valid)==s['eligible'];valid.sort(key=lambda x:(Decimal(x[1]['time']),x[0]));kept=valid[:80] if key.startswith('N') else valid;indices=[i for i,r in kept];ih=hashlib.sha256(json.dumps(indices,ensure_ascii=False,separators=(',',':')).encode()).hexdigest();assert ih==s['retained_indices_sha256'];assert len(kept)==s['expected'];assert Counter(r['application'] for _,r in kept)==Counter(s['composition'])
        dest=ROOT/s['input'];buffer=io.StringIO(newline='');w=csv.DictWriter(buffer,['name','time','application','num_replicas','batch_size'],lineterminator='\n');w.writeheader();w.writerows(r for _,r in kept);encoded=buffer.getvalue().encode('utf8')
        if args.check:assert dest.read_bytes()==encoded
        else:assert not dest.exists();dest.write_bytes(encoded)
        q=dict(**s,generated_sha256=sha(dest),retained_zero_based_indices=indices,filtered=rejected,eligible_not_retained_indices=[i for i,r in valid[len(kept):]],worktree_source_sha256=sha(ROOT/s['source']),worktree_byte_difference=sha(ROOT/s['source'])!=s['source_sha256'],first_time=kept[0][1]['time'],last_time=kept[-1][1]['time'],arrival_scale=1.0,time_shift=0,imagenet_count=0,claim='Algorithm-frozen additional evaluation workloads; strict holdout not established')
        if not args.check:dump(DATA/f'{key}.provenance.json',q)
        receipts.append(q);print('CHECKED' if args.check else 'GENERATED',key,len(kept),ih,flush=True)
    if not args.check:dump(DATA/'generation_index.json',receipts)
if __name__=='__main__':main()
