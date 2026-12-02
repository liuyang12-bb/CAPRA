"""Summarize complete paired results and separately report censored conditions."""
import argparse
from collections import Counter, defaultdict
import csv
import gzip
from hashlib import sha256
import json
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parents[1]
METHODS = ("SIA-P", "CAPRA-F", "CAPRA-FK", "CAPRA-RA", "CAPRA-FK-RA")
PAIRINGS = (("CAPRA-RA", "CAPRA-FK"), ("CAPRA-FK-RA", "CAPRA-FK"),
            ("CAPRA-FK-RA", "SIA-P"), ("CAPRA-FK-RA", "CAPRA-F"))
LEVELS = (85, 70, 100)


def table(path, rows):
    if rows:
        with path.open("w", encoding="utf8", newline="") as out:
            writer = csv.DictWriter(out, fieldnames=rows[0].keys())
            writer.writeheader()
            writer.writerows(rows)


def records(path):
    result = []
    for cell in sorted(p for p in path.glob("*") if p.is_dir()):
        verified = cell/"verified_result.json"
        saved = verified if verified.exists() else cell/"result.json"
        if saved.is_file():
            result.append(json.loads(saved.read_bytes()))
    return result


def read(path):
    return json.loads(path.read_bytes())


def digest(path):
    result = sha256()
    with path.open("rb") as source:
        for block in iter(lambda:source.read(1024*1024), b""):
            result.update(block)
    return result.hexdigest()


def condition(row):
    return row["level"], row["seed"], row["method"]


def coverage(formal, frozen):
    expected = Counter((r["level"],r["method"]) for r in frozen["formal"])
    observed = defaultdict(Counter)
    for row in formal:
        observed[row["level"],row["method"]][row["status"]] += 1
    rows = []
    for (level, method), total in expected.items():
        counts = observed[level,method]
        finished = sum(counts.values())
        complete = counts["ALL_COMPLETE"]
        infeasible = counts["RA_INFEASIBLE_FIXED_GPU"]
        rows.append(dict(level=level, method=method, expected=total, observed=finished,
                         full_runs=complete, gpu_infeasible=infeasible,
                         other_terminal=finished-complete-infeasible))
    return rows


def verify_matrix(root, freeze_path):
    frozen = read(freeze_path)
    manifest = read(root/"execution_manifest.json")
    assert digest(freeze_path) == manifest["study_freeze_sha256"]
    assert digest(HERE/"analysis/continue_lock_quota_matrix.py") == manifest["supervisor_sha256"]
    for name, expected in frozen["data_and_code"].items():
        assert digest(HERE.parents[1]/name) == expected, name
    expected = {condition(row) for row in frozen["formal"]}
    assert len(expected) == len(frozen["formal"]) == 100
    assert not (root/"formal/STOP_REQUEST.json").exists()
    paths = list((root/"formal").glob("*/verified_result.json"))
    rows = {condition(read(p)):p for p in paths}
    assert len(paths) == len(rows) and rows.keys() == expected
    files = 0

    def verify_hashes(directory, hashes):
        for name, sha in hashes.items():
            assert digest(directory/name) == sha, directory/name
        return len(hashes)

    for level in LEVELS:
        stage = read(root/f"formal-{level}.json")
        stage_rows = {condition(r):r for r in stage["results"]}
        stage_expected = {key for key in expected if key[0] == level}
        assert len(stage_rows) == len(stage["results"]) and stage_rows.keys() == stage_expected
        assert stage["fully_observed"] and stage["audited"] == stage["attempted"] == stage["expected"] == len(stage_rows)
        assert stage["completed"] == sum(r["status"] == "ALL_COMPLETE" for r in stage_rows.values())
        for key, row in stage_rows.items():
            result = rows[key]
            path = result.parent
            assert path.name == f"{key[0]}-{key[1]}-{key[2]}"
            assert read(result) == row and row["audit"] == "PASS"
            assert row["status"] in manifest["allowed_terminal_statuses"]
            if row["status"] == "ALL_COMPLETE":
                assert row["total"] == row["completed"] == 1000 and row["jct"] is not None
            if row["status"] == "RA_INFEASIBLE_FIXED_GPU":
                evidence = path/"audited_prefix"
                certificate = read(evidence/"certificate.json")
                assert certificate == row["certificate"] and certificate["verified_fixed_gpu_infeasible"]
                assert row["method"] == "CAPRA-RA" and certificate["infeasible_gpu_types"]
                files += verify_hashes(HERE/certificate["source"]/"raw",certificate["sealed"])
            else:
                evidence = path/"raw"
            assert read(evidence/"termination.json")["status"] == row["status"]
            for name in ("output_hashes.json","audit_hashes.json"):
                files += verify_hashes(evidence,read(evidence/name))
    return dict(status="PASS", revision=frozen["revision"], expected_conditions=len(expected),
                verified_conditions=len(rows), result_file_hash_checks=files,
                frozen_input_and_code_hash_checks=len(frozen["data_and_code"]))


def get_jct(row, field):
    return (row.get("jct") or {}).get(field)


def ra_events(paths):
    for event_path in paths:
        with gzip.open(event_path,"rt",encoding="utf8") as stream:
            for r in map(json.loads,stream):
                if not r["plan"]:
                    continue
                candidates = {c["label"]:c for c in r["selection"]["candidates"] if c["feasible"]}
                if "RA" not in candidates:
                    continue
                # Match the established F-first selector's epsilon and tie breaks.
                fk = candidates["F"]
                if "K" in candidates:
                    a,b = candidates["K"]["score"],fk["score"]
                    delta = a["phi"]-b["phi"]
                    delay = a["total_delay"]-b["total_delay"]
                    if delta > 1e-9 or abs(delta)<=1e-9 and (delay < -1e-9 or
                          abs(delay)<=1e-9 and a["changes"] < b["changes"]):
                        fk = candidates["K"]
                yield event_path.parents[1].name, r, candidates["RA"], fk


def same_state_row(cell, event, ra, fk):
    changed = sum(a["node"] != fk["allocations"][j]["node"] for j,a in ra["allocations"].items())
    rho = lambda c:sum(a["rho"] for a in c["allocations"].values())
    return dict(cell=cell, round=event["round"], best_fk=fk["label"],
                selected=event["selection"]["selected"], changed_nodes=changed,
                rho_diff=rho(ra)-rho(fk), phi_diff=ra["score"]["phi"]-fk["score"]["phi"],
                recovery_diff=ra["score"]["total_delay"]-fk["score"]["total_delay"])


def same_state(path):
    paths = sorted(path.glob(f"*-{METHODS[-1]}/raw/events.jsonl.gz"))
    return [same_state_row(*entry) for entry in ra_events(paths)]


def node_sum_rho(allocations):
    totals = defaultdict(float)
    for job in allocations.values():
        totals[job["node"]] += job["rho"]
    return totals


def selected_placements(event, ra, fk, states):
    ra_rho = node_sum_rho(ra["allocations"])
    fk_rho = node_sum_rho(fk["allocations"])
    observed = defaultdict(float)
    for execution in event["executions"]:
        node = execution["allocation"]["node"]
        observed[node] += (execution["progress_after"] - execution["progress_before"]) / event["interval"]
    for job in ra["ra"]["jobs"]:
        name = job["job_id"]
        a, b = ra["allocations"][name], fk["allocations"][name]
        chosen = next(o for o in job["candidates"] if o["node"] == job["selected_node"])
        nid = a["node"]
        assert event["allocations"][name] == a
        assert nid == job["placement_after_identity"]
        yield dict(**states, job=name, application=job["application"], sensitivity=job["sensitivity"],
                   placement_event=job["event"], decision_reason=job["decision_reason"],
                   legal_candidates=job["legal_candidates"], trial_node=job["selected_node"],
                   actual_node=nid, predicted_fk_node=b["node"],
                   cpu_pressure_before=chosen["before"][0], ram_pressure_before=chosen["before"][1],
                   cpu_pressure_after=chosen["after"][0], ram_pressure_after=chosen["after"][1],
                   ra_cpu=a["cpu"], ra_ram=a["ram"], ra_rho=a["rho"],
                   fk_cpu=b["cpu"], fk_ram=b["ram"], fk_rho=b["rho"],
                   ra_destination_sum_rho=ra_rho[nid], fk_sum_rho_at_ra_destination=fk_rho[nid],
                   observed_destination_goodput=observed[nid])


def formal_ra(path, complete, output):
    """Join trial pressure, final quotas and observed progress within each selected round."""
    expected = {f'{r["level"]}-{r["seed"]}-{r["method"]}':r["candidate_selected"].get("RA",0)
                for r in complete if r["method"] == METHODS[-1]}
    filenames = [path/cell/"raw/events.jsonl.gz" for cell in expected]
    counts = {cell:Counter() for cell in expected}
    changes, placements = [], []
    for cell, event, ra, fk in ra_events(filenames):
        states = same_state_row(cell, event, ra, fk)
        selected = states["selected"] == "RA"
        moved = states["changed_nodes"] > 0
        counts[cell].update(dict(feasible_ra=1, selected_ra=int(selected), different_layout=int(moved),
                                 layout_improves_rho=int(moved and states["rho_diff"] > 1e-9),
                                 layout_improves_phi=int(moved and states["phi_diff"] > 1e-9),
                                 selected_different_layout=int(selected and moved)))
        if moved or selected:
            changes.append(states)
        if selected:
            placements.extend(selected_placements(event, ra, fk, states))
    for cell, selected in expected.items():
        assert counts[cell]["selected_ra"] == selected, cell
    table(output/"formal_ra_same_state_opportunities.csv",changes)
    table(output/"formal_ra_selected_placement.csv",placements)
    (output/"formal_ra_same_state_counts.json").write_text(json.dumps(counts,indent=2)+"\n",encoding="utf8")


def pair(complete):
    groups = {(r["level"],r["seed"],r["method"]):r for r in complete}
    rows, summary = [], []
    rng = np.random.default_rng(6422)
    for level in LEVELS:
        for method,control in PAIRINGS:
            matched = sorted({seed for l,seed,m in groups if l==level and m==method and
                              (l,seed,control) in groups})
            for key in ("avg_jct","p50_jct","p95_jct","p99_jct","makespan"):
                values = []
                for seed in matched:
                    a,b = (groups[level,seed,m][key] for m in (method,control))
                    diff = 100*(1-a/b)
                    rows.append(dict(level=level,seed=seed,method=method,control=control,metric=key,improvement=diff))
                    values.append(diff)
                if values:
                    ci = (np.quantile(np.mean(rng.choice(values,size=(10000,len(values)),replace=True),axis=1),
                                   [.025,.975]).tolist() if len(values)>=2 else None)
                    summary.append(dict(level=level,method=method,control=control,metric=key,
                           pairs=len(values),mean=float(np.mean(values)),wins=sum(v>0 for v in values),ci95=ci))
    return rows,summary


def plot(pilot, complete, output):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    observed = [r for r in pilot if r["decision_p95"] is not None]
    if observed:
        fig, ax = plt.subplots(figsize=(8,4),layout="constrained")
        ax.bar([r["method"] for r in observed], [1000*r["decision_p95"] for r in observed],color="#3977a5")
        ax.set_ylabel("Controller decision P95 (ms)")
        ax.set_title("Mixed-64 preflight, seed 6400, first 2,000 rounds")
        ax.tick_params(axis="x",rotation=20)
        fig.savefig(output/"pilot_decision_p95.png",dpi=180)
        plt.close(fig)
    if complete:
        fig, axes=plt.subplots(1,3,figsize=(13,4),sharey=False,layout="constrained")
        for ax,level in zip(axes,LEVELS):
            for index,method in enumerate(METHODS):
                vals=[r["avg_jct"] for r in complete if r["level"]==level and r["method"]==method]
                ax.scatter([index]*len(vals),vals)
            ax.set_xticks(range(len(METHODS)),METHODS,rotation=30)
            ax.set_title(f"{level}% resource capacity")
            ax.set_ylabel("Average JCT (s), complete cells")
        fig.savefig(output/"formal_jct.png",dpi=180)
        plt.close(fig)


def report(root, output, pilot_root=None, inspect_placement=False, freeze_path=None):
    output.mkdir(parents=True,exist_ok=True)
    method_order = {m:i for i,m in enumerate(METHODS)}
    order = lambda r:(r["level"],r["seed"],method_order[r["method"]])
    pilot_root = pilot_root or root/"pilot"
    raw_formal = sorted(records(root/"formal"),key=order)
    pilot = _format_rows(sorted(records(pilot_root),key=order),"pilot")
    formal = _format_rows(raw_formal,"formal")
    complete = [r for r in formal if r["status"]=="ALL_COMPLETE" and r["audit"]=="PASS" and r["completed"]==1000]
    table(output/"conditions.csv",pilot+formal)
    if freeze_path is not None:
        table(output/"matrix_coverage.csv",coverage(raw_formal,read(freeze_path)))
    table(output/"pilot_same_state.csv",same_state(pilot_root))
    pairs, summary = pair(complete)
    table(output/"formal_pairs.csv",pairs)
    (output/"formal_pair_intervals.json").write_text(json.dumps(summary,indent=2)+"\n",encoding="utf8")
    if inspect_placement:
        formal_ra(root/"formal",[r for r in raw_formal if r["status"]=="ALL_COMPLETE" and
                  r["audit"]=="PASS" and r["completed"]==1000],output)
    plot(pilot,complete,output)
    return dict(pilot=pilot,formal=formal,formal_completed=len(complete),attempted=len(formal))


def _format_rows(rows,label):
    result=[]
    for r in rows:
        failure=r.get("failure") or {}
        timing=r.get("timings",{}).get("decision_seconds",{})
        counts=r.get("counters",{})
        result.append(dict(phase=label,level=r["level"],seed=r["seed"],method=r["method"],
            status=r["status"],audit=r["audit"],completed=r.get("completed",failure.get("completed")),
            completion_rate=r.get("completion_rate"),
            rounds=r.get("rounds",failure.get("rounds")),avg_jct=get_jct(r,"mean"),
            p50_jct=get_jct(r,"p50"),p95_jct=get_jct(r,"p95"),p99_jct=get_jct(r,"p99"),
            makespan=r.get("makespan"),goodput=r.get("aggregate_goodput"),
            gpu_training=r.get("accounting",{}).get("gpu_training"),
            gpu_recovery=r.get("accounting",{}).get("gpu_recovery"),
            gpu_allocated=r.get("accounting",{}).get("gpu_allocated"),
            active_gpu_util=r.get("gpu_utilization",{}).get("gpu_training"),
            recovery_gpu_util=r.get("gpu_utilization",{}).get("gpu_recovery"),
            allocated_gpu_util=r.get("gpu_utilization",{}).get("gpu_allocated"),
            migrations=counts.get("transition_migration",0) if counts else None,
            selected_f=r.get("candidate_selected",{}).get("F",0),
            selected_k=r.get("candidate_selected",{}).get("K",0),
            selected_ra=r.get("candidate_selected",{}).get("RA",0),
            decision_p50=timing.get("p50"),decision_p95=timing.get("p95"),decision_p99=timing.get("p99"),
            peak_rss_bytes=r.get("peak_rss_bytes"),
            unnecessary_ra_migrations=r.get("placement_counts",{}).get("unnecessary_migrations"),
            retained_quota_rounds=counts.get("retained_quota_fallback_rounds",0) if counts else None,
            retained_quota_jobs=counts.get("retained_quota_fallback_jobs",0) if counts else None,
            failure=failure.get("error")))
    return result


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--root",type=Path,default=HERE/"runs")
    parser.add_argument("--output",type=Path,default=HERE/"results")
    parser.add_argument("--pilot-root",type=Path)
    parser.add_argument("--inspect-placement",action="store_true")
    parser.add_argument("--freeze",type=Path)
    parser.add_argument("--require-complete-matrix",action="store_true")
    a=parser.parse_args()
    if a.require_complete_matrix and a.freeze is None:
        parser.error("--require-complete-matrix requires --freeze")
    integrity = verify_matrix(a.root,a.freeze) if a.require_complete_matrix else None
    result=report(a.root,a.output,a.pilot_root,a.inspect_placement,a.freeze)
    if integrity is not None:
        (a.output/"matrix_integrity.json").write_text(json.dumps(integrity,indent=2)+"\n",encoding="utf8")
    (a.output/"status.json").write_text(json.dumps(result,indent=2)+"\n",encoding="utf8")
    print("pilot",len(result["pilot"]),"formal attempted",result["attempted"],
          "formal complete",result["formal_completed"])
