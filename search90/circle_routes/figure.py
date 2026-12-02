"""Plot actual initial route vertices, observed central occupancy and paused-frame counts."""
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
from matplotlib.lines import Line2D
import numpy as np
import pandas as pd

HERE=Path(__file__).resolve().parent
data=HERE/"runs/aligned/paired"
paths=pd.read_csv(data/"std/initial.csv")
labels=pd.read_csv(HERE/"individual_paths.csv").query("geometry=='aligned' and profile=='paired' and variant=='std'").set_index("id")
video=pd.read_csv(HERE.parent/"inputs/circle_center_counts.csv").query("max_rgb_threshold==115 and panel_status=='paused'").set_index("mode")
summ=pd.read_csv(HERE/"summary.csv").query("geometry=='aligned' and profile=='paired'").set_index("variant")
plt.rcParams.update({"font.family":"Microsoft YaHei","axes.spines.right":False,"axes.spines.top":False,
                     "font.size":10,"pdf.fonttype":42,"axes.unicode_minus":False})
fig,ax=plt.subplots(1,3,figsize=(12.6,3.95),gridspec_kw={"width_ratios":[1.05,1.23,1.]},layout="constrained")
for k,g in paths.groupby("id"):
    cross=labels.loc[k,"enters_intersection"]
    ax[0].plot(g.x,g.y,color="#0072B2" if cross else "#D55E00",lw=.8,alpha=.63)
for x in (-2.5,.5):
    for y in (-2.5,.5):
        ax[0].add_patch(Rectangle((x,y),2,2,color="#555555"))
ax[0].add_patch(Rectangle((-.5,-.5),1,1,fill=False,color="black",lw=1))
ax[0].set(aspect="equal",xlim=(-9,9),ylim=(-9,9),xlabel="x (m)",ylabel="y (m)",title="Standard 的 80 条初始全局路径")
ax[0].legend(handles=[Line2D([],[],color="#0072B2",label="穿中央交叉区，72 条"),Line2D([],[],color="#D55E00",label="绕外侧，8 条")],
             loc="upper center",bbox_to_anchor=(.5,-.18),frameon=False,fontsize=8,ncol=2)
for v,color,lab in (("ca","#D55E00","CA-Only"),("std","#0072B2","Standard"),("std05","#009E73","Standard+0.5")):
    tr=pd.read_csv(data/v/"trace.csv")
    inside=(tr[["x","y"]].abs().max(axis=1)<4)
    occ=tr.loc[inside].groupby("t").size().reindex(sorted(tr.t.unique()),fill_value=0)
    ax[1].plot(occ.index,occ,color=color,lw=1.6,label=lab)
ax[1].set(xlim=(0,40),ylim=(0,85),title="中央 8 × 8 m 方区的聚集与疏散",xlabel="仿真时间 (s)",ylabel="方区内在场人数")
ax[1].legend(loc="upper right",frameon=False,fontsize=8)
xx=np.arange(2)
ax[2].bar(xx-.19,[video.loc[v,"central_120px_square_markers"] for v in ("ca","std")],.36,color="#696969",label="作者视频，暂停")
ax[2].bar(xx+.19,[summ.loc[v,"central_censored_at_last"] for v in ("ca","std")],.36,color="#0072B2",label="重建，末次到达")
for i,v in enumerate(("ca","std")):
    count=video.loc[v,"central_120px_square_markers"]
    ax[2].text(i-.19,count+1,str(count),ha="center")
    ax[2].text(i+.19,1,str(summ.loc[v,"central_censored_at_last"]),ha="center")
ax[2].set(xticks=xx,xticklabels=("CA-Only","Standard"),ylim=(0,65),ylabel="方区内人数",title="末态的中央滞留")
ax[2].legend(loc="upper left",frameon=False,fontsize=8)
for a in ax[1:]:a.grid(axis="y",alpha=.18)
fig.savefig(HERE/"circle_route_diagnosis.png",dpi=215)
fig.savefig(HERE/"circle_route_diagnosis.pdf")
