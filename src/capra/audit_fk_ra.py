"""Independent checks and metrics from the sealed FK-RA event ledger."""
from collections import Counter, defaultdict
import csv
from functools import lru_cache
import gzip
from itertools import permutations
import json
from math import isclose
from pathlib import Path

import numpy as np

from .audit_v2 import app_costs, prediction, score
from .response import Responses
from .runner_v2 import dump, sha
from .upstream import ROOT

LABELS = {"SIA-P": ["P"], "CAPRA-F": ["F"], "CAPRA-Fixed": ["F"], "CAPRA-FK": ["F", "K"],
          "CAPRA-RA": ["RA"], "CAPRA-RA-R2": ["RA2"], "CAPRA-FK-RA": ["F", "K", "RA"],
          "CAPRA": ["F", "K", "R"]}


def close(a, b, reason=None):
    assert isclose(a, b, rel_tol=0., abs_tol=1e-7), (reason, a, b)


def read(path):
    return json.loads(Path(path).read_bytes())


def writer(stream, fields):
    result = csv.DictWriter(stream, fieldnames=fields)
    result.writeheader()
    return result


def _better(a, b):
    delta = a["phi"] - b["phi"]
    delay = a["total_delay"] - b["total_delay"]
    return delta > 1e-9 or (abs(delta) <= 1e-9 and (
        delay < -1e-9 or (abs(delay) <= 1e-9 and a["changes"] < b["changes"])))


def _stable(before, groups, fixed, current, locks, remaining, apps, costs, seen):
    """Independent finite enumeration of equal-capacity identity permutations."""
    result = dict(before)
    for ids in groups:
        if len(ids) <= 1:
            continue
        jobs = {j: a for j, a in before.items() if a["node"] in ids}
        winner = None
        for perm in permutations(ids):
            mapping = dict(zip(ids, perm))
            if any(mapping[a["node"]] != fixed[j] for j, a in jobs.items() if j in fixed):
                continue
            option = {j: dict(a, node=mapping[a["node"]]) for j, a in jobs.items()}
            total_delay = score(option, current, locks, remaining, apps, costs, seen)["total_delay"]
            key = tuple(a["node"] for j, a in sorted(option.items()))
            if (winner is None or total_delay < winner[0] - 1e-9
                    or (abs(total_delay - winner[0]) <= 1e-9 and key < winner[1])):
                winner = total_delay, key, option
        assert winner is not None
        result.update(winner[2])
    return result


def _strict_extension_fits(plan, protected, locks, nodes, quota):
    """Independently try all placements with proportional non-locked quotas."""
    free = {nid: [n[f] for f in ("gpus", "cpu", "ram")] for nid, n in nodes.items()}
    for job, nid in protected.items():
        g = plan[job]["gpus"]
        c, m = (locks[job]["cpu"], locks[job]["ram"]) if job in locks else quota(nid, g)
        free[nid] = [v - u for v, u in zip(free[nid], (g, c, m))]
        if min(free[nid]) < -1e-7:
            return False
    lanes, requested = defaultdict(list), defaultdict(list)
    for nid, (g, c, m) in free.items():
        cpu, ram = quota(nid, 1)
        slots = max(s for s in range(g + 1) if s * cpu <= c + 1e-7 and s * ram <= m + 1e-7)
        lanes[nodes[nid]["gpu_type"]].append(slots)
    for job in plan.keys() - protected.keys():
        requested[plan[job]["gpu_type"]].append(plan[job]["gpus"])

    @lru_cache(maxsize=None)
    def fit(lane, sizes):
        if not sizes:
            return True
        for i, size in enumerate(lane):
            if size >= sizes[0] and fit(lane[:i] + (size - sizes[0],) + lane[i + 1:], sizes[1:]):
                return True
        return False

    return all(fit(tuple(lanes[t]), tuple(sorted(req, reverse=True))) for t, req in requested.items())


def audit(directory):
    directory = Path(directory)
    for name, digest in read(directory / "output_hashes.json").items():
        assert sha(directory / name) == digest, name
    start, term = [read(directory / name) for name in ("start.json", "termination.json")]
    assert start["horizon"] == 180 and start["interval"] == 60
    for field in ("cluster", "input", "responses"):
        assert sha(ROOT / start[field]) == start[field + "_sha256"], field
    cluster = read(ROOT / start["cluster"])
    nodes = {}
    for raw in cluster["nodes"] if isinstance(cluster, dict) else cluster:
        n = {**raw, "cpu": raw["cpu"] - raw.get("reserved_cpu", 0.),
             "ram": raw["ram"] - raw.get("reserved_ram", 0.)}
        nodes[n["id"]] = n
    classes = cluster.get("classes", {}) if isinstance(cluster, dict) else {}
    signatures = defaultdict(list)
    for n in nodes.values():
        signatures[n["gpu_type"], n["gpus"], n["cpu"], n["ram"]].append(n["id"])
    groups = [tuple(sorted(ids)) for ids in signatures.values()]
    response = Responses(ROOT / start["responses"])
    min_c, min_m = response.data["cpu_axis"][0], response.data["ram_axis"][0]
    costs = app_costs()
    assert all(float(value) == costs[app] for app, m in start["costs"].items() for value in m.values())
    with (ROOT / start["input"]).open(encoding="utf8", newline="") as stream:
        rows = {r["name"]: r for r in csv.DictReader(stream)}
    apps = {k: r["application"] for k, r in rows.items()}
    stats = {k: dict(job_id=k, app=apps[k], arrival=float(row["time"]), completion=None, jct=None,
                    waiting=0., training=0., recovery=0., progress=0., gpu_training=0.,
                    gpu_recovery=0., gpu_allocated=0., training_goodput=None)
             for k, row in rows.items()}
    seen, last, rem = set(), {}, {}
    counters, selected, failures, placements = Counter(), Counter(), Counter(), Counter()
    duration = defaultdict(list)
    pressure_delta = {"cpu": 0., "ram": 0., "rho": 0.}
    normalized_gpu_area = [0., 0., 0.]

    def rho(job, gpus, cpu, ram):
        if apps[job] not in response.data["profiles"]:
            return 1.
        return response.rho(apps[job], gpus, round(cpu, 8), round(ram, 8))

    def check_alloc(alloc, plan, locks):
        assert set(alloc) == set(plan)
        used = {nid: [0, 0., 0.] for nid in nodes}
        for job, a in alloc.items():
            n, p, g = nodes[a["node"]], plan[job], a["gpus"]
            assert a["gpu_type"] == p["gpu_type"] == n["gpu_type"]
            assert g == p["gpus"] and p["nodes"] == 1 and g in (1, 2, 4, 8) and g <= n["gpus"]
            assert a["cpu"] >= min_c * g - 1e-7 and a["ram"] >= min_m * g - 1e-7
            close(a["rho"], rho(job, g, a["cpu"], a["ram"]), job)
            if job in locks:
                assert a == locks[job], job
            else:
                assert a["rho"] + 1e-7 >= rho(job, g, n["cpu"] * g / n["gpus"], n["ram"] * g / n["gpus"])
            for i, key in enumerate(("gpus", "cpu", "ram")):
                used[n["id"]][i] += a[key]
        for nid, used_vec in used.items():
            assert all(x <= nodes[nid][f] + 1e-7 for x,f in zip(used_vec, ("gpus","cpu","ram"))), nid
        return used

    with (gzip.open(directory / "events.jsonl.gz", "rt", encoding="utf8") as raw,
          (directory / "node_resources.csv").open("w", newline="", encoding="utf8") as nf,
          (directory / "ra_pressure.csv").open("w", newline="", encoding="utf8") as rf):
        node_csv = writer(nf, ("round", "time", "node", "gpus", "cpu", "ram", "sum_rho",
                               "cpu_reclaimed", "ram_reclaimed", "cpu_added", "ram_added"))
        pressure_csv = writer(rf, ("round", "time", "node", "cpu_pressure_before", "ram_pressure_before",
                                    "cpu_pressure_after", "ram_pressure_after", "free_gpu_before", "free_gpu_after"))
        for row in map(json.loads, raw):
            rid, now = row["round"], row["time"]
            assert rid == counters["rounds"] and now == rid * start["interval"]
            counters["rounds"] += 1
            plan, current = row["plan"], row["current"]
            assert current == {k: a for k, a in last.items() if stats[k]["completion"] is None}
            locks = {k: current[k] for k in current if rem[k] > 1e-9}
            remaining = {k: rem[k] for k in locks}
            assert locks == row["locks"] and remaining == row["lock_remaining"]
            assert set(row["started"]) == seen.intersection(current.keys() | plan.keys())
            raw_plan, repaired = row["raw_sia_plan"], row["lock_repaired_gpu_plan"]
            assert set(raw_plan) == set(repaired) == set(plan)
            for job, p in plan.items():
                assert all(p[k] == repaired[job][k] for k in ("name", "gpu_type", "gpus", "nodes", "atomic_bsz", "accum_steps"))
                assert all(p[k] == raw_plan[job][k] for k in ("gpu_type", "gpus"))
                if not row["gpu_stage"]["repairs"]:
                    assert raw_plan[job]["node"] == repaired[job]["node"]
            fixed = {k: a["node"] for k, a in locks.items()}
            ref = row["reference"]
            check_alloc(ref["before"], repaired, locks)
            assert _stable(ref["before"], groups, fixed, current, locks, remaining, apps, costs, seen) == ref["after"]
            assert all(p["node"] == ref["after"][k]["node"] for k,p in plan.items())
            candidates = row["selection"]["candidates"]
            assert [c["label"] for c in candidates] == LABELS[start["method"]]
            winner = None
            for candidate in candidates:
                label = candidate["label"]
                if plan:
                    for field in ("seconds", "allocator_seconds", "phi_seconds"):
                        duration[label + "_" + field].append(candidate[field])
                if not candidate["feasible"]:
                    failures[label + ":" + candidate["reason"]] += 1
                    assert label in ("K", "R", "RA", "RA2")
                    continue
                a = candidate["allocations"]
                check_alloc(a, plan, locks)
                preserved = dict(fixed)
                if label in ("RA", "RA2"):
                    meta = candidate["ra"]
                    protected = {k: old["node"] for k, old in current.items() if k in plan and
                                 (old["gpu_type"], old["gpus"]) == (plan[k]["gpu_type"], plan[k]["gpus"])}
                    assert all(meta["protected"].get(k) == nid for k,nid in protected.items())
                    preserved.update(meta["protected"])
                    assert all(a[k]["node"] == nid for k,nid in preserved.items())
                    if label == "RA":
                        assert meta["allocator_calls_during_placement"] == 0
                    else:
                        for field in ("sort_seconds", "filter_seconds", "node_goodput_score_seconds"):
                            if plan:
                                duration["RA2_" + field].append(meta[field])
                        for entry in meta["priority_log"]:
                            assert entry["selected"] == min(entry["ranks"], key=entry["ranks"].__getitem__)
                    assert meta["allocator_calls"] == len({a["node"] for a in a.values()})
                    exception = meta.get("retained_quota_fallback")
                    if exception:
                        assert start["method"] in ("CAPRA-RA", "CAPRA-RA-R2") and meta["counts"]["fallback"] == 1
                        assert exception["reason"] == "EXACT_RECOVERY_LOCK_CONFLICT"
                        assert exception["proportional_failure"]["reason"]

                        def proportional_quota(nid, g):
                            n = nodes[nid]
                            return n["cpu"]*g/n["gpus"], n["ram"]*g/n["gpus"]

                        normalized = {}
                        for job, hold in locks.items():
                            c, m = proportional_quota(hold["node"], hold["gpus"])
                            normalized[job] = dict(hold, cpu=c, ram=m)
                        protected = {**fixed, **protected}
                        assert not _strict_extension_fits(plan, protected, locks, nodes, proportional_quota)
                        assert _strict_extension_fits(plan, protected, normalized, nodes, proportional_quota)
                        pins = exception["allocations"]
                        assert pins and pins.keys() <= protected.keys() - locks.keys()
                        for job, old in pins.items():
                            assert old == current[job] == a[job] and protected[job] == old["node"]
                            nid, g = old["node"], old["gpus"]
                            c, m = proportional_quota(nid, g)
                            assert old["rho"] + 1e-9 >= rho(job, g, c, m)
                            assert old["cpu"] <= response.data["cpu_axis"][-1]*g + 1e-7
                            assert old["ram"] <= response.data["ram_axis"][-1]*g + 1e-7
                            excess = {f: sum(hold[f] - normalized[k][f] for k, hold in locks.items()
                                             if hold["node"] == nid) for f in ("cpu", "ram")}
                            assert (excess["cpu"] > 1e-7 and old["cpu"] + 1e-7 < c
                                    or excess["ram"] > 1e-7 and old["ram"] + 1e-7 < m)
                        counters["retained_quota_fallback_rounds"] += 1
                        counters["retained_quota_fallback_jobs"] += len(pins)
                    initial = meta["initial_after_fixed"]
                    projected = {nid: (v["projected_cpu_pressure"], v["projected_ram_pressure"], v["free_gpu"])
                                 for nid,v in initial.items()}
                    partial = dict(meta["protected"])
                    for item in meta["jobs"]:
                        job = item["job_id"]
                        assert item["placement_after_identity"] == a[job]["node"]
                        if item["event"] == "in_place_reconfigure":
                            assert current[job]["node"] == item["selected_node"] == a[job]["node"]
                            continue
                        possible = [opt for opt in item["candidates"] if opt["legal"]]
                        assert item["legal_candidates"] == len(possible)
                        if label == "RA2" and not item["fallback"]:
                            assert meta["shortlist_size"] == 3
                            shortlist = sorted(possible, key=lambda opt: opt["pressure_rank"])[:3]
                            assert {o["node"] for o in shortlist} == {o["node"] for o in possible if o["shortlisted"]}
                            for option in shortlist:
                                nid = option["node"]
                                local = {j for j, n in partial.items() if n == nid}
                                for kind, members in (("trial_before", local), ("trial_after", local | {job})):
                                    trial = option[kind]
                                    alloc = trial["allocations"]
                                    check_alloc(alloc, {j: plan[j] for j in members},
                                                {j: locks[j] for j in members & locks.keys()})
                                    assert all(a["node"] == nid for a in alloc.values())
                                    rates = {j: row["placement_raw_rates"][j] for j in members}
                                    assert trial["rate"] == rates
                                    costs_by_job = score(alloc, current, locks, remaining, apps, costs, seen)["jobs"]
                                    assert trial["delay"] == {j: t["delay"] for j, t in costs_by_job.items()}
                                    close(trial["goodput"], sum(rates[j] * alloc[j]["rho"] for j in members))
                                    close(trial["net_goodput"], sum(rates[j] * t["contribution"] for j, t in costs_by_job.items()))
                                gross = option["trial_after"]["goodput"] - option["trial_before"]["goodput"]
                                net = option["trial_after"]["net_goodput"] - option["trial_before"]["net_goodput"]
                                close(option["delta_goodput"], gross)
                                close(option["delta_net_goodput"], net)
                                raw_rank = option["pressure_rank"]
                                assert option["rank"] == [-round(net, 12), -round(gross, 12), *raw_rank[1:5], raw_rank[0], nid]
                            possible = shortlist
                        best = min(possible, key=lambda opt: opt["rank"])
                        assert best["node"] == item["selected_node"] == candidate["mapping_before"][job]["node"]
                        if item["event"] == "required_replacement":
                            assert item["original_node_failure"] and job in current
                        for opt in item["candidates"]:
                            nid = opt["node"]
                            assert tuple(opt["before"]) == projected[nid][:2] and opt["free_gpu"] == projected[nid][2]
                            c = item["reference"]["cpu_reference_total"] / nodes[nid]["cpu"]
                            m = item["reference"]["ram_reference_total"] / nodes[nid]["ram"]
                            close(opt["after"][0], opt["before"][0]+c)
                            close(opt["after"][1], opt["before"][1]+m)
                        projected[best["node"]] = (*best["after"], best["free_gpu_after"])
                        partial[job] = best["node"]
                    for nid, state in meta["nodes"].items():
                        c, m, g = projected[nid]
                        close(c, state["projected_cpu_pressure"])
                        close(m, state["projected_ram_pressure"])
                        assert g == state["free_gpu"]
                        pressure_csv.writerow(dict(round=rid, time=now, node=nid,
                            cpu_pressure_before=initial[nid]["projected_cpu_pressure"],
                            ram_pressure_before=initial[nid]["projected_ram_pressure"],
                            cpu_pressure_after=c, ram_pressure_after=m,
                            free_gpu_before=initial[nid]["free_gpu"], free_gpu_after=g))
                assert _stable(candidate["mapping_before"], groups, preserved, current, locks,
                               remaining, apps, costs, seen) == a
                independently = score(a, current, locks, remaining, apps, costs, seen)
                for key in ("phi", "total_delay", "total_new_cost", "changes"):
                    close(independently[key], candidate["score"][key], key)
                if label in ("P", "F"):
                    assert all(a[j]["node"] == p["node"] for j,p in plan.items())
                if winner is None or _better(independently, winner[1]):
                    winner = (candidate, independently)
            assert winner is not None
            candidate, independently = winner
            assert candidate["label"] == row["selection"]["selected"] and candidate["allocations"] == row["allocations"]
            f = next((c for c in candidates if c["label"] == "F"), None)
            if f is not None:
                assert independently["phi"] + 1e-9 >= f["score"]["phi"]
            if plan:
                selected[candidate["label"]] += 1
                for key in ("decision_seconds", "gpu_stage_seconds", "reference_seconds", "commit_seconds"):
                    duration[key].append(row[key])
            if candidate["label"] in ("RA", "RA2"):
                placements.update(candidate["ra"]["counts"])
                for item in candidate["ra"]["jobs"]:
                    placements["destination_" + classes.get(item["placement_after_identity"], "unspecified")] += 1
            allocation = row["allocations"]
            used = check_alloc(allocation, plan, locks)
            changes = {e["job"]: e for e in row["transitions"]}
            assert len(changes) == len(row["transitions"])
            for job in current.keys() | plan.keys():
                a = allocation.get(job)
                pred = prediction(job, a, current, locks, remaining, apps, costs, seen)
                assert pred == row["commit_predictions"][job]
                if pred["kind"] not in ("unchanged", "locked"):
                    event = changes.pop(job)
                    assert (event["old"], event["new"], event["kind"]) == (current.get(job), a, pred["kind"])
                    close(event["cost"], pred["new_cost"])
                    counters["transition_" + pred["kind"]] += 1
                rem[job] = pred["delay"]
            assert not changes
            seen.update(plan)
            assert {e["job"] for e in row["executions"]} == set(plan)
            for event in row["executions"]:
                job = event["job"]
                s = stats[job]
                a = allocation[job]
                g = a["gpus"]
                assert s["completion"] is None and now >= s["arrival"] and event["start"] == now
                assert a == event["allocation"] and event["end"] <= now + row["interval"]
                close(s["progress"], event["progress_before"])
                recovery = min(row["interval"], rem[job])
                close(recovery, event["recovery"])
                rem[job] -= recovery
                close(rem[job], event["rescale_remaining"])
                last_t, last_progress = now + recovery, s["progress"]
                train = 0.
                for index, seg in enumerate(event["segments"]):
                    close(last_t, seg["start"])
                    close(last_progress, seg["before"])
                    close(seg["rho"], a["rho"])
                    if index == 0:
                        assert seg["atomic_bsz"] == plan[job]["atomic_bsz"] and seg["accum_steps"] == plan[job]["accum_steps"]
                    expected = seg["raw_rate"] * seg["rho"] * seg["seconds"]
                    tolerance = (0.500001 * seg["raw_rate"] * seg["rho"] if seg["rounding"] else 0.) + 1e-6
                    assert abs(seg["after"] - seg["before"] - expected) <= tolerance
                    train += seg["seconds"]
                    last_t += seg["seconds"]
                    last_progress = seg["after"]
                close(last_t, event["end"])
                close(last_progress, event["progress_after"])
                close(train, event["training"])
                stat = (train * g, recovery * g, row["interval"] * g)
                for value,k,f in zip(stat, ("used_gpu_seconds","recovery_gpu_seconds","allocated_gpu_seconds"),
                                     ("gpu_training","gpu_recovery","gpu_allocated")):
                    close(value, event[k])
                    s[f] += value
                s.update(progress=last_progress, completion=event["completion_time"])
                s["training"] += train
                s["recovery"] += recovery
            last = allocation
            by_node = defaultdict(list)
            for a in allocation.values():
                by_node[a["node"]].append(a)
            for nid, (gpu, cpu, ram) in used.items():
                for i, value in enumerate((gpu, cpu, ram)):
                    close(value, row["node_usage"][nid][i])
                    normalized_gpu_area[i] += value * row["interval"]
                n = nodes[nid]
                dc = [a["cpu"] - a["gpus"] / n["gpus"] * n["cpu"] for a in by_node[nid]]
                dm = [a["ram"] - a["gpus"] / n["gpus"] * n["ram"] for a in by_node[nid]]
                cpu_back, cpu_add = -sum(min(x, 0) for x in dc), sum(max(x, 0) for x in dc)
                ram_back, ram_add = -sum(min(x, 0) for x in dm), sum(max(x, 0) for x in dm)
                raw_rho = sum(a["rho"] for a in by_node[nid])
                pressure_delta["cpu"] += cpu_add - cpu_back
                pressure_delta["ram"] += ram_add - ram_back
                pressure_delta["rho"] += raw_rho
                node_csv.writerow(dict(round=rid, time=now, node=nid, gpus=gpu, cpu=cpu, ram=ram,
                    sum_rho=raw_rho, cpu_reclaimed=cpu_back, ram_reclaimed=ram_back,
                    cpu_added=cpu_add, ram_added=ram_add))

    complete = [s for s in stats.values() if s["completion"] is not None]
    assert len(complete) == term["completed"] and counters["rounds"] == term["rounds"]
    all_done = len(complete) == len(stats)
    assert all_done == (term["status"] == "ALL_COMPLETE")
    for s in stats.values():
        end = s["completion"] if s["completion"] is not None else term["simulated_seconds"]
        accounted = max(0., end - s["arrival"])
        s["waiting"] = accounted - s["training"] - s["recovery"]
        assert s["waiting"] >= -1e-7
        if s["completion"] is not None:
            s["jct"] = accounted
        if s["training"]:
            s["training_goodput"] = s["progress"] / s["training"]
    with (directory / "per_job.csv").open("w", newline="", encoding="utf8") as jf:
        writer(jf, tuple(next(iter(stats.values())))).writerows(stats.values())

    def dist(values):
        if not values:
            return {}
        return dict(mean=float(np.mean(values)), p50=float(np.quantile(values,.5)), p95=float(np.quantile(values,.95)),
                    p99=float(np.quantile(values,.99)), max=max(values))

    makespan = (max(s["completion"] for s in complete) - min(s["arrival"] for s in stats.values())
                if all_done else None)
    metrics = {field: sum(s[field] for s in stats.values()) for field in
               ("gpu_training", "gpu_recovery", "gpu_allocated", "progress")}
    simulated = term["simulated_seconds"]
    close(metrics["gpu_allocated"], normalized_gpu_area[0])
    assert metrics["gpu_training"] + metrics["gpu_recovery"] <= metrics["gpu_allocated"] + 1e-6
    total_gpu = sum(n["gpus"] for n in nodes.values())
    utilization = {name: metrics[name] / (total_gpu * simulated) if simulated else None
                   for name in ("gpu_training", "gpu_recovery", "gpu_allocated")}
    result = dict(audit="PASS", method=start["method"], status=term["status"], total=len(stats),
                  completed=len(complete), completion_rate=len(complete)/len(stats), rounds=term["rounds"],
                  jct=dist([s["jct"] for s in complete]) if all_done else None, makespan=makespan,
                  aggregate_goodput=metrics["progress"]/simulated if simulated else None,
                  accounting=metrics, gpu_utilization=utilization, pressure=pressure_delta,
                  placement_counts=placements, candidate_selected=selected, candidate_failures=failures,
                  timings={k:dist(v) for k,v in duration.items()}, counters=counters,
                  wall_seconds=term["wall_seconds"], peak_rss_bytes=term["peak_rss_bytes"])
    dump(directory / "summary.json", result)
    dump(directory / "audit_hashes.json", {name: sha(directory / name)
         for name in ("summary.json","node_resources.csv","ra_pressure.csv","per_job.csv")})
    return result
