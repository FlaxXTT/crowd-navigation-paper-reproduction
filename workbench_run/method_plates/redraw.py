"""Recompute method plates. Run python workbench_run/method_plates/redraw.py."""
from collections import defaultdict
from itertools import combinations
from pathlib import Path
import hashlib
import json
import os
import subprocess
import tempfile

import matplotlib as mpl
mpl.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.font_manager import fontManager
from matplotlib.patches import Circle, Polygon, Rectangle
from matplotlib.path import Path as MplPath
import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
for family in ("Microsoft YaHei", "Noto Sans CJK SC", "SimHei"):
    if any(f.name == family for f in fontManager.ttflist):
        mpl.rcParams["font.sans-serif"] = [family, "DejaVu Sans"]
        break
mpl.rcParams.update({"font.size": 10, "axes.unicode_minus": False, "lines.solid_capstyle":"round"})
RED, BLUE, GRAY = "#d8363c", "#3058ad", "#9ea5aa"
INK, WALL, GREEN = "#202d33", "#d8dbdc", "#32834a"
ORANGE, YELLOW, GOAL = "#f58a1e", "#ffe954", "#58a646"
SIDE = {-1: BLUE, 0: GRAY, 1: RED}
LETTER = {-1: "R", 0: "X", 1: "L"}

def box(x0,y0,x1,y1):
    return [(x0,y0),(x1,y0),(x1,y1),(x0,y1)]

# Inferred orthogonal topology on a new integer grid. Clockwise outer boundary.
outer = [(0,15),(7,15),(7,5),(19,5),(19,8),(10,8),(10,15),(18,15),
         (18,13),(20,13),(20,15),(25,15),(25,12),(22,12),(22,5),(25,5),
         (25,0),(0,0),(0,5),(3,5),(3,12),(0,12)]
rings = [outer,box(4,6,6,7),box(11,3,12,4),box(11,1,12,2),
         [(12,10),(20,10),(20,11),(16,11),(16,13),(12,13)]]
route = [(1.4,13.6),(3.6,12.3),(6.35,7.1),(6.6,5.0),(7.3,4.45),
         (11.1,2.5),(12.2,2.5),(18.8,4.45),(19.5,4.95),(19.5,8.0),
         (19.05,8.35),(12.05,9.55),(11.5,10),(11.5,12.7),(11.95,13.55),
         (15.9,13.55),(18.0,12.5),(20,12.55),(23.5,13.6)]

ego, end = (1.8,3.15),(7.3,3.15)
agents = [((.8,4.15),(2.55,3.9)),((2.9,5.65),(3.2,4.55)),
          ((4.8,5.28),(4.76,2.0)),((5.75,3.9),(6.02,.87)),
          ((6.2,1.35),(8.65,1.05)),((8.9,2.35),(6.75,4.65)),
          ((2.8,.75),(.65,.65)),((9.05,5.12),(9.05,5.12))]
edge_a, edge_b=(2.3,4.2),(7.7,4.2)
observers=[((1.0,4.0),(3.15,5.9)),((3.1,1.85),(.95,5.45)),
           ((4.77,2.94),(7.05,5.36)),((6.05,2.07),(8.2,1.78)),
           ((6.12,.95),(3.82,.44)),((8.57,3.32),(9.2,5.48)),
           ((1.05,2.12),(1.85,2.82))]
b1 = box(5.65,3.85,6.8,5.0)
c1 = box(5.65,1.15,6.8,2.3)
local_p, local_q=(3.45,4.6),(7.25,2.95)
local_edges = [(b1[3],b1[0]),(c1[3],c1[0]),(c1[2],c1[3])]
neigh=(6.7,5.9)

def seq(points):
    return " ".join(str(float(v)) for p in points for v in p)

def probe():
    lines=["map "+str(len(rings))]
    for r in rings: lines.append(f"{len(r)} "+seq(r))
    lines.append(f"{len(route)} "+seq(route))
    lines.append(f"agent {len(agents)+1}")
    for a,b in agents: lines.append(seq([ego,end,a,b]))
    lines.append(seq([local_p,local_q,neigh,(4.7,5.9)]))
    lines.append(f"edge {len(observers)+len(local_edges)}")
    for p,q in observers: lines.append(seq([p,q,edge_a,edge_b]))
    for a,b in local_edges: lines.append(seq([local_p,local_q,a,b]))
    with tempfile.TemporaryDirectory(dir=HERE) as scratch:
        bin_rel=(Path(scratch)/("probe.exe" if os.name=="nt" else "probe")).relative_to(ROOT)
        subprocess.run([os.environ.get("CXX","g++"),"-std=c++17","-O1","-Iexperiment/vendor",
                        "workbench_run/method_plates/probe.cpp","experiment/local.cpp","-o",
                        str(bin_rel)],cwd=ROOT,check=True)
        result=subprocess.run([str(ROOT/bin_rel)],cwd=ROOT,input="\n".join(lines)+"\n",
                              text=True,capture_output=True,check=True)
    data=defaultdict(list)
    for line in result.stdout.splitlines():
        name,*values=line.split()
        data[name].append([float(v) for v in values] if name=="cut" else [int(v) for v in values])
    return data

def cross(a,b):
    return a[0]*b[1]-a[1]*b[0]

def orient(a,b,c):
    return cross(np.subtract(b,a),np.subtract(c,a))

def edges(poly):
    return list(zip(poly,poly[1:]+poly[:1]))

def interior(p):
    paths=[MplPath(r+[r[0]]) for r in rings]
    return paths[0].contains_point(p) and not any(r.contains_point(p) for r in paths[1:])

def proper_cross(a,b,c,d):
    return orient(a,b,c)*orient(a,b,d)<0 and orient(c,d,a)*orient(c,d,b)<0

def triangulate():
    # Complete a planar straight-line graph by shortest legal diagonal.
    points=[v for ring in rings for v in ring]
    boundary=[e for ring in rings for e in edges(ring)]
    all_edges=boundary.copy()
    diagonals=[]
    for a,b in sorted(combinations(points,2),key=lambda ab: np.linalg.norm(np.subtract(*ab))):
        if (a,b) in boundary or (b,a) in boundary: continue
        if any(p!=a and p!=b and orient(a,b,p)==0 and
               np.dot(np.subtract(a,p),np.subtract(b,p))<=0 for p in points): continue
        if not interior((np.array(a)+b)/2): continue
        if any(proper_cross(a,b,c,d) for c,d in all_edges): continue
        diagonals.append((a,b))
        all_edges.append((a,b))
    # For a triangulated polygon with h holes and n boundary vertices.
    assert len(diagonals)==len(points)+3*(len(rings)-1)-3
    return diagonals

def fig_axes(n, width, height, ylim, xlim):
    fig,axs=plt.subplots(1,n,figsize=(width,height),squeeze=False)
    fig.subplots_adjust(left=.025,right=.975,top=.81,bottom=.145,wspace=.065)
    for a in axs[0]:
        a.set(xlim=xlim,ylim=ylim,aspect="equal",xticks=[],yticks=[])
        for spine in a.spines.values(): spine.set_color("#a8afb1")
    return fig,axs[0]

def poly(ax,points,fill=WALL,color=GRAY,lw=1.2,z=2):
    ax.add_patch(Polygon(points,closed=True,facecolor=fill,edgecolor=color,linewidth=lw,zorder=z))

def line(ax,points,color=INK,lw=1.6,style="-",z=3):
    ax.plot(*np.array(points).T,color=color,lw=lw,ls=style,zorder=z)

def arrow(ax,a,b,color=INK,lw=1.3,scale=12,z=5):
    ax.annotate("",xy=b,xytext=a,arrowprops=dict(arrowstyle="-|>",shrinkA=0,shrinkB=0,
                lw=lw,color=color,mutation_scale=scale),zorder=z)

def disk(ax,pt,r,fill,edge="none",lw=1.7):
    ax.add_patch(Circle(pt,r,facecolor=fill,edgecolor=edge,lw=lw,zorder=5))

def label(ax,x,y,s,size=10,**kw):
    ax.text(x,y,s,fontsize=size,ha="center",va="center",zorder=7,**kw)

def title(ax,s): ax.set_title(s,loc="left",fontsize=10,color=INK,pad=6,fontweight="bold")

def save(fig,num,head,foot):
    fig.text(.025,.958,f"图 {num}   {head}",weight="bold",fontsize=14,va="top",color=INK)
    fig.text(.976,.952,"原理重绘",ha="right",va="top",fontsize=10,color="#536165")
    fig.text(.025,.054,foot,fontsize=9.4,color="#37474d",va="center")
    fig.savefig(HERE/f"fig{num}.png",dpi=220,facecolor="white")
    plt.close(fig)

def dashed(ax,path):
    line(ax,path,lw=1.8,style=(0,(3.1,2.6)),z=4)
    tail=np.asarray(path[-1]); prev=np.asarray(path[-2])
    arrow(ax,tail+(prev-tail)*min(.35,.48/np.linalg.norm(prev-tail)),tail,scale=13)

def sector(p,heading,rings):
    # First ray/segment intersection across the forward half-plane.
    angle=np.arctan2(heading[1],heading[0])
    ray_angles=list(np.linspace(-np.pi/2,np.pi/2,100))
    segs=[e for r in rings for e in edges(r)]
    for r in rings:
        for v in r:
            v=np.subtract(v,p); delta=(np.arctan2(v[1],v[0])-angle+np.pi)%(2*np.pi)-np.pi
            if abs(delta)<np.pi/2: ray_angles.extend([delta-1e-6,delta,delta+1e-6])
    vertices=[p]
    for alpha in sorted(ray_angles):
        d=np.array([np.cos(angle+alpha),np.sin(angle+alpha)])
        nearest=100.
        for a,b in segs:
            e=np.subtract(b,a); den=cross(d,e)
            if abs(den)<1e-12: continue
            offset=np.subtract(a,p); t=cross(offset,e)/den; u=cross(offset,d)/den
            if t>=0 and 0<=u<=1: nearest=min(nearest,t)
        vertices.append(np.array(p)+nearest*d)
    return vertices

def fig1(data):
    fig,axs=fig_axes(3,12.0,3.95,(0,7),(0,10))
    bottom=[(2.35,0),(4.35,0),(4.35,2.6),(3.35,2.6)]
    right=box(9,0,10,3.9)
    room=box(0,0,10,6.65)
    for ax in axs:
        poly(ax,box(0,6.65,10,7))
        for r in [bottom,b1,c1,right]: poly(ax,r)
    start=(1.1,.95); goal=(9,5.9)
    first=[start,(2.25,3.65),(3.4,5.05),(4.8,5.72),(7.1,5.92),goal]
    reroute=[local_p,(4.6,3.5),(5.78,2.94),(6.94,2.90),(7.5,3.45),(7.78,5.02),goal]
    title(axs[0],"(a)  全局路径"); title(axs[1],"(b)  局部速度"); title(axs[2],"(c)  受约束改道")
    for ax,way,color in [(axs[0],first,RED),(axs[2],reroute,BLUE)]:
        poly(ax,b1,WALL,color,2.1)
        poly(ax,bottom,WALL,RED,1.2)
        poly(ax,right,WALL,RED,1.2)
        line(ax,[(0,6.65),(10,6.65)],BLUE,1.2)
        if ax==axs[2]: poly(ax,c1,WALL,RED,2.1)
        disk(ax,goal,.17,GOAL)
        dashed(ax,way); disk(ax,way[0],.27,ORANGE)
        label(ax,6.225,4.42,"L" if color==RED else "R",11,color=color,weight="bold")
    ax=axs[1]
    view=sector(local_p,np.subtract(local_q,local_p),[room,bottom,b1,c1,right])
    poly(ax,view,"#ceedf0","none",0,1)
    local_values=[v[0] for v in data["edge"][-3:]]
    assert local_values==[-1,1,1]
    for ed,d in zip(local_edges,local_values): line(ax,ed,SIDE[d],3.0,z=4)
    label(ax,6.225,4.42,"R",11,color=BLUE,weight="bold")
    disk(ax,local_p,.27,ORANGE)
    arrow(ax,local_p,(4.67,4.07))
    assert data["agent"][-1][0]==-1
    for ax in axs[1:]:
        disk(ax,neigh,.25,YELLOW,BLUE if ax==axs[1] else GRAY)
        arrow(ax,(6.40,5.90),(5.69,5.90),GRAY,1.1,10)
    save(fig,1,"同一障碍，两种绕行决定","红 L  从对象左侧通过     蓝 R  从右侧通过     浅蓝为前向可见域；方块上的字母标出冲突。")

def map_base(ax,decisions=None):
    ax.set_facecolor(WALL)
    poly(ax,outer,"white",GRAY,1.05)
    for i,r in enumerate(rings[1:],1):
        poly(ax,r,WALL,SIDE[decisions[i]] if decisions else GRAY,1.8 if decisions else 1.0)

def fig2(data,diagonals):
    fig,axs=fig_axes(2,10.6,4.55,(-.8,15.8),(-.8,25.8))
    for ax in axs: map_base(ax)
    title(axs[0],"(a)  三角剖分"); title(axs[1],"(b)  中轴净空的局部极小")
    for a,b in diagonals: line(axs[0],[a,b],GREEN,.75)
    for _,x,y,u,v,*_ in data["cut"]: line(axs[1],[(x,y),(u,v)],GREEN,1.4)
    save(fig,2,"同一自由空间的两种导航网格",
         "灰色为障碍，绿色为相邻区域的通道。右图截线由本地规划器在这组重建坐标上计算。")

def fig3():
    fig,(ax,)=fig_axes(1,7.4,4.95,(0,6.0),(0,10))
    fig.subplots_adjust(top=.86,bottom=.14)
    obs=[[(0,6),(2.6,6),(2.6,3.65),(1.15,2.7),(0,2.7)],
         [(3.7,2.72),(4.23,3.5),(4.98,3.03),(4.46,2.26)],
         [(5.65,0),(5.83,1.52),(7.20,3.03),(10,3.51),(10,1.94),(7.44,1.51),(7.24,0)],
         [(8.39,0),(8.54,.72),(9.47,.62),(9.47,0)]]
    for i,(r,d,pos) in enumerate(zip(obs,[-1,1,1,0],[(1.1,4.68),(4.33,2.87),(8.22,2.38),(8.94,.32)])):
        poly(ax,r,WALL,SIDE[d],1.7); label(ax,*pos,f"$O_{i}$",13)
    start=(1.14,.92); goal=(8.34,4.96)
    t=np.linspace(0,1,100)[:,None]
    curve=(1-t)**3*np.array(start)+3*(1-t)**2*t*np.array((4.0,4.73))+3*(1-t)*t*t*np.array((5.34,5.66))+t**3*np.array(goal)
    disk(ax,goal,.14,GOAL); dashed(ax,curve); disk(ax,start,.275,ORANGE)
    label(ax,.85,1.32,"$A_0$",12)
    people=[((3.13,1.05),(2.47,.41),1),((5.62,2.40),None,1),
            ((3.38,4.42),(3.38,5.45),-1),((5.24,4.26),(4.36,5.13),-1),
            ((6.72,4.30),(8.13,4.56),0),((9.28,4.90),None,0)]
    for i,(p,q,d) in enumerate(people,1):
        if q: arrow(ax,p,q,GRAY,1.35,12,z=3)
        disk(ax,p,.26,YELLOW,SIDE[d]); label(ax,*p,f"$A_{i}$",10)
    save(fig,3,"按对象记录绕行策略",r"蓝 R：$O_0, A_3, A_4$     红 L：$O_1, O_2, A_1, A_2$     灰 X：$O_3, A_5, A_6$")

def fig4(data):
    fig,(ax,)=fig_axes(1,8.1,5.40,(-.8,15.8),(-.8,25.8))
    fig.subplots_adjust(top=.87,bottom=.13)
    dec=[v[0] for v in data["decision"]]; map_base(ax,dec)
    by_id={int(i):((x,y),(u,v)) for i,x,y,u,v,*_ in data["cut"]}
    hits=[abs(v[0]) for v in data["hit"]]
    for n,sign in data["neighbor"]:
        if n not in hits: line(ax,by_id[n],"#75c6cd" if sign==-1 else "#d990bc",1.4)
    for j,h in enumerate(hits):
        a,b=by_id[h]; line(ax,[a,b],GREEN,1.45)
        mid=(np.array(a)+b)/2
        normal=np.array([.67,.34]) if abs(a[0]-b[0])<.25 else np.array([0,.54])
        if j==0: normal=np.array([0,-.60])
        if j==1: normal=np.array([.85,-.30])
        if j==8: normal=np.array([.6,-.62])
        label(ax,*(mid+normal),f"$p_{{{j}}}$",10,color=GREEN)
    dashed(ax,route); disk(ax,route[0],.255,ORANGE)
    for i,r in enumerate(rings[1:],1):
        p=np.mean(r,axis=0)
        if i==4: p=(14,11.45)
        label(ax,*p,LETTER[dec[i]],10,color=SIDE[dec[i]],weight="bold")
    save(fig,4,"从有向通道序列读出全局策略",
         "绿色为依次跨过的通道；浅蓝、粉色为两侧的邻接通道。外边界收到相反决定，归为 X。")
    return hits,dec

def fig5(data):
    fig,axs=fig_axes(2,10.8,4.6,(0,6.4),(0,10))
    ax=axs[0]; title(ax,"(a)  行人对行人")
    for x in (ego[0],end[0]): line(ax,[(x,.22),(x,6.20)],GRAY,1,(0,(2,3)))
    line(ax,[ego,end]); disk(ax,ego,.19,ORANGE); disk(ax,end,.075,INK)
    arrow(ax,(2.12,3.15),(3.38,3.15),scale=13)
    for x,y,s in [(1.83,2.76,"$p$"),(7.42,2.80,"$p'$"),(2.81,3.44,"$v$"),
                  (.81,2.62,"$a_B$"),(9.18,3.7,"$a_F$"),(5.4,6.0,"$a_L$"),(4.3,.46,"$a_R$")]:
        label(ax,x,y,s,12,color=GREEN if "a_" in s else INK)
    for (a,b),(d,) in zip(agents,data["agent"]):
        line(ax,[a,b],GRAY,1); disk(ax,b,.069,GRAY)
        disk(ax,a,.205,YELLOW,SIDE[d],1.6); label(ax,*a,LETTER[d],7,color=INK,weight="bold")
    ax=axs[1]; title(ax,"(b)  行人对有向障碍边")
    line(ax,[(.2,edge_a[1]),(9.8,edge_b[1])],GRAY,1,(0,(2,3)))
    poly(ax,[edge_a,edge_b,(7.52,4.53),(6.86,4.64),(5.4,5.0),(4.7,4.87),(3.6,4.66),(2.53,4.55)],
         WALL,"none",0)
    line(ax,[edge_a,edge_b],INK,1.8)
    for p,s in [(edge_a,"$a$"),(edge_b,"$b$")]:
        line(ax,[(p[0],.22),p],GRAY,1,(0,(2,3)))
        disk(ax,p,.07,INK); label(ax,p[0]+.16,p[1]-.31,s,12)
    for x,y,s in [(4.9,5.87,"$o_B$"),(.99,1.10,"$o_L$"),(4.70,.95,"$o_M$"),(9.07,1.02,"$o_R$")]:
        label(ax,x,y,s,13,color=GREEN)
    for (a,b),(d,) in zip(observers,data["edge"]):
        line(ax,[a,b],SIDE[d],1.3); disk(ax,b,.074,SIDE[d]); disk(ax,a,.2,ORANGE)
        label(ax,*a,LETTER[d],7,color=INK,weight="bold")
    save(fig,5,"由预测位移判定绕行侧","大圆为起点，小点为预测终点。L / R / X 为本地分类器的输出；(b) 中每个橙圆代表一个独立例子。")

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def main():
    data=probe()
    diagonals=triangulate()
    fig1(data); fig2(data,diagonals); fig3(); hits,dec=fig4(data); fig5(data)
    descriptions=[
        ("同一障碍的全局与局部冲突",2,"三联画、原计划在方柱上方、局部选择右绕、修正路线改从两柱之间走。",
         "全局与替代折线为构造示例。三条可见边及一名邻人的 L/R 使用 velocity_strategy 计算；半平面扇区用射线与障碍求交，仅说明前向遮挡。",
         "原图的坐标、速度、预测窗和规划器搜索状态未知；未重演动态改道决策。"),
        ("同一场景的两种导航网格",3,"外轮廓、四个内障碍与双面板，绿色表示通道。",
         f"左侧为独立约束剖分，确定性选取最短合法对角线，共 {len(diagonals)} 条。右侧为本地规划器 setup_planner/medial 在同一多边形输入上给出的 {len(data['cut'])} 条中轴净空极小截线。",
         "按原图拓扑手工给定整数坐标，长度比例、剖分选边与净空平台的代表点不能核实为作者原值。"),
        ("对移动邻人与静态障碍的拓扑决定",4,"保留四个障碍、六名邻人及原图 L/R/X 分配。移动邻人带灰色箭头。",
         "按论文图 3 的策略例直接编码对象标签，虚线路径由三次 Bézier 曲线生成。此图给出一组策略输入，邻人标签没有从瞬时位置反推。",
         "没有逐帧状态、具体速度或预测窗；箭头与曲线坐标为重绘。"),
        ("带方向的通道及邻接对象",4,"同图 2 的轮廓，沿给定折线按顺序标记通道，外边界的相反写入合并为 X。",
         f"给定一条穿过上下走廊的折线后，用 path_cuts/strategy 计算。通道数 {len(hits)}，有向截线索引 {[v[0] for v in data['hit']]}，按外边界、左柱、下廊上柱、下廊下柱、L 形障碍顺序的决定为 {[LETTER[v] for v in dec]}。邻接截线来自同一半边表。",
         "坐标来自结构性重绘；折线为给定输入，未经 A* 搜索。作者原始折线、网格和编号未提供。"),
        ("行人–行人和行人–障碍边的预测区域",5,"两幅图分别按运动段和有向边划分空间，预测末位置、左右及未定均显式标出。",
         f"图中的所有测试在归一化时窗 τ=1 中直接调用 velocity_strategy，按脚本输入顺序，邻人 {[LETTER[v[0]] for v in data['agent'][:len(agents)]]}；有向边 {[LETTER[v[0]] for v in data['edge'][:len(observers)]]}。",
         "初始与终止位置按原图的分类情况另行构造，作者精确数值未知。")]
    items=[]
    for i,(title_,page,kept,source,unknown) in enumerate(descriptions,1):
        name=f"fig{i}.png"; path=HERE/name
        with Image.open(path) as im: size=list(im.size); im.verify()
        items.append(dict(id=f"fig{i}",image=name,title=title_,kind="原理重绘",paper_page=page,
                          retained=kept,basis=source,unknown=unknown,dimensions_px=size,sha256=sha(path)))
    source_files=["paper.pdf","experiment/model.hpp","experiment/planning.cpp","experiment/local.cpp",
                  "workbench_run/method_plates/probe.cpp","workbench_run/method_plates/redraw.py"]
    manifest=dict(status="非实测；独立绘制的方法原理示意",command="python workbench_run/method_plates/redraw.py",
                  dependencies="Python 3、NumPy、Matplotlib、Pillow、C++17 编译器、仓库内 Boost 头文件，中文字体 Microsoft YaHei / Noto Sans CJK SC / SimHei。",
                  paper_reference="W. van Toll and J. Pettré, Computers & Graphics 89 (2020), 24–37, Figs. 1–5, §§3–4.",
                  sources={k:sha(ROOT/k) for k in source_files},items=items)
    (HERE/"manifest.json").write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print("Verified 5 PNGs;",len(hits),"route crossings;",len(diagonals),"triangulation diagonals.")

if __name__=="__main__": main()
