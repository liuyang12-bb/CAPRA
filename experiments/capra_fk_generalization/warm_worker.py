"""Rebuild original live state using archived placements, then execute the stock runner."""
from dataclasses import asdict
import gzip
import json
from pathlib import Path
import sys

from capra import runner_v2
from capra.contracts import Allocation


def run(raw, destination, old_start, trace, method, response, wall):
    with gzip.open(raw,"rt",encoding="utf8") as stream:
        prefix=list(map(json.loads,stream))
    stock=runner_v2.Placement
    cursor=0
    def serialize(table):
        return {j:asdict(a) for j,a in table.items()}

    class ReplayPlacement:
        def __init__(self,plan,nodes,apps,previous_response,current,locks,remaining,costs,started):
            nonlocal cursor
            self.delegate=None
            if cursor==len(prefix):
                self.delegate=stock(plan,nodes,apps,previous_response,current,locks,remaining,costs,started)
                return
            row=prefix[cursor]
            assert row["round"]==cursor
            for key,seen in (("plan",serialize(plan)),("current",serialize(current)),
                             ("locks",serialize(locks)),("lock_remaining",remaining)):
                assert row[key]==seen,(cursor,key)
            assert set(row["started"])==started
            assert costs==old_start["costs"]
            self.selection=dict(row["selection"],candidate_seconds=0.,mapping_scoring_seconds=0.)
            self.allocation={j:Allocation(**a) for j,a in row["allocations"].items()}
            cursor+=1

        def select(self,method):
            return self.delegate.select(method) if self.delegate is not None else (self.allocation,self.selection)

    runner_v2.Placement=ReplayPlacement
    runner_v2.run(trace,method,destination,wall_limit=wall,responses=response)
    assert cursor==len(prefix)


if __name__=="__main__":
    raw,dest,start,trace,method,response,wall=sys.argv[1:]
    run(Path(raw),Path(dest),json.loads(Path(start).read_bytes()),Path(trace),method,Path(response),float(wall))
