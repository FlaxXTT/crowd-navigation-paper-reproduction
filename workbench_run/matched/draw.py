"""Render comparable paper-style panels from the independent frozen run only."""

import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.collections import LineCollection, PolyCollection
from matplotlib.colors import hsv_to_rgb
from matplotlib.patches import Circle, Patch, Polygon
import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
SANDBOX = HERE.parent / "rerun/sandbox"
RESULTS = SANDBOX / "results"
SCENES = SANDBOX / "experiment/scenes"
OBS = pd.read_csv(HERE / "observations.csv")
plt.rcParams.update({"font.family":"serif", "font.serif":["Times New Roman","DejaVu Serif"],
                     "savefig.dpi":210, "axes.linewidth":.48})

WALL = "#bfbfbf"
EDGE = "#b8b8b8"
GUIDE = "#1711ef"
ORANGE = "#ffb700"
PURPLE = "#bc60c6"
CASES7 = [("ut_one","ca"), ("ut_one","std"), ("ut_one","std20")]
CASES8 = [("ut_two","std"), ("ut_two","std20"), ("ut_guide","std")]
CASES9 = [("circle","ca"), ("circle","std"), ("circle","std05"), ("circle_guide","std")]
NAMES = {"ca":"CA-Only", "std":"Standard", "std20":"Standard+2.0", "std05":"Standard+0.5",
         "std01s":"Standard+0.1+Strict", "streams":"Streams", "streams20":"Streams+2.0",
         "streams05":"Streams+0.5", "streams01s":"Streams+0.1+Strict", "complete":"Complete+Strict"}


def table(name):
    return pd.read_csv(RESULTS / "tables" / (name + ".csv"))


def trace(scene, variant):
    return pd.read_csv(RESULTS / "raw" / (scene+"__"+variant) / "trace.csv")


def observations(scene, variant, kind):
    return OBS[(OBS.scene == scene) & (OBS.variant == variant) & (OBS.kind == kind)]


def row(labels, panel_ratio):
    count = len(labels)
    width = 11.8
    margin, gutter = .13, .14
    pw = (width-2*margin-(count-1)*gutter)/count
    ph = pw / panel_ratio
    bottom, top = .25, .055
    height = bottom + ph + top
    fig = plt.figure(figsize=(width, height), facecolor="white")
    axes = []
    for i, label in enumerate(labels):
        left = margin + i*(pw + gutter)
        ax = fig.add_axes([left/width, bottom/height, pw/width, ph/height])
        axes.append(ax)
        fig.text((left+pw/2)/width, .11/height, f"({chr(97+i)}) {label}", ha="center",
                 va="center", fontweight="bold", fontsize=9.3)
    return fig, axes


def environment(ax, scene):
    geometry = json.loads((SCENES / (scene + ".json")).read_text(encoding="utf-8"))
    rings = [np.array(r) for r in geometry["rings"]]
    lo, hi = np.min(rings[0], axis=0), np.max(rings[0], axis=0)
    ax.set(xlim=(lo[0],hi[0]), ylim=(lo[1],hi[1]), xticks=[], yticks=[])
    ax.set_facecolor(WALL if scene == "demo" else "white")
    ax.add_patch(Polygon(rings[0], facecolor="white", edgecolor=EDGE, linewidth=.48, zorder=0))
    for i, ring in enumerate(rings[1:], 1):
        color = GUIDE if i in geometry["guide"] else WALL
        ax.add_patch(Polygon(ring, facecolor=color, edgecolor=color, linewidth=.23, zorder=1))
    for spine in ax.spines.values():
        spine.set_color(EDGE)
        if scene.startswith("ut_"):
            spine.set_visible(False)


def disks(ax, data, colors, radius=.25):
    """Circular glyphs in the display plane with the frozen simulator's heading."""
    if len(data) == 0:
        return
    points = data[["x","y"]].to_numpy()
    heading = data[["dir_x","dir_y"]].to_numpy()
    pixels = ax.transData.transform(points)
    delta = ax.transData.transform(points+heading) - pixels
    norm = np.linalg.norm(delta, axis=1)
    keep = norm > 1e-8
    px_radius = ax.transData.transform((radius,0))[0] - ax.transData.transform((0,0))[0]
    diameter_pt = 2 * px_radius * 72 / ax.figure.dpi
    ax.scatter(data.x, data.y, s=diameter_pt**2, c=colors, linewidths=0, zorder=4)
    if np.any(keep):
        d = delta[keep] / norm[keep,None]
        center = pixels[keep]
        side = d[:,::-1] * [-1,1]
        vertices = np.stack((center+.68*px_radius*d, center-.39*px_radius*d+.47*px_radius*side,
                             center-.39*px_radius*d-.47*px_radius*side), axis=1)
        world = ax.transData.inverted().transform(vertices.reshape(-1,2)).reshape(-1,3,2)
        ax.add_collection(PolyCollection(world, facecolors="#29252a", edgecolors="none", zorder=5))


def finish(fig, index):
    fig.savefig(HERE / f"fig{index}.png", facecolor="white")
    plt.close(fig)


def fig6():
    fig, axes = row(["Overview","Trajectories","Re-planning actions for Standard+2.0"], 663/398)
    for ax in axes:
        environment(ax, "demo")
    starts = observations("demo","std","start")
    plan = observations("demo","std","plan")
    scene_lines = (SCENES / "demo.scene").read_text().splitlines()
    ring_count = int(scene_lines[0].split()[1])
    targets = np.array(scene_lines[ring_count + 2].split()[3:5], float)
    assert np.allclose(plan[["x","y"]].iloc[-1], targets)
    axes[0].plot(plan.x,plan.y,color="#9094bb",lw=.70,zorder=2)
    disks(axes[0],starts[starts.id.eq(0)],"#ff4400")
    axes[0].add_patch(Circle(targets,.25,facecolor="#00e982", edgecolor="none",zorder=4))
    for ax in axes:
        for low, high, color in [(1,2,"#c95bbe"),(3,7,"#66c564")]:
            disks(ax,starts[starts.id.between(low,high)],color)
    for low, high, color in [(8,25,"#00cdda"),(26,34,ORANGE)]:
        disks(axes[0],starts[starts.id.between(low,high)],color)
    for var, line, point in [("ca","#eeb6ec","#dc63ce"),("std","#cbb28c","#a16d20"),
                             ("std20","#ffa38d","#ff4a0e")]:
        paths = trace("demo",var)
        main = paths[paths.id.eq(0)]
        end = observations("demo",var,"end")
        for ax in ([axes[1],axes[2]] if var == "std20" else [axes[1]]):
            ax.plot(main.x,main.y,color=line,lw=1.55,zorder=2,solid_capstyle="round")
            disks(ax,end[end.id.eq(0)],point)
    changes = table("demo_path_changes")
    offsets = [(-5,5),(-4,-8),(6,-7),(-8,5)]
    for i,r in enumerate(changes.itertuples()):
        axes[2].add_patch(Circle((r.x,r.y),.41,facecolor="none",edgecolor="#282828",lw=.95,zorder=6))
        axes[2].annotate(str(i+1),(r.x,r.y),xytext=offsets[i],textcoords="offset points",
                         fontsize=7,ha="center",va="center",fontweight="bold",zorder=7)
    finish(fig,6)
    return {"initial_plan_points":len(plan), "route_changes_s":changes.t.tolist(),
            "limits":"Support agents were placed once. Stationary agents have no recorded heading."}


def uturn(number,cases):
    labels = [NAMES[var] if scene != "ut_guide" else "Standard with environmental guidance"
              for scene,var in cases]
    fig,axes = row(labels, 2)
    counts = {}
    for ax,(scene,var) in zip(axes,cases):
        environment(ax,scene)
        recorded = trace(scene,var)
        active = recorded[(recorded.t == 120) & (recorded.arrived == 0)]
        data = active.merge(observations(scene,var,"end")[["id","dir_x","dir_y"]],
                            on="id",validate="one_to_one")
        assert len(data) == len(active)
        disks(ax,data,np.where(data.direction.eq(0),ORANGE,PURPLE))
        counts[scene+"__"+var] = len(data)
    finish(fig,number)
    return {"time_s":120,"active_agents":counts,"frame":"Post-removal agents. Orange upper to lower, purple reverse. UTurn geometry displayed at the paper's 2:1 frame ratio."}


def fig9():
    fig,axes = row(["CA-Only","Standard","Standard+0.5","Standard with env. guidance"],1)
    measurements = table("circle")
    panels = {}
    for ax,(scene,var) in zip(axes,CASES9):
        environment(ax,scene)
        item = measurements[(measurements.scene == scene) & (measurements.variant == var)].iloc[0]
        data = trace(scene,var)
        groups = data[data.t <= item.last_arrival].groupby("id",sort=True)
        colors = hsv_to_rgb(np.array([[i/80,.92,.94] for i in range(80)]))
        ax.add_collection(LineCollection([g[["x","y"]].to_numpy() for _,g in groups],
                          colors=colors*.43+.57, linewidths=.9,zorder=2))
        ends = groups.tail(1).sort_values("id")
        ends = ends.merge(observations(scene,var,"end")[["id","t","dir_x","dir_y"]],
                          on=["id","t"],validate="one_to_one")
        assert len(ends) == 80 and ends.arrived.sum() == item.arrived
        disks(ax,ends,colors[ends.id.to_numpy()])
        panels[scene+"__"+var] = {"last_arrival_s":item.last_arrival,"arrived":int(item.arrived),
                                  "still_active":int(item.censored)}
    finish(fig,9)
    return {"panels":panels,"frame":"History through last observed arrival in each variant. Each disk is its own agent's final recorded position up to that time, including positions at removal for earlier arrivals. Hue follows initial angular order."}


def fig10():
    data = table("figure10_timing")
    stages = range(1,13)
    palette = ["#9900cc","#009e73","#56b4e9","#e69f00","#f0e442","#0072b2",
               "#df2209","#121212","#9900cc","#009e73","#56b4e9","#e69f00"]
    fig,ax = plt.subplots(figsize=(11.8,3.65))
    fig.subplots_adjust(left=.065,right=.961,bottom=.116,top=.97)
    base = np.zeros(len(data))
    patches = []
    missing = []
    for stage,color in zip(stages,palette):
        values = data[f"step_{stage:02d}"]
        if values.isna().all():
            missing.append(stage)
            patch = Patch(facecolor="white",edgecolor="#757575",hatch="//",linewidth=.45)
            patch.set_label(f"{stage}  n/a")
        else:
            assert values.notna().all()
            ax.bar(np.arange(len(data)),values,bottom=base,color=color,width=.40,zorder=2)
            base += values.to_numpy()
            patch = Patch(facecolor=color,label=str(stage))
        patches.append(patch)
    assert np.allclose(base,data.measured_subtotal_us) and missing == [2,3]
    labels = [NAMES[v] for v in data.variant]
    ax.set_xticks(np.arange(len(data)),labels,fontsize=7.5)
    ax.set_xlim(-.6,len(data)-.30)
    upper = np.ceil(max(base)/5)*5
    ax.set_ylim(0,upper)
    ax.set_yticks(np.arange(0,upper+.1,5))
    ax.set_ylabel("Avg. time per agent per frame (μs)",fontsize=9.6)
    ax.tick_params(axis="y",labelsize=8.5,direction="in",right=True)
    ax.tick_params(axis="x",length=0,pad=5)
    ax.grid(axis="y",color="#d3d3d3",lw=.5,zorder=0)
    ax.legend(handles=patches[::-1],loc="upper right",ncol=1,fontsize=6.3,
              frameon=True,edgecolor="none",facecolor="white",framealpha=.97,
              markerfirst=False,handlelength=.85,labelspacing=.13,handletextpad=.48)
    finish(fig,10)
    return {"variants":data.variant.tolist(),"unit":"microseconds per agent per frame",
            "missing_steps":missing,"stack":"Only the 10 observed stages. Bottom-to-top stage order. Missing stages have no segment. Per-machine timings."}


def main():
    entries = {"6":fig6(),"7":uturn(7,CASES7),"8":uturn(8,CASES8),"9":fig9(),"10":fig10()}
    manifest = {"source":"../rerun/sandbox/{experiment/scenes,results/raw,results/tables}",
                "observations":"export_observations.py supplies the initial route and model headings by read-only replay; every exported agent position is checked against the frozen trace.",
                "build":"python export_observations.py && python draw.py",
                "figures":entries}
    (HERE / "manifest.json").write_text(json.dumps(manifest,indent=2,ensure_ascii=False)+"\n",encoding="utf-8")


if __name__ == "__main__":
    main()
