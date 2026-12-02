"""Recompute all diagnostics, without running the simulator, using the standard library."""

import csv
import math
from statistics import fmean

from run_seeds import BASE, HERE, LOGS, NEW, OLD, ROOT, VARIANTS, old_path, read_json, save_json, sha, verify


def read_csv(path):
    with path.open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


def save_csv(name, rows):
    with (HERE / name).open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def close(actual, expected):
    if not math.isclose(actual, expected, rel_tol=1e-10, abs_tol=1e-10):
        raise ValueError(f"{actual} != {expected}")


def summarize(seed, variant, provenance, receipt):
    old = seed == OLD
    folder = old_path(variant) if old else HERE / "raw" / str(seed) / variant
    record = read_json(folder / "run.json")
    if old:
        for name in ("run.json", *LOGS):
            path = folder / name
            verify(path, receipt[path.relative_to(ROOT).as_posix()])
    else:
        if (record["seed"], record["variant"], record["input_sha256"], record["binary_sha256"]) != (
                seed, variant, provenance["input_sha256"][str(seed)], provenance["binary_sha256"]):
            raise ValueError(folder)
        for name in LOGS:
            verify(folder / name, record["outputs"][name])
    agents = read_csv(folder / "individuals.csv")
    frames = read_csv(folder / "frames.csv")
    last = frames[-1]
    assert len(frames) == 3000 and float(last["t"]) == 300 and int(last["requests_due"]) == 900
    assert all(r["support"] == "0" and r["direction"] == "0" for r in agents)
    assert {int(r["id"]) for r in agents} == set(range(len(agents)))
    admitted = len(agents)
    arrived = sum(int(r["arrived"]) for r in agents)
    assert (admitted, arrived, admitted - arrived) == tuple(int(last[k]) for k in ("admitted", "arrived", "n"))
    eligible = {}
    for r in agents:
        added, end, dist = (float(r[k]) for k in ("added", "end", "dist"))
        if r["arrived"] == "1" and added > 50 and end < 300:
            assert end > added and dist > 0
            eligible[int(r["id"])] = (dist, end - added)
    assert eligible
    summary = dict(seed=seed, variant=variant, admitted=admitted, arrived=arrived,
                   censored=admitted-arrived, eligible=len(eligible),
                   mean_distance_m=fmean(d for d, t in eligible.values()),
                   mean_time_s=fmean(t for d, t in eligible.values()),
                   mean_individual_speed_mps=fmean(d/t for d, t in eligible.values()))
    return summary, eligible


def compare(seed, variant, runs):
    baseline = BASE[variant]
    aug, a = runs[variant]
    ref, b = runs[baseline]
    common = sorted(a.keys() & b.keys())
    difference = aug["mean_time_s"] - ref["mean_time_s"]
    row = dict(seed=seed, variant=variant, baseline=baseline,
               delta_mean_time_s=difference, delta_mean_distance_m=aug["mean_distance_m"]-ref["mean_distance_m"],
               delta_mean_individual_speed_mps=aug["mean_individual_speed_mps"]-ref["mean_individual_speed_mps"],
               delta_total_arrived=aug["arrived"]-ref["arrived"], delta_eligible=aug["eligible"]-ref["eligible"],
               both_eligible=len(common), enhanced_only_eligible=len(a)-len(common),
               baseline_only_eligible=len(b)-len(common))
    within, a_composition, b_composition, distance_term, pace_term, paired_dist = [None]*6
    if common:
        paired_dist = fmean(a[i][0] - b[i][0] for i in common)
        within = fmean(a[i][1] - b[i][1] for i in common)
        a_composition = aug["mean_time_s"] - fmean(a[i][1] for i in common)
        b_composition = fmean(b[i][1] for i in common) - ref["mean_time_s"]
        d_parts, p_parts = [], []
        for i in common:
            da, ta = a[i]
            db, tb = b[i]
            pa, pb = ta / da, tb / db
            d_parts.append((da-db) * (pa+pb)/2)
            p_parts.append((pa-pb) * (da+db)/2)
            close(d_parts[-1] + p_parts[-1], ta-tb)
        distance_term, pace_term = fmean(d_parts), fmean(p_parts)
        close(distance_term + pace_term, within)
        close(a_composition + within + b_composition, difference)
    row.update(common_delta_distance_m=paired_dist, common_delta_time_s=within,
               enhanced_composition_s=a_composition, baseline_composition_s=b_composition,
               common_distance_term_s=distance_term, common_pace_term_s=pace_term)
    return row


def by_variant(deltas):
    summaries = []
    for variant in BASE:
        group = [r for r in deltas if r["variant"] == variant]
        assert [r["seed"] for r in group] == list(NEW)
        times = [r["delta_mean_time_s"] for r in group]
        summary = dict(variant=variant, baseline=BASE[variant], n_seeds=len(times),
                       time_negative=sum(t < 0 for t in times), time_zero=times.count(0),
                       time_positive=sum(t > 0 for t in times),
                       min_delta_time_s=min(times), mean_delta_time_s=fmean(times), max_delta_time_s=max(times))
        for name in ("delta_mean_distance_m", "delta_mean_individual_speed_mps", "delta_total_arrived",
                     "delta_eligible", "both_eligible", "common_delta_time_s", "common_distance_term_s",
                     "common_pace_term_s", "enhanced_composition_s", "baseline_composition_s"):
            values = [r[name] for r in group if r[name] is not None]
            summary["seed_mean_" + name] = fmean(values) if values else None
        summaries.append(summary)
    return summaries


def main():
    receipt = read_json(ROOT / "freeze/blind.json")["files"]
    provenance = read_json(HERE / "provenance.json")
    verify(HERE / "protocol.md", provenance["protocol_sha256"])
    frozen_table = ROOT / "runs/blind/tables/table1_ut_one.csv"
    verify(frozen_table, receipt[frozen_table.relative_to(ROOT).as_posix()])
    frozen = {r["variant"]: r for r in read_csv(frozen_table)}
    old_files, new_files = [], []
    for seeds, prefix, manifest_files in (((OLD,), "original", old_files), (NEW, "new", new_files)):
        configurations, deltas = [], []
        for seed in seeds:
            runs = {v: summarize(seed, v, provenance, receipt) for v in VARIANTS}
            configurations.extend(s for s, e in runs.values())
            deltas.extend(compare(seed, v, runs) for v in BASE)
            if seed == OLD:
                for v, (summary, _) in runs.items():
                    for key, orig_key in (("eligible","NrAgents"), ("admitted","admitted"), ("arrived","arrived"),
                                          ("censored","censored"), ("mean_distance_m","Dist_mean"),
                                          ("mean_time_s","Time_mean"), ("mean_individual_speed_mps","AvgSpeed_mean")):
                        close(summary[key], float(frozen[v][orig_key]))
        for kind, rows in (("configurations", configurations), ("differences", deltas)):
            name = prefix + "_" + kind + ".csv"
            save_csv(name, rows)
            manifest_files.append(name)
        if prefix == "new":
            save_csv("five_seed_summary.csv", by_variant(deltas))
            manifest_files.append("five_seed_summary.csv")
    old_replay = HERE / "raw" / str(OLD) / "std"
    replay = {name: verify(old_replay / name, sha(old_path("std") / name))
              for name in LOGS if name != "timing.csv"}
    files = ["protocol.md", "run_seeds.py", "analyze.py", "provenance.json", *old_files, *new_files]
    save_json(HERE / "verification.json",
              dict(original_standard_replay_sha256=replay, original_table_rows_verified=len(VARIANTS),
                   n_new_runs=len(NEW)*len(VARIANTS), n_new_contrasts=len(NEW)*len(BASE),
                   sha256={name: sha(HERE / name) for name in files}))


if __name__ == "__main__":
    main()
