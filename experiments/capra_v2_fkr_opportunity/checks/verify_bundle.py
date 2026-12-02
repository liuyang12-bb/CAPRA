"""Save or verify decision, GPU accounting and report artifacts."""
import argparse
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from metrics import output,read
from runtime import digest

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("folder",type=Path)
    parser.add_argument("--seal",action="store_true")
    args=parser.parse_args()
    index=args.folder/"bundle_sha256.json"
    files={p.relative_to(args.folder).as_posix():digest(p)
           for p in sorted(args.folder.rglob("*"))
           if p.is_file() and p!=index and "__pycache__" not in p.parts}
    if args.seal:
        output(index,files)
    else:
        old=read(index)
        differences=sorted(k for k in old.keys()|files.keys() if old.get(k)!=files.get(k))
        assert not differences,differences
    print(f"{len(files)} files verified")
