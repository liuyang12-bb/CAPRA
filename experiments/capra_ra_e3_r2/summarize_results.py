"""Collect complete endpoints, certified prefixes, and fixed-state comparisons."""
import argparse
from collections import Counter
import csv
import gzip
import json
from statistics import mean

from capra.runner_v2 import dump, sha

from matrix import HERE, METHODS, PRESSURES, ROOT, SEEDS, read


def table(path, rows):
    with path.open("w", encoding="utf8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=rows[0])
        writer.writeheader()
        writer.writerows(rows)


def number(value, key):
    return (value or {}).get(key)


def placement_metrics(raw):
    reasons, destinations = Counter(), Counter()
    legal = []
    counts = Counter()
    with gzip.open(raw / "events.jsonl.gz", "rt", encoding="utf8") as ledger:
        for row in map(json.loads, ledger):
            if not row["plan"]:
                continue
            counts["decisions"] += 1
            candidate = next(c for c in row["selection"]["candidates"] if c["label"] == row["selection"]["selected"])
            meta = candidate.get("ra")
            if meta is None:
                continue
            counts["feasible_ra_rounds"] += 1
            for item in meta["jobs"]:
                legal.append(item["legal_candidates"])
                reasons[item["decision_reason"]] += 1
                if item["event"] == "in_place_reconfigure":
                    continue
                destinations[item["placement_after_identity"]] += 1
                chosen = next(n for n in item["candidates"] if n["node"] == item["selected_node"])
                rank = chosen.get("pressure_rank", chosen["rank"])
                counts["stranded_gpu_slots_at_placement"] += rank[1]
                pressure_best = min((n for n in item["candidates"] if n["legal"]),
                                    key=lambda n: n.get("pressure_rank", n["rank"]))
                counts["changed_from_pressure_rank"] += pressure_best["node"] != chosen["node"]
    return dict(counts), reasons, destinations, mean(legal) if legal else None


def node_ledger(raw):
    sums = Counter()
    columns = ("cpu", "ram", "sum_rho", "cpu_reclaimed", "ram_reclaimed", "cpu_added", "ram_added")
    with (raw / "node_resources.csv").open(newline="", encoding="utf8") as stream:
        for row in csv.DictReader(stream):
            sums.update({key: float(row[key]) for key in columns})
            sums["node_rounds"] += 1
    return dict(sums)


def collect():
    rows, diagnostics = [], []
    for path in sorted((HERE / "runs").glob("*/*/*/result.json")):
        r = read(path)
        raw = path.parent / "raw"
        placements, reasons, destinations, average_legal = placement_metrics(raw)
        complete = r["status"] == "ALL_COMPLETE" and r["completed"] == 80
        timings = r["timings"]
        candidates = r["candidate_selected"]
        counts = r["counters"]
        quota = read(raw / "summary.json")["pressure"]
        node_totals = node_ledger(raw)
        certificate = raw / "certificate.json"
        is_ra = r["label"].startswith("RA-")
        possible = placements.get("feasible_ra_rounds", 0)
        decisions = placements.get("decisions", 0) + int(certificate.exists())
        rows.append(dict(pressure=path.parents[2].name,
             seed=r["trace_seed"], method=r["label"], status=r["status"], completed=r["completed"],
             mean_jct=number(r["jct"], "mean"), p50_jct=number(r["jct"], "p50"),
             p95_jct=number(r["jct"], "p95"), p99_jct=number(r["jct"], "p99"), makespan=r["makespan"],
             aggregate_goodput=r["aggregate_goodput"] if complete else None,
             audited_prefix_goodput=r["aggregate_goodput"] if not complete else None,
             training_gpu_s=r["accounting"]["gpu_training"], recovery_gpu_s=r["accounting"]["gpu_recovery"],
             allocated_gpu_s=r["accounting"]["gpu_allocated"], migrations=counts.get("transition_migration", 0),
             mean_cpu_per_node_round=node_totals["cpu"]/node_totals["node_rounds"],
             mean_ram_per_node_round=node_totals["ram"]/node_totals["node_rounds"],
             mean_rho_per_node_round=node_totals["sum_rho"]/node_totals["node_rounds"],
             cpu_reclaimed_sum=node_totals["cpu_reclaimed"], ram_reclaimed_sum=node_totals["ram_reclaimed"],
             cpu_added_sum=node_totals["cpu_added"], ram_added_sum=node_totals["ram_added"],
             ra_unnecessary_migrations=r["placement_counts"].get("unnecessary_migrations") if is_ra else None,
             required_replacements=r["placement_counts"].get("required_replacements") if is_ra else None,
             ra_fallbacks=r["placement_counts"].get("fallback") if is_ra else None,
             retained_quota=counts.get("retained_quota_fallback_jobs", 0),
             ra_feasible_decision_fraction_observed=possible/decisions if is_ra and decisions else None,
             mean_legal_nodes=average_legal, pressure_rank_overrides=placements.get("changed_from_pressure_rank", 0) if is_ra else None,
             stranded_gpu_slots=placements.get("stranded_gpu_slots_at_placement", 0) if is_ra else None,
             selected_F=candidates.get("F", 0), selected_K=candidates.get("K", 0),
             selected_RA=candidates.get("RA", 0), selected_RA2=candidates.get("RA2", 0),
             decision_p50=number(timings.get("decision_seconds"), "p50"),
             decision_p95=number(timings.get("decision_seconds"), "p95"),
             decision_p99=number(timings.get("decision_seconds"), "p99"),
             r2_sort_p95=number(timings.get("RA2_sort_seconds"), "p95"),
             r2_filter_p95=number(timings.get("RA2_filter_seconds"), "p95"),
             allocator_p95=number(timings.get("RA2_allocator_seconds" if r["label"]=="RA-R2" else "RA_allocator_seconds"), "p95"),
             phi_p95=number(timings.get("RA2_phi_seconds" if r["label"]=="RA-R2" else "RA_phi_seconds"), "p95"),
             trial_scoring_p95=number(timings.get("RA2_node_goodput_score_seconds"), "p95")))
        diagnostics.append(dict(cell=path.parent.relative_to(HERE).as_posix(), reasons=reasons,
             physical_destinations=destinations, pressure_accounting=quota, node_ledger=node_totals, status=r["status"],
             terminal_certificate=read(certificate) if certificate.exists() else None))
    return rows, diagnostics


def paired_holdouts(rows):
    complete = {(r["pressure"], r["seed"], r["method"]): r for r in rows if r["mean_jct"] is not None}
    pairs, summary = [], []
    for p in PRESSURES:
        for method, control in (("FK", "P"), ("RA-R1", "FK"), ("RA-R2", "FK"), ("RA-R2", "RA-R1")):
            differences = []
            for seed in SEEDS:
                left = complete.get((p, seed, method))
                right = complete.get((p, seed, control))
                if left is None or right is None:
                    continue
                contrast = {key: 100*(1-left[key]/right[key])
                            for key in ("mean_jct", "p50_jct", "p95_jct", "p99_jct", "makespan")}
                pairs.append(dict(pressure=p, seed=seed, method=method, control=control, **contrast))
                differences.append(contrast["mean_jct"])
            summary.append(dict(pressure=p, method=method, control=control, pairs=len(differences),
                                mean_jct_improvement=mean(differences) if differences else None,
                                lower_mean_jct=sum(d>0 for d in differences)))
    return pairs, summary


def verify_matrix(rows):
    freeze = read(HERE / "study_freeze.json")
    for group in ("inputs", "code"):
        for name, digest in freeze[group].items():
            assert sha(ROOT / name) == digest, name
    expected = {(p, seed, label) for p in PRESSURES for seed in (0, *SEEDS) for label in METHODS}
    assert len(rows) == len(expected) == 60
    assert {(r["pressure"], r["seed"], r["method"]) for r in rows} == expected
    hashes = 0
    for p, seed, label in expected:
        trace = "original" if seed == 0 else f"holdout-{seed}"
        cell = HERE / "runs" / p / trace / label
        raw = cell / "raw"
        result = read(cell / "result.json")
        start = read(raw / "start.json")
        assert result["audit"] == "PASS" and result["status"] == read(raw / "termination.json")["status"]
        assert result["total"] == 80 and start["method"] == METHODS[label] and start["jobs"] == 80
        assert all(start[field + "_sha256"] == freeze["inputs"][start[field]] for field in ("input", "cluster", "responses"))
        assert start["horizon"] == 180 and start["interval"] == 60
        assert result["status"] != "ALL_COMPLETE" or result["completed"] == 80
        for ledger in ("output_hashes.json", "audit_hashes.json"):
            for name, digest in read(raw / ledger).items():
                assert sha(raw / name) == digest, (cell, name)
                hashes += 1
    return dict(status="PASS", expected=len(expected), observed=len(rows), verified_result_hashes=hashes,
                verified_frozen_hashes=sum(len(freeze[k]) for k in ("inputs", "code")),
                terminal_status=Counter(r["status"] for r in rows))


def summarize_replay(pressure):
    with (HERE / "same_state" / f"{pressure}.csv").open(encoding="utf8", newline="") as stream:
        rows = list(csv.DictReader(stream))
    pairs = [(row, "RA-R1") for row in rows if row["RA-R1_status"]==row["RA-R2_status"]=="FEASIBLE"]
    fk_pairs = [(row, "FK") for row in rows if row["RA-R2_status"]=="FEASIBLE"]
    contrasts = {}
    for name, observed in (("R2_vs_R1", pairs), ("R2_vs_FK", fk_pairs)):
        deltas = {key: [float(r[f"RA-R2_{key}"])-float(r[f"{control}_{key}"]) for r, control in observed]
                  for key in ("rho", "goodput", "net_goodput", "phi", "delay")}
        contrasts[name] = dict(pairs=len(observed), metrics={key: dict(mean=mean(v) if v else None,
                         rises=sum(x>1e-9 for x in v), falls=sum(x< -1e-9 for x in v)) for key,v in deltas.items()})
    return dict(states=len(rows), comparable_changed_nodes=sum(int(r["changed_ra_nodes"] or 0)>0 for r in rows),
                r1_status=Counter(r["RA-R1_status"] for r in rows), r2_status=Counter(r["RA-R2_status"] for r in rows),
                contrasts=contrasts)


def figures(rows, out):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.lines import Line2D

    fig, axes = plt.subplots(1, 2, figsize=(10, 4), layout="constrained")
    for ax, pressure in zip(axes, PRESSURES):
        for index, label in enumerate(METHODS):
            cases = [r for r in rows if r["pressure"] == pressure and r["method"] == label]
            complete = [r for r in cases if r["mean_jct"] is not None]
            holdouts = [r for r in complete if r["seed"] != 0]
            ax.scatter([index]*len(holdouts), [r["mean_jct"]/3600 for r in holdouts], color="#28668b")
            originals = [r for r in complete if r["seed"] == 0]
            ax.scatter([index]*len(originals), [r["mean_jct"]/3600 for r in originals], marker="D", color="#db7b27")
            if cases and not complete:
                ax.text(index, .09, f"0/{len(cases)} complete", transform=ax.get_xaxis_transform(),
                        ha="center", fontsize=8)
        ax.set_xticks(range(len(METHODS)), ["SIA-P", *list(METHODS)[1:]])
        ax.set_xlim(-.5, len(METHODS)-.5)
        ax.set_ylabel("Average JCT (hours)")
        ax.set_title(pressure)
    axes[-1].legend(handles=[Line2D([], [], marker="D", linestyle="none", color="#db7b27", label="Original W4"),
                             Line2D([], [], marker="o", linestyle="none", color="#28668b", label="Holdout")])
    fig.savefig(out / "dynamic_jct.png", dpi=175)
    plt.close(fig)

    if all((HERE / "same_state" / f"{p}.csv").exists() for p in PRESSURES):
        fig, axes = plt.subplots(1, 2, figsize=(10, 4), layout="constrained")
        for ax, pressure in zip(axes, PRESSURES):
            with (HERE / "same_state" / f"{pressure}.csv").open(encoding="utf8", newline="") as stream:
                cases = list(csv.DictReader(stream))
            for control, color in (("RA-R1", "#28668b"), ("FK", "#db7b27")):
                paired = [(int(r["round"]), float(r["RA-R2_net_goodput"])-float(r[f"{control}_net_goodput"]))
                          for r in cases if r["RA-R2_status"] == r[f"{control}_status"] == "FEASIBLE"]
                if paired:
                    x, y = zip(*paired)
                    ax.scatter(x, y, color=color, alpha=.5, s=7, label=f"R2 vs {control}")
            ax.axhline(0., color="#65717a", linewidth=.8)
            ax.set_title(pressure)
            ax.set_xlabel("Original FK decision round")
            ax.set_ylabel("Net Goodput delta (progress/s)")
            ax.legend()
        fig.savefig(out / "same_state_net_goodput.png", dpi=175)
        plt.close(fig)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--require-all", action="store_true")
    args = parser.parse_args()
    dst = HERE / "results"
    dst.mkdir(exist_ok=True)
    rows, placement = collect()
    if args.require_all:
        dump(dst / "matrix_integrity.json", verify_matrix(rows))
    table(dst / "conditions.csv", rows)
    dump(dst / "placement.json", placement)
    pairs, pair_summary = paired_holdouts(rows)
    if pairs:
        table(dst / "holdout_pairs.csv", pairs)
    dump(dst / "holdout_pair_summary.json", pair_summary)
    report = {p: summarize_replay(p) for p in PRESSURES if (HERE / "same_state" / f"{p}.csv").exists()}
    dump(dst / "same_state_summary.json", report)
    figures(rows, dst)
    print("Observed", len(rows), dict(Counter(row["status"] for row in rows)), flush=True)
