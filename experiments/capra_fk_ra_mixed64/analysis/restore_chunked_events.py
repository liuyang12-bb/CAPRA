"""Restore and verify the split R1 gzip archives using only Python's standard library."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import tempfile


STUDY = Path(__file__).resolve().parents[1]
MANIFEST = STUDY / "results/lock-quota-r1/github_event_chunks.json"
BLOCK_SIZE = 1024 * 1024


def copy_verified(source, expected, digest=None, out=None):
    part_digest = sha256()
    size = 0
    with source.open("rb") as stream:
        while block := stream.read(BLOCK_SIZE):
            size += len(block)
            part_digest.update(block)
            if digest is not None:
                digest.update(block)
            if out is not None:
                out.write(block)
    if size != expected["bytes"] or part_digest.hexdigest() != expected["sha256"]:
        raise ValueError(f"Size or SHA-256 mismatch: {source}")
    return size


def assemble(entry, out=None):
    digest = sha256()
    size = sum(copy_verified(STUDY / part["path"], part, digest, out) for part in entry["parts"])
    if size != entry["bytes"] or digest.hexdigest() != entry["sha256"]:
        raise ValueError(f'Combined archive does not match {entry["path"]}')


def restore(entry, verify_only):
    target = STUDY / entry["path"]
    if verify_only:
        assemble(entry)
        return
    if target.exists():
        copy_verified(target, entry)
        return
    temporary = tempfile.NamedTemporaryFile(dir=target.parent, prefix=".r1-restore-", delete=False)
    temp_path = Path(temporary.name)
    try:
        with temporary as out:
            assemble(entry, out)
        if target.exists():
            raise FileExistsError(target)
        temp_path.replace(target)
    finally:
        temp_path.unlink(missing_ok=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify-only", action="store_true")
    args = parser.parse_args()
    manifest = json.loads(MANIFEST.read_bytes())
    for entry in manifest["archives"]:
        restore(entry, args.verify_only)
        print(f'{entry["sha256"]}  {entry["path"]}')
