"""Summarize one blind simulation per scene and variant, without reference results."""

import argparse
import json
import math
from dataclasses import dataclass
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.collections import LineCollection, PatchCollection
from matplotlib.lines import Line2D
from matplotlib.patches import Circle, Patch, Polygon
import numpy as np
import pandas as pd
from scipy.stats import t as student_t


NAMES = {
    "ca": "CA-Only", "std": "Standard", "std20": "Standard+2.0",
    "std05": "Standard+0.5", "std01s": "Standard+0.1+Strict",
    "streams": "Streams", "streams20": "Streams+2.0", "streams05": "Streams+0.5",
    "streams01s": "Streams+0.1+Strict", "complete": "Complete+Strict",
}
UT = {"ut_one": "One-way UTurn", "ut_two": "Two-way UTurn", "ut_guide": "Guided two-way UTurn"}
CIRCLE = [("circle", v) for v in ("ca", "std", "std05")] + [("circle_guide", "std")]
DEMO = [("demo", v) for v in ("ca", "std", "std20")]
CONTROLS = {"std20": "std", "std05": "std", "std01s": "std", "streams20": "streams",
            "streams05": "streams", "streams01s": "streams", "complete": "std"}
METRICS = ("Dist", "Time", "AvgSpeed", "SlowTime")
FIELDS = {
    "individuals": "id added end arrived dist slow support",
    "frames": "t n arrived total_dist", "trace": "t id x y arrived",
    "events": "t id x y kind", "timing": "step us_per_agent_frame",
}
BLUE, ORANGE, PURPLE, GREEN = "#0072B2", "#D55E00", "#945A99", "#00876D"
GEOMETRY, WALL = "#EFF1F2", "#52616A"


@dataclass
class Run:
    individuals: pd.DataFrame
    frames: pd.DataFrame
    trace: pd.DataFrame
    events: pd.DataFrame
    timing: pd.DataFrame


def load_run(directory):
    tables = {}
    for name, fields in FIELDS.items():
        path = directory / f"{name}.csv"
        df = pd.read_csv(path)
        needed = fields.split()
        missing = set(needed) - set(df)
        if missing:
            raise ValueError(f"{path}: missing {sorted(missing)}")
        for col in needed:
            if col == "kind":
                continue
            df[col] = pd.to_numeric(df[col], errors="raise")
            observed = df[col].dropna() if name == "timing" and col == "us_per_agent_frame" else df[col]
            if not np.isfinite(observed.to_numpy(dtype=float)).all():
                raise ValueError(f"{path}: nonfinite {col}")
        for col in ("arrived", "support"):
            if col in df and name != "frames" and not df[col].isin([0, 1]).all():
                raise ValueError(f"{path}: expected 0/1 in {col}")
        tables[name] = df
    run = Run(**tables)
    f, p = run.frames, run.individuals
    if f.empty or f.t.duplicated().any() or not f.t.is_monotonic_increasing:
        raise ValueError(f"{directory}: expected strictly increasing nonempty frame times")
    if (f.n < 0).any() or (f.arrived < 0).any() or not f.arrived.is_monotonic_increasing:
        raise ValueError(f"{directory}: invalid frame counts")
    if p.id.duplicated().any() or (p.end < p.added).any() or (p[["dist", "slow"]] < 0).any().any():
        raise ValueError(f"{directory}: invalid individual histories")
    return run


def main_people(run):
    return run.individuals.loc[run.individuals.support.eq(0)]


def eligible(run):
    if run is None:
        return None
    p = main_people(run)
    p = p.loc[p.arrived.eq(1) & p.added.gt(50) & p.end.lt(300)]
    time = p.end - p.added
    return pd.DataFrame({"Dist": p.dist, "Time": time, "AvgSpeed": p.dist / time.where(time.gt(0)),
                         "SlowTime": p.slow})


def stagnation(frames):
    stop = float(frames.t.iloc[-1])
    start = stop - 30
    window = frames.loc[frames.t.between(start - 1e-8, stop)]
    out = {"window_start": start, "window_end": stop}
    if not math.isclose(window.t.iloc[0], start, abs_tol=1e-8, rel_tol=0):
        return {**out, "window_status": "boundary_unavailable"}
    gain = int(window.arrived.iloc[-1] - window.arrived.iloc[0])
    occupancy = int(window.n.min())
    return {**out, "window_min_n": occupancy, "window_arrivals": gain,
            "stagnation_proxy": int(gain == 0 and occupancy > 0), "window_status": "observed"}


def describe_ut(stage, scene, variant, run, sample):
    out = {"table": stage, "scene": scene, "variant": variant, "label": NAMES[variant],
           "status": "missing_run" if run is None else "observed"}
    if run is None:
        return out
    p = main_people(run)
    out.update(admitted=len(p), arrived=int(p.arrived.sum()), censored=int(p.arrived.eq(0).sum()),
               NrAgents=len(sample), **stagnation(run.frames))
    for metric in METRICS:
        values = sample[metric].dropna()
        out.update({f"{metric}_n": len(values), f"{metric}_mean": values.mean(),
                    f"{metric}_sd": values.std(ddof=1)})
    return out


def test_groups(row, sample, control):
    if sample is None or control is None:
        return {**row, "status": "missing_run"}
    x, y = sample[row["metric"]].dropna(), control[row["metric"]].dropna()
    n, m = len(x), len(y)
    diff = x.mean() - y.mean()
    out = dict(row, n=n, n_control=m, difference=diff)
    if min(n, m) < 2:
        return {**out, "status": "insufficient_n"}
    df = n + m - 2
    variance = ((n - 1)*x.var() + (m - 1)*y.var()) / df
    if variance <= 0 or (x.nunique() == 1 and y.nunique() == 1):
        return {**out, "df": df, "status": "zero_pooled_variance"}
    stat = diff / np.sqrt(variance * (1 / n + 1 / m))
    p = 2 * student_t.sf(abs(stat), df)
    return {**out, "t": stat, "df": df, "p": p, "p_lt_0_001": int(p < .001), "status": "ok"}


def save_csv(rows, path, columns=None):
    df = pd.DataFrame(rows)
    if columns is not None:
        df = df.reindex(columns=columns)
    df.to_csv(path, index=False)
    return df


def ut_tables(runs, dest):
    tests, windows = [], []
    indicators = ["window_start", "window_end", "window_min_n", "window_arrivals", "stagnation_proxy",
                  "window_status"]
    for stage, (scene, title) in enumerate(UT.items(), 1):
        samples = {v: eligible(runs.get((scene, v))) for v in NAMES}
        rows = []
        for v in NAMES:
            obs = describe_ut(stage, scene, v, runs.get((scene, v)), samples[v])
            rows.append(obs)
            windows.append({k: obs.get(k) for k in ["scene", "variant", "status", *indicators]})
            if v not in CONTROLS:
                continue
            base = CONTROLS[v]
            for metric in METRICS:
                row = dict(table=stage, scene=scene, variant=v, control=base, metric=metric,
                           protocol="paper_table_1" if stage == 1 else "exploratory")
                tests.append(test_groups(row, samples[v], samples[base]))
        cols = ["table", "scene", "variant", "label", "status", "admitted", "arrived", "censored",
                "NrAgents", "stagnation_proxy", *[f"{m}_{key}" for m in METRICS for key in ("n", "mean", "sd")]]
        save_csv(rows, dest / f"table{stage}_{scene}.csv", cols)
        markdown_table(rows, tests, dest / f"table{stage}_{scene}.md", stage, title)
    save_csv(tests, dest / "uturn_t_tests.csv", ["table", "scene", "variant", "control", "metric", "protocol",
             "n", "n_control", "difference", "t", "df", "p", "p_lt_0_001", "status"])
    save_csv(windows, dest / "uturn_stagnation.csv")


def markdown_table(rows, tests, path, stage, title):
    significant = {(r["variant"], r["metric"]) for r in tests if r["table"] == stage and r.get("p_lt_0_001")}
    lines = [f"# Table {stage} · {title}", "",
             "| Variant | Eligible | Dist (m) | Time (s) | AvgSpeed (m/s) | SlowTime (s) | Stagnation proxy |",
             "|---|---:|---:|---:|---:|---:|---:|"]
    for row in rows:
        cells = [row["label"], str(row.get("NrAgents", "—"))]
        for m in METRICS:
            n = row.get(f"{m}_n", 0)
            if n == 0:
                cells.append("—")
                continue
            sd = f"{row[f'{m}_sd']:.3f}" if n > 1 else "—"
            flag = " ★" if (row["variant"], m) in significant else ""
            cells.append(f"{row[f'{m}_mean']:.3f} ± {sd}{flag}")
        cells.append(str(row.get("stagnation_proxy", "—")))
        lines.append("| " + " | ".join(cells) + " |")
    lines.extend(["", "Cells show individual mean ± sample SD. A dash marks an unavailable value. "
                  "★ marks a two-sided pooled-variance comparison with p < 0.001. "
                  "The stagnation proxy uses the final 30 s of this run."])
    if stage > 1:
        lines.append("Tests for this table are exploratory.")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def nearest(times, target):
    unique = np.unique(times)
    return float(unique[np.argmin(np.abs(unique - target).round(9))])


def snapshot(run, target):
    """Return metadata and the recorded occupancy, excluding earlier removed people."""
    out = {"requested_t": target}
    if run is None or pd.isna(target):
        return {**out, "status": "missing_run" if run is None else "no_arrival"}, None
    frame_t = nearest(run.frames.t, target)
    frame = run.frames.loc[run.frames.t.eq(frame_t)].iloc[0]
    out.update(frame_t=frame_t, frame_minus_requested=frame_t-target,
               frame_n=int(frame.n), frame_cumulative_arrived=int(frame.arrived))
    if run.trace.empty:
        return {**out, "status": "no_trace"}, None
    trace_t = nearest(run.trace.t, frame_t)
    people = run.trace.loc[run.trace.t.eq(trace_t)]
    out.update(trace_t=trace_t, trace_minus_requested=trace_t-target, dots=len(people),
               arrived_dots=int(people.arrived.sum()), status="observed")
    return out, people


def circle_table(runs, dest):
    rows, snapshots = [], {}
    for scene, v in CIRCLE:
        run = runs.get((scene, v))
        row = dict(scene=scene, variant=v)
        last = np.nan
        if run is not None:
            people = main_people(run)
            arrivals = people.loc[people.arrived.eq(1), "end"]
            last = arrivals.max()
            stop = run.frames.t.iloc[-1]
            row.update(admitted=len(people), arrived=len(arrivals), censored=len(people)-len(arrivals),
                       arrival_fraction=len(arrivals)/len(people) if len(people) else np.nan,
                       first_arrival=arrivals.min(), last_arrival=last, observation_end=stop,
                       seconds_after_last_arrival=stop-last)
        meta, people = snapshot(run, last)
        snapshots[scene, v] = meta, people
        rows.append({**row, **meta})
    save_csv(rows, dest / "circle.csv", ["scene", "variant", "admitted", "arrived", "censored",
             "arrival_fraction", "first_arrival", "last_arrival", "observation_end", "seconds_after_last_arrival",
             "requested_t", "frame_t", "frame_minus_requested", "frame_n", "frame_cumulative_arrived",
             "trace_t", "trace_minus_requested", "dots", "arrived_dots", "status"])
    return snapshots


def demo_tables(runs, dest):
    rows, events, traces = [], [], {}
    for scene, v in DEMO:
        run = runs.get((scene, v))
        if run is None:
            rows.append(dict(scene=scene, variant=v, status="missing_run"))
            continue
        p = main_people(run)
        if len(p) != 1:
            raise ValueError(f"{scene}__{v}: expected one main agent, got {len(p)}")
        main = p.iloc[0]
        changes = run.events.loc[run.events.id.eq(main.id) & run.events.kind.eq("path_change")].copy()
        trace = run.trace.loc[run.trace.id.eq(main.id)].sort_values("t")
        traces[v] = (trace, changes)
        for event in changes.to_dict("records"):
            events.append({"scene": scene, "variant": v, **event})
        time = main.end - main.added
        rows.append(dict(scene=scene, variant=v, main_id=int(main.id), added=main.added, end=main.end,
                         arrived=int(main.arrived), dist=main.dist, observed_time=time, slow=main.slow,
                         avg_speed=main.dist/time if time > 0 else np.nan, path_changes=len(changes),
                         trace_samples=len(trace), status="arrived" if main.arrived else "censored"))
    save_csv(rows, dest / "demo.csv", ["scene", "variant", "main_id", "added", "end", "arrived",
             "dist", "observed_time", "avg_speed", "slow", "path_changes", "trace_samples", "status"])
    cols = ["scene", "variant", "t", "id", "x", "y", "kind", "layer"]
    extra = [key for event in events for key in event if key not in cols]
    save_csv(events, dest / "demo_path_changes.csv", cols + list(dict.fromkeys(extra)))
    return traces


STEPS = ["Spatial index", "Localization", "Visibility", "Perception", "Path following",
         "Following strategy", "Velocity adjustment", "Adjustment strategy", "Collision avoidance",
         "Avoidance strategy", "Contact forces", "Motion update"]
STEP_COLORS = ["#264653", "#7F8F97", "#B5C4C8", "#009E73", "#0072B2", "#56B4E9",
               "#B98113", "#EAC878", "#C66024", "#E8A779", "#825779", "#BF9CBD"]


def timing_table(runs, dest):
    rows = []
    for v in list(NAMES)[1:]:
        run = runs.get(("ut_one", v))
        row = {"scene": "ut_one", "variant": v}
        if run is None:
            rows.append({**row, "status": "missing_run"})
            continue
        timing = run.timing.set_index("step").us_per_agent_frame
        if timing.index.duplicated().any() or not timing.index.isin(range(1, 13)).all() or (timing < 0).any():
            raise ValueError(f"ut_one__{v}: invalid step timing")
        row.update({f"step_{int(step):02d}": value for step, value in timing.items()})
        measured = timing.dropna()
        row.update(measured_steps=len(measured), measured_subtotal_us=measured.sum(min_count=1),
                   total_us=measured.sum() if len(measured) == 12 else np.nan,
                   status="observed" if len(measured) == 12 else "missing_steps")
        rows.append(row)
    return save_csv(rows, dest / "figure10_timing.csv",
                    ["scene", "variant", *[f"step_{s:02d}" for s in range(1, 13)],
                     "measured_steps", "measured_subtotal_us", "total_us", "status"])


def style():
    plt.rcParams.update({"font.size": 9, "axes.titlesize": 10, "axes.titleweight": "bold",
                         "axes.labelsize": 8, "xtick.labelsize": 7, "ytick.labelsize": 7,
                         "legend.fontsize": 8, "axes.edgecolor": "#61717A",
                         "axes.labelcolor": "#384B55", "text.color": "#24363E",
                         "axes.spines.top": False, "axes.spines.right": False, "pdf.fonttype": 42})


def save_figure(fig, dest, name):
    fig.savefig(dest / f"{name}.png", dpi=300, bbox_inches="tight", facecolor="white")
    plt.close(fig)


def map_axes(ax, geometry):
    rings = geometry["rings"]
    outer = np.array(rings[0])
    xmin, ymin = outer.min(axis=0)
    xmax, ymax = outer.max(axis=0)
    # Highlight non-walkable space outside concave boundaries as well as internal obstacles.
    ax.set_facecolor(GEOMETRY)
    for i, ring in enumerate(rings):
        guided = i in geometry.get("guide", [])
        fill = "white" if i == 0 else "#B8DFEF" if guided else WALL
        ax.add_patch(Polygon(ring, closed=True, facecolor=fill, edgecolor=BLUE if guided else WALL,
                             linewidth=.7, zorder=0))
    margin = max(xmax-xmin, ymax-ymin) * .014
    ax.set(xlim=(xmin-margin, xmax+margin), ylim=(ymin-margin, ymax+margin),
           aspect="equal", xlabel="x (m)", ylabel="y (m)")
    ax.tick_params(length=2.5, pad=2)


def disks(ax, data, color, hollow=False):
    circ = [Circle((x, y), .25) for x, y in data[["x", "y"]].itertuples(index=False, name=None)]
    if circ:
        ax.add_collection(PatchCollection(circ, facecolor="none" if hollow else color, edgecolor=color,
                                          linewidth=.8 if hollow else .15, alpha=.9, zorder=4))


def under(ax, label):
    ax.text(.5, -.3, label, ha="center", va="top", transform=ax.transAxes, fontsize=8)


def marker(color, label, hollow=False):
    return Line2D([], [], marker="o", linestyle="none", markerfacecolor="white" if hollow else color,
                  markeredgecolor=color, label=label, markersize=5)


def plot_snapshots(keys, snapshots, geoms, figdir, figure, title, circle=False, runs=None):
    cols = 2 if circle else len(keys)
    fig, axes = plt.subplots(2 if circle else 1, cols, figsize=(7.8, 8.2) if circle else (12.0, 3.7))
    for i, ((scene, v), ax) in enumerate(zip(keys, axes.flat)):
        map_axes(ax, geoms[scene])
        guided = scene.endswith("guide")
        ax.set_title(f"({chr(97+i)}) {NAMES[v]}" + (" · guided" if guided else ""), loc="left")
        meta, dots = snapshots[scene, v]
        if dots is None:
            under(ax, {"no_arrival": "No arrival by the end of the run", "no_trace": "No recorded positions",
                       "missing_run": "Run unavailable"}[meta["status"]])
            continue
        if circle:
            trace = runs[scene,v].trace
            prefix = trace.loc[trace.t.le(meta["trace_t"])]
            paths = [group[["x","y"]].to_numpy() for _,group in prefix.groupby("id",sort=False)]
            ax.add_collection(LineCollection(paths,colors="#447997",linewidths=.45,alpha=.44,zorder=1))
        active = dots.loc[dots.arrived.eq(0)]
        if scene in ("ut_two", "ut_guide"):
            direction = active.get("direction", pd.Series(-1, index=active.index))
            for mask, color in [(direction.eq(0), ORANGE), (direction.eq(1), PURPLE),
                                (~direction.isin([0, 1]), WALL)]:
                disks(ax, active.loc[mask], color)
        else:
            disks(ax, active, BLUE)
        disks(ax, dots.loc[dots.arrived.eq(1)], GREEN, hollow=True)
        if circle:
            under(ax, f"Last arrival {meta['requested_t']:.1f} s · snapshot {meta['trace_t']:.1f} s\n"
                      f"{meta['frame_cumulative_arrived']} arrived · {meta['frame_n']} still present")
        else:
            under(ax, f"Snapshot {meta['trace_t']:.1f} s · {meta['frame_n']} still present")
    dual = any(scene == "ut_two" for scene, v in keys)
    marks = ([marker(ORANGE, "Upper to lower"), marker(PURPLE, "Lower to upper")]
             if dual else [marker(BLUE, "Present agent")])
    if dual and any(snapshots[k][1] is not None and
                    not snapshots[k][1].get("direction", pd.Series([-1])).isin([0, 1]).all() for k in keys):
        marks.append(marker(WALL, "Unknown direction"))
    marks.append(marker(GREEN, "Arrival in this frame", hollow=True))
    if circle:
        marks.append(Line2D([], [], color="#447997", linewidth=1, label="Trajectory to snapshot"))
    if any(scene.endswith("guide") for scene, v in keys):
        marks.append(Patch(facecolor="#B8DFEF", edgecolor=BLUE, label="Right-pass guidance"))
    fig.suptitle(title, fontsize=13, fontweight="bold", y=.99)
    fig.legend(handles=marks, loc="lower center", ncol=len(marks), frameon=False)
    if circle:
        fig.subplots_adjust(top=.93, bottom=.16, hspace=.58, wspace=.24)
    else:
        fig.subplots_adjust(top=.86, bottom=.27, wspace=.21)
    save_figure(fig, figdir, figure)


def read_demo_inputs(path):
    if not path.exists():
        return None
    lines = path.read_text(encoding="utf-8").splitlines()
    _, rings, _, count = map(int, lines[0].split())
    # Line after rings lists the indices of guided obstacles (can be empty).
    data = [list(map(float, line.split()[:8])) for line in lines[2+rings:2+rings+count]]
    return pd.DataFrame(data, columns=["tick", "x", "y", "goal_x", "goal_y", "speed", "fixed", "support"])


def plot_demo(traces, geometry, initial, figdir):
    fig, axes = plt.subplots(1, 3, figsize=(12.0, 3.7))
    for ax, title in zip(axes, ["(a) Initial conditions", "(b) Main-agent paths", "(c) Accepted path changes"]):
        map_axes(ax, geometry)
        ax.set_title(title, loc="left")
    ax = axes[0]
    if initial is not None:
        inputs = initial.loc[initial.tick.eq(0)]
        support = inputs.loc[inputs.support.eq(1)]
        disks(ax, support.loc[support.fixed.eq(1)], PURPLE)
        disks(ax, support.loc[support.fixed.eq(0)], WALL)
        main = inputs.loc[inputs.support.eq(0)]
        disks(ax, main, BLUE)
        ax.scatter(main.goal_x, main.goal_y, marker="*", c=ORANGE, s=43, zorder=6)
    else:
        under(ax, "Initial conditions unavailable")
    colors = {"ca": (PURPLE, ":"), "std": (GREEN, "--"), "std20": (BLUE, "-")}
    path_handles = []
    for v, (trace, _) in traces.items():
        color, line = colors[v]
        h, = axes[1].plot(trace.x, trace.y, color=color, linestyle=line, linewidth=1.4, label=NAMES[v])
        path_handles.append(h)
    if "std20" in traces:
        trace, changes = traces["std20"]
        axes[2].plot(trace.x, trace.y, color=BLUE, linewidth=1)
        axes[2].scatter(changes.x, changes.y, marker="x", c=ORANGE, s=28, linewidths=1.3, zorder=5)
        under(axes[2], f"Standard+2.0 · {len(changes)} path changes")
    else:
        under(axes[2], "Standard+2.0 run unavailable")
    if initial is not None:
        axes[0].legend(handles=[marker(BLUE, "Start"), Line2D([], [], marker="*", color=ORANGE,
            linestyle="none", label="Goal"), marker(PURPLE, "Fixed"), marker(WALL, "Moving")],
            loc="upper center", bbox_to_anchor=(.5, -.32), ncol=2, frameon=False)
    if path_handles:
        axes[1].legend(handles=path_handles, loc="upper center", bbox_to_anchor=(.5, -.32),
                       ncol=2, frameon=False)
    fig.suptitle("Demo · Main-agent navigation", fontsize=13, fontweight="bold")
    fig.subplots_adjust(top=.84, bottom=.31, wspace=.24)
    save_figure(fig, figdir, "figure06_demo")


def plot_timing(data, figdir):
    fig, ax = plt.subplots(figsize=(9.5, 4.7))
    positions = np.arange(len(data))
    bottom = np.zeros(len(data))
    unavailable = []
    for i, (label, c) in enumerate(zip(STEPS, STEP_COLORS), 1):
        if data[f"step_{i:02d}"].isna().all():
            unavailable.append(i)
            continue
        vals = data[f"step_{i:02d}"].fillna(0).to_numpy(dtype=float)
        ax.bar(positions, vals, bottom=bottom, width=.70, color=c, edgecolor="white", linewidth=.3,
               label=f"{i:02d}  {label}", zorder=2)
        bottom += vals
    for pos, status, measured in zip(positions, data.status, data.measured_steps):
        if status == "missing_run" or measured < len(STEPS) - len(unavailable):
            ax.annotate(f"{int(measured)}/12 steps" if status != "missing_run" else "No run", (pos, bottom[pos]),
                        xytext=(0, 2), textcoords="offset points", ha="center", fontsize=6)
    ax.set_xticks(positions, [NAMES[v] for v in data.variant], rotation=29, ha="right")
    ax.set_ylabel("Mean time (µs per agent per frame)")
    ax.set_ylim(bottom=0)
    ax.grid(axis="y", alpha=.2)
    ax.set_title("One-way UTurn · Per-step processing time", loc="left", fontsize=13)
    ax.legend(loc="center left", bbox_to_anchor=(1.01, .5), frameon=False, title="Simulation step")
    if unavailable:
        fig.text(.09, .02, "No separate measurement for steps " + ", ".join(map(str, unavailable))
                 + ". Bars sum measured steps.", fontsize=8)
    fig.subplots_adjust(left=.09, right=.76, bottom=.31, top=.89)
    save_figure(fig, figdir, "figure10_timing")


def environments(geoms, figdir):
    fig, axes = plt.subplots(2, 2, figsize=(8.4, 6.6))
    for ax, (s, title) in zip(axes.flat, [("demo", "Demo"), ("ut_one", "UTurn"),
             ("ut_guide", "UTurn · guided"), ("circle_guide", "Circle · guided")]):
        map_axes(ax, geoms[s])
        ax.set_title(title, loc="left")
    fig.suptitle("Scene geometry", fontsize=13, fontweight="bold", y=.99)
    fig.legend(handles=[Patch(facecolor=WALL, label="Obstacle"),
                        Patch(facecolor="#B8DFEF", edgecolor=BLUE, label="Right-pass guidance")],
               loc="lower center", frameon=False, ncol=2)
    fig.subplots_adjust(wspace=.26, hspace=.42, top=.91, bottom=.12)
    save_figure(fig, figdir, "environments")


def summarize(input_dir, output, scene_dir):
    runs = {}
    pairs = [(s, v) for s in UT for v in NAMES] + CIRCLE + DEMO
    for scene, v in pairs:
        directory = input_dir / f"{scene}__{v}"
        if directory.is_dir():
            runs[scene, v] = load_run(directory)
    if not runs:
        raise ValueError(f"No recognized runs in {input_dir}")
    geoms = {scene: json.loads((scene_dir / f"{scene}.json").read_text(encoding="utf-8-sig"))
             for scene in dict.fromkeys(s for s, _ in pairs)}
    tabdir, figdir = output / "tables", output / "figures"
    tabdir.mkdir(parents=True, exist_ok=True)
    figdir.mkdir(parents=True, exist_ok=True)
    ut_tables(runs, tabdir)
    circles = circle_table(runs, tabdir)
    demo = demo_tables(runs, tabdir)
    timing = timing_table(runs, tabdir)
    style()
    environments(geoms, figdir)
    plot_demo(demo, geoms["demo"], read_demo_inputs(scene_dir / "demo.scene"), figdir)
    snaps_log = []
    panels = [
        ("figure07_uturn_one", "One-way UTurn · 120 s", [("ut_one", v) for v in ("ca", "std", "std20")]),
        ("figure08_uturn_two", "Two-way UTurn · 120 s", [("ut_two", "std"), ("ut_two", "std20"), ("ut_guide", "std")]),
    ]
    for figure, title, keys in panels:
        snaps = {key: snapshot(runs.get(key), 120) for key in keys}
        plot_snapshots(keys, snaps, geoms, figdir, figure, title)
        snaps_log.extend({"scene": s, "variant": v, **info} for (s, v), (info, _) in snaps.items())
    save_csv(snaps_log, tabdir / "uturn_snapshots.csv")
    plot_snapshots(CIRCLE, circles, geoms, figdir, "figure09_circle", "Circle · Last recorded arrival",
                   circle=True, runs=runs)
    plot_timing(timing, figdir)
    print(f"{len(runs)} of {len(pairs)} scene/variant runs summarized in {output}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--scenes", type=Path, default=Path(__file__).resolve().parent / "scenes")
    args = parser.parse_args()
    summarize(args.input, args.output, args.scenes)
