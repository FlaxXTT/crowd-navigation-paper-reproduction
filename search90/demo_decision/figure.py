"""Show the physical route and the narrow-cell representation that removes it."""
import json
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon,Rectangle
import numpy as np
import pandas as pd

HERE=Path(__file__).resolve().parent
data=json.loads((HERE/"fixture/first_rejected.json").read_text())
route=np.array(data["accepted_witness"])
p=pd.read_csv(HERE/"first_rejected/cell53_doors.csv")
d=p[(p["from"]==53)&p.to.isin([51,54])].sort_values("to")
node=pd.read_csv(HERE/"first_rejected/nodes.csv")
node=node[(node.graph==1)&(node.node==53)].iloc[0]
plt.rcParams.update({"font.family":"Microsoft YaHei","font.size":10,"pdf.fonttype":42,
                     "axes.spines.right":False,"axes.spines.top":False,"axes.unicode_minus":False})
fig,ax=plt.subplots(1,2,figsize=(10,4),layout="constrained",gridspec_kw={"width_ratios":[1.45,1]})
walls=data["rings"];ax[0].set_facecolor("#c6c7ca")
ax[0].add_patch(Polygon(walls[0],facecolor="white",edgecolor="#666666"))
for r in walls[1:]:ax[0].add_patch(Polygon(r,facecolor="#c6c7ca",edgecolor="#666666"))
ax[0].plot(*route.T,c="#0072B2",marker=".",ms=3,lw=1.8,label="满足 R 的西侧见证路线")
ax[0].scatter(*data["start"],c="#D55E00",s=40,zorder=5)
ax[0].annotate("3.8 s",data["start"],xytext=(7,7),textcoords="offset points")
ax[0].scatter(*data["goal"],marker="*",c="#222",s=90,zorder=5)
ax[0].plot([3,4],[6.333333]*2,c="#009E73",lw=3,label="西侧截线 +1")
ax[0].plot([6,7],[6.333333]*2,c="#CC3311",lw=3,label="东侧截线 +2")
ax[0].set(aspect="equal",xlim=(-.05,25.05),ylim=(-.05,15.05),xlabel="x (m)",ylabel="y (m)",title="满足净空的完整路线")
ax[0].legend(loc="upper center",bbox_to_anchor=(.5,-.22),ncol=2,frameon=False,fontsize=8)
conv=lambda x:(np.array(x)-6.5)*1e6
door_x=conv(d.xmid);door_y=d.ymid.to_numpy()
for xx,row in zip(door_x,d.itertuples()):
    ax[1].plot([xx,xx],[row.ay,row.by],lw=5,c="#bfc3c6",solid_capstyle="butt")
ax[1].axhline(6.333333,c="#CC3311",ls="--",lw=1.3,label="东侧截线高度")
ax[1].plot([door_x[0],conv(node.x),door_x[1]],[door_y[0],node.y,door_y[1]],c="#D55E00",lw=2,marker="o",ms=4,label="经单元代表点")
ax[1].plot(door_x,door_y,c="#0072B2",lw=2,marker="o",ms=4,label="门中点直接相连")
ax[1].annotate("单元 53",xy=(conv(node.x),node.y),xytext=(-44,7),textcoords="offset points")
ax[1].annotate("入口",xy=(door_x[0],door_y[0]),xytext=(0,-18),textcoords="offset points")
ax[1].annotate("出口",xy=(door_x[1],door_y[1]),xytext=(-22,-17),textcoords="offset points")
ax[1].set(xlim=(-5.5,5.5),ylim=(1.5,7.9),xlabel="相对 x=6.5 m 的横向偏移 (µm)",ylabel="y (m)",title="8 µm 宽单元内的两种连接")
ax[1].legend(loc="upper center",bbox_to_anchor=(.5,-.20),ncol=2,frameon=False,fontsize=8)
fig.savefig(HERE/"slit_fixture.png",dpi=220)
fig.savefig(HERE/"slit_fixture.pdf")
