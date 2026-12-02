"""Check every frozen workload row against its source and topology domain."""
from collections import Counter
import json
from itertools import pairwise

from capra.resource_reference import ReferenceResponses
from capra.runner_fk_ra import load_cluster
from capra.runner_v2 import sha
from capra.upstream import ROOT
from prepare_inputs import APPS, INPUTS, LEVELS, PILOT, SEEDS, read_csv


def validate():
    manifest = json.loads((INPUTS/"workload_manifest.json").read_bytes())
    assert manifest["responses_sha256"] == sha(ROOT/"data/responses.json")
    response = ReferenceResponses(ROOT/"data/responses.json")
    traces = ROOT/"third_party/sia/sia-simulator/workloads/saturn"
    pool = {name:read_csv(traces/name) for name,digest in manifest["source_sha256"].items()
            if sha(traces/name) == digest}
    assert len(pool) == len(manifest["source_sha256"])
    profile = {(r["application"],str(r["gpu_request"]),str(r["batch_size"])):r
               for r in manifest["service_probe"]}
    previous = set()
    for seed in (PILOT,*SEEDS):
        traces = read_csv(INPUTS/f"mixed-{seed}.csv")
        origin = read_csv(INPUTS/f"mixed-{seed}-source.csv")
        assert len(traces) == len(origin) == len({r["name"] for r in traces}) == 1000
        assert Counter(r["application"] for r in traces) == dict.fromkeys(APPS,250)
        times = tuple(float(r["time"]) for r in traces)
        assert times not in previous and all(a <= b for a,b in pairwise(times))
        previous.add(times)
        total = 0.
        for i,(row, source) in enumerate(zip(traces,origin)):
            assert row["name"] == source["job"]
            raw = pool[source["file"]][int(source["line"])-2]
            assert raw["name"] == source["source_job"]
            assert all(row[k] == raw[k] for k in ("application","num_replicas","batch_size"))
            if i:
                expected = float(source["raw_arrival_gap"])*manifest["common_arrival_scale"]
                assert abs(times[i]-times[i-1]-expected) <= 2e-6
            work = profile[row["application"],row["num_replicas"],row["batch_size"]]
            assert work["training"] > 0. and work["progress"] > 0. and work["gpus"] in (1,2,4,8)
            total += work["gpu_seconds"]
        estimate = total/(64*(times[-1]-times[0]))
        assert .75 <= estimate <= .85
        assert abs(estimate-manifest["estimates"][str(seed)]["offered_gpu_load"]) < 1e-7
    for level in LEVELS:
        nodes,_ = load_cluster(INPUTS/f"cluster-{level}.json")
        assert len(nodes) == 10 and sum(n.gpus for n in nodes) == 64
        assert Counter(n.gpu_type for n in nodes) == {"aws":4,"dgx-ext":3,"rtx":3}
        for node in nodes:
            for g in (1,2,4,8):
                if g <= node.gpus:
                    assert response.legal(g,node.cpu*g/node.gpus,node.ram*g/node.gpus,node)
    return dict(trajectories=len(previous), jobs_per_trajectory=1000, topology_levels=len(LEVELS))


if __name__ == "__main__":
    print(json.dumps(validate(),ensure_ascii=False))
