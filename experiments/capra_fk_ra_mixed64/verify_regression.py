"""Compare the new v2.2 entry point with the sealed 40-GPU historical prefix."""
import gzip
from itertools import islice
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ARCHIVE = HERE.parent/"capra_v2_fkr_opportunity/formal/S4/saturn-2-supported80"
FIELDS = ("raw_sia_plan","plan","current","locks","lock_remaining","allocations","transitions")
EXECUTION = ("training","recovery","progress_before","progress_after","completion_time",
             "used_gpu_seconds","recovery_gpu_seconds","allocated_gpu_seconds","segments")


def events(path):
    with gzip.open(path/"events.jsonl.gz","rt",encoding="utf8") as stream:
        return [json.loads(line) for line in islice(stream,40)]


def verify():
    result = {}
    for mode,old in (("SIA-P","SIA-P"),("CAPRA-F","CAPRA-Fixed"),("CAPRA-FK","CAPRA-FK")):
        actual, expected = (events(HERE/"checks"/f"regression-{mode}"),events(ARCHIVE/old))
        assert len(actual) == len(expected) == 40
        allocations = 0
        for a,b in zip(actual,expected):
            for field in FIELDS:
                assert a[field] == b[field], (mode,a["round"],field)
            for field in ("selected","phi"):
                assert a["selection"][field] == b["selection"][field], (mode,a["round"],field)
            historic_records = {r["job"]:r for r in b["executions"] if r["allocation"] is not None}
            assert set(historic_records) == {r["job"] for r in a["executions"]}
            for e in a["executions"]:
                for field in EXECUTION:
                    assert e[field] == historic_records[e["job"]][field], (mode,a["round"],e["job"],field)
                allocations += 1
        result[mode] = dict(rounds=40, allocation_records=allocations, status="EXACT_MATCH")
    return result


if __name__ == "__main__":
    print(json.dumps(verify(),indent=2))
