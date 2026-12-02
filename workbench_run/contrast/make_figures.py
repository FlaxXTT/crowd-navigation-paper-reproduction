"""Rebuild the three evidence figures and their numeric manifest from project CSVs."""

import csv
import json
import os
from pathlib import Path
from statistics import mean

import matplotlib

matplotlib.use("Agg")
from matplotlib import font_manager
import matplotlib.pyplot as plt

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
TABLES = "workbench_run/rerun/sandbox/results/tables/"
PAPER = "comparison/paper_tables.csv"
SPEED = "independent_audit/diagnostics/speed_cost/comparisons.csv"
PUBLISHED, RERUN = "#196D88", "#AE5026"
INK, FAINT, GRID = "#182F36", "#50666A", "#DCE4E3"
VARIANTS = ("std20", "std05", "std01s", "streams20", "streams05", "streams01s", "complete")


def read_csv(path):
    with (ROOT / path).open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def fonts():
    for path in (Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts" / "msyh.ttc",
                 Path("/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc")):
        if path.is_file():
            font_manager.fontManager.addfont(path)
            plt.rcParams["font.family"] = font_manager.FontProperties(fname=path).get_name()
            break
    else:
        raise RuntimeError("Install Microsoft YaHei or Noto Sans CJK to render Chinese labels.")
    plt.rcParams.update({"font.size": 13, "text.color": INK, "axes.labelcolor": FAINT,
                         "xtick.color": FAINT, "ytick.color": INK,
                         "axes.spines.top": False, "axes.spines.right": False,
                         "axes.spines.left": False, "axes.spines.bottom": False})


def frame(height, title, subtitle, margins):
    fig, ax = plt.subplots(figsize=(8.0, height))
    fig.subplots_adjust(**margins)
    fig.text(.035, .965, title, fontsize=20, weight="bold", va="top")
    fig.text(.035, .965 - .46 / height, subtitle, fontsize=12.5, color=FAINT, va="top")
    ax.tick_params(length=0, pad=5)
    ax.set_axisbelow(True)
    return fig, ax


def save(fig, stem):
    name = f"{stem}.png"
    fig.savefig(HERE / name, dpi=180, facecolor="white")
    plt.close(fig)
    return name


def short_delta(value):
    return f"{value:+.2f}".replace("-", "−")


def table1():
    path = TABLES + "table1_ut_one.csv"
    paper = {row["variant"]: row for row in read_csv(PAPER) if row["scene"] == "ut_one"}
    local = {row["variant"]: row for row in read_csv(path)}
    values = []
    for variant in VARIANTS:
        base = "streams" if variant.startswith("streams") else "std"
        def delta(data):
            return float(data[variant]["Time_mean"]) - float(data[base]["Time_mean"])
        values.append(dict(variant=local[variant]["label"], baseline=local[base]["label"],
                           paper_s=round(delta(paper), 6), rerun_s=round(delta(local), 6)))

    title = "七个增强变体的平均用时都出现反向变化"
    fig, ax = frame(5.65, title, "单向 UTurn · 合格到达者平均用时差（增强减基线，秒）",
                    dict(left=.315, right=.985, top=.72, bottom=.155))
    ax.set_xlim(-20, 21)
    ax.set_ylim(len(values) - .5, -.5)
    ax.axvline(0, color="#7D9293", linewidth=1)
    ax.set_xticks([-15, -10, -5, 0, 5, 10, 15])
    ax.grid(axis="x", color=GRID, linestyle=":", linewidth=.7)
    ax.set_yticks(range(len(values)), [v["variant"] for v in values], fontsize=12.5)
    for i, row in enumerate(values):
        for key, color, marker, alignment, offset, label in [
            ("paper_s", PUBLISHED, "o", "right", -6, "原论文（缩短）"),
            ("rerun_s", RERUN, "D", "left", 6, "本轮复跑（延长）")]:
            x = row[key]
            ax.plot(x, i, marker, color=color, markersize=7, label=label if i == 0 else None)
            ax.annotate(short_delta(x), (x, i), xytext=(offset, 0), textcoords="offset points",
                        ha=alignment, va="center", fontsize=12, color=color)
    fig.legend(*ax.get_legend_handles_labels(), loc="upper left", bbox_to_anchor=(.022,.835),
               ncol=2, frameon=False, handlelength=1, columnspacing=1.4)
    fig.text(.035,.035,"Streams+ 的基线为 Streams，其余四项的基线为 Standard。", fontsize=12, color=FAINT)
    image = save(fig, "table1_time")
    saved = [abs(row["paper_s"]) for row in values]
    added = [row["rerun_s"] for row in values]
    return dict(id="table1_time", title=title, image=image, values=values, sources=[PAPER,path],
                caption=f"七行分别按各自基线求差。原文缩短 {min(saved):.2f}–{max(saved):.2f} 秒，"
                        f"本轮延长 {min(added):.2f}–{max(added):.2f} 秒。本轮使用冻结种子 20201203。")


def speed_cost():
    seeds = (42001, 42002, 42003)
    rows = read_csv(SPEED)
    values = []
    for seed in seeds:
        row = {"seed": seed}
        for formula in ("signed", "absolute"):
            runs = [r for r in rows if int(r["seed"]) == seed and r["formula"] == formula]
            assert {r["variant"] for r in runs} == set(VARIANTS) and len(runs) == 7
            differences = [float(r["time_s"]) - float(r["paper_time_s"]) for r in runs]
            row[formula + "_mae_s"] = mean(abs(x) for x in differences)
            row[formula + "_matches"] = sum(float(r["time_s"]) * float(r["paper_time_s"]) > 0 for r in runs)
        values.append(row)
    title = "改变速度代价后，误差缩小，方向仍相反"
    fig, ax = frame(4.55, title, "历史解盲单因素试验 · 七项用时效应与原文的平均绝对偏差（秒）",
                    dict(left=.165,right=.96,top=.66,bottom=.23))
    ax.set_xlim(12,23)
    ax.set_xticks([12,14,16,18,20,22])
    ax.grid(axis="x", color=GRID, linestyle=":", linewidth=.8)
    ax.set_yticks(range(3), [f"种子 {seed}" for seed in seeds], fontsize=12)
    ax.set_ylim(2.5,-.5)
    for i,row in enumerate(values):
        a,b = (row[f + "_mae_s"] for f in ("absolute","signed"))
        ax.plot([a,b],[i,i],color=GRID,linewidth=3,zorder=1)
        for x,color,m,shift,align,label in [(a,"#407C6A","o",-7,"right","绝对差"),(b,"#785C51","s",7,"left","有符号差")]:
            ax.plot(x,i,marker=m,color=color,markersize=8,label=label if i==0 else None)
            ax.annotate(f"{x:.2f}",(x,i),xytext=(shift,0),textcoords="offset points",va="center",ha=align,color=color)
    fig.legend(*ax.get_legend_handles_labels(),loc="upper left",bbox_to_anchor=(.022,.799),
               ncol=2,frameon=False,handlelength=1,columnspacing=1.6)
    signed = mean(row["signed_mae_s"] for row in values)
    absolute = mean(row["absolute_mae_s"] for row in values)
    matches = [sum(row[f + "_matches"] for row in values) for f in ("signed", "absolute")]
    total = len(values)*len(VARIANTS)
    match_text = (f"两种公式各有 {matches[0]}/{total} 项与原文同向。" if matches[0] == matches[1]
                  else f"同向数分别为 {matches[0]}/{total}、{matches[1]}/{total}。")
    fig.text(.035,.06,f"三种子平均误差从 {signed:.2f} 降至 {absolute:.2f} 秒。{match_text}",fontsize=12,color=FAINT)
    image=save(fig,"speed_cost")
    return dict(id="speed_cost",title=title,image=image,values=values,
                sources=[SPEED,"independent_audit/diagnostics/speed_cost/run.py","experiment/local.cpp"],
                caption="每个种子在相同请求流上只更换速度代价公式，按表 1 基线计算七个效应，逐项取与原文差值的绝对值再求均值。该检验无法确定作者程序使用的公式。")


def crowd_flow():
    two, guided = TABLES+"table2_ut_two.csv", TABLES+"table3_ut_guide.csv"
    paper = {(r["scene"],r["variant"]):r for r in read_csv(PAPER)}
    local = {(r["scene"],r["variant"]):r for path in (two,guided) for r in read_csv(path)}
    keys=[("ut_two","std"),("ut_two","std20"),("ut_guide","std")]
    values=[dict(scene=s,variant=v,paper=int(paper[s,v]["N"]),rerun=int(local[s,v]["NrAgents"])) for s,v in keys]
    title="双向通行均有改善，原文的增幅更大"
    fig,ax=frame(4.7,title,"双向 UTurn · 50 秒后入场且 300 秒前到达的人数（人）",
                 dict(left=.12,right=.99,top=.685,bottom=.235))
    ax.set_ylim(0,630)
    ax.set_yticks([0,200,400,600])
    ax.grid(axis="y", color=GRID,linestyle=":",linewidth=.8)
    ax.set_xticks(range(3),["Standard\n无引导（基线）","Standard+2.0\n无引导","Standard\n有引导"],fontsize=12)
    for key,offset,color,label in [("paper",-.17,PUBLISHED,"原论文"),("rerun",.17,RERUN,"本轮复跑")]:
        bars=ax.bar([i+offset for i in range(3)],[r[key] for r in values],width=.30,color=color,label=label)
        ax.bar_label(bars, fontsize=13, color=color, padding=2)
    fig.legend(*ax.get_legend_handles_labels(),loc="upper left",bbox_to_anchor=(.023,.802),ncol=2,frameon=False,
               handlelength=1.2,columnspacing=1.7)
    def effects(row):
        return " / ".join(str(row[key]-values[0][key]) for key in ("paper","rerun"))
    foot = f"相对各自基线，增强策略多到达 {effects(values[1])} 人，环境引导多到达 {effects(values[2])} 人（原文 / 本轮）。"
    fig.text(.035,.031,foot,fontsize=10.2,color=FAINT)
    image=save(fig,"two_way_arrivals")
    return dict(id="two_way_arrivals",title=title,image=image,values=values,sources=[PAPER,two,guided],
                caption="两种干预各自对比同一无引导 Standard。原文该基线仅 37 人合格，且被标为死锁。本轮基线有 181 人合格，末 30 秒仍有到达。两套死锁判据无法直接对照。")


if __name__ == "__main__":
    fonts()
    manifest={"figures":[table1(),speed_cost(),crowd_flow()],"script":"make_figures.py"}
    (HERE/"manifest.json").write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
