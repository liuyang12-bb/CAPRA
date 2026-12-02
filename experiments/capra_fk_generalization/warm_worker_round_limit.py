"""Run the verified prefix worker with a larger observation horizon for a censored trace."""
from pathlib import Path
import sys

original=Path(sys.argv.pop(1))
max_rounds=int(sys.argv.pop(1)) if sys.argv[1].isdigit() else 18000
namespace={"__name__":"archived_prefix_worker"}
exec(compile(original.read_bytes(),str(original),"exec"),namespace)
runner=namespace["runner_v2"]
stock_run=runner.run


def run_with_full_observation(*args,**kwargs):
    return stock_run(*args,max_rounds=max_rounds,**kwargs)


runner.run=run_with_full_observation
raw,dest,start,trace,method,response,wall=sys.argv[1:]
namespace["run"](Path(raw),Path(dest),namespace["json"].loads(Path(start).read_bytes()),
                 Path(trace),method,Path(response),float(wall))
