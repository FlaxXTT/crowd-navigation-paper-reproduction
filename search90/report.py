"""Render the selected reproduction report from published scores and discovery outputs."""
import base64
import html
import io
import json
import sys
import zipfile
from pathlib import Path

# Keep the experiment directory named bottleneck out of dependency resolution.
# pandas uses the same name for its optional numeric extension.
if sys.path and sys.path[0] == str(Path(__file__).resolve().parent):
    sys.path.pop(0)

import fitz
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon
import numpy as np
import pandas as pd
from PIL import Image

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
MODEL="doors_friction_video3_aligned"
RESULT=HERE/"study"/MODEL
DISCOVERY=20201203
DISC=RESULT/str(DISCOVERY)
RAW=DISC/"raw"
GEOM=DISC/"inputs/scenes"
SCORE=DISC/"score"
OUT=HERE/"阶段报告.html"
ORIGINAL=ROOT/"人群导航论文复现报告.html"
PAPER=ROOT/"comparison/paper_tables.csv"
SCENES={"ut_one":"单向", "ut_two":"双向", "ut_guide":"双向＋引导"}
VN={"ca":"CA-Only","std":"Standard","std20":"Standard+2.0","std05":"Standard+0.5",
    "std01s":"Standard+0.1+Strict","streams":"Streams","streams20":"Streams+2.0",
    "streams05":"Streams+0.5","streams01s":"Streams+0.1+Strict","complete":"Complete+Strict"}
BLUE="#176c80";OCHRE="#bf7117";RED="#b44f3d";PURPLE="#825c83";DARK="#28343c"
plt.rcParams.update({"font.family":["DejaVu Sans","Microsoft YaHei"],"font.size":8,
                     "axes.spines.top":False,"axes.spines.right":False,"axes.unicode_minus":False})


def readj(p):return json.loads(p.read_text(encoding="utf8"))
def esc(v):return html.escape(str(v),quote=True)
def link(path,label):return f'<a href="{esc(path)}">{esc(label)}</a>'
def img(data):return "data:image/png;base64,"+base64.b64encode(data).decode()
def fig_img(fig):
    b=io.BytesIO();fig.savefig(b,format="png",dpi=170,bbox_inches="tight",pad_inches=.05,facecolor="white")
    plt.close(fig);return img(b.getvalue())
def source_img(d,x):
    raw=d.extract_image(x)["image"];stream=io.BytesIO()
    Image.open(io.BytesIO(raw)).convert("RGB").save(stream,"PNG",optimize=True)
    return img(stream.getvalue())
def table(head,rows,cls=""):
    return '<div class="scroll"><table class="'+cls+'"><thead><tr>'+''.join(f'<th>{esc(x)}</th>' for x in head)+'</tr></thead><tbody>'+''.join('<tr>'+''.join(f'<td>{esc(x)}</td>' for x in row)+'</tr>' for row in rows)+'</tbody></table></div>'
def row_layout(a,s):
    scene=readj(GEOM/(s+".json"));rings=scene["rings"]
    coords=np.array(rings[0]);lo,hi=coords.min(axis=0),coords.max(axis=0)
    a.set_facecolor("#e1e3e4");a.add_patch(Polygon(coords,facecolor="white",edgecolor="#9ea6aa",lw=.65,zorder=0))
    for i,r in enumerate(rings[1:],1):
        col="#0e47a1" if i in scene["guide"] else "#a4abad"
        a.add_patch(Polygon(r,facecolor=col,edgecolor=col,lw=.35,zorder=1))
    a.set(xlim=(lo[0],hi[0]),ylim=(lo[1],hi[1]),aspect="equal",xticks=[],yticks=[])
    for sp in a.spines.values():sp.set_visible(False)
    return lo,hi
def caption(a,t):a.set_title(t,loc="center",fontsize=8.7,color=DARK,pad=5)


def uturn_fig(two):
    settings=[("ut_two","std"),("ut_two","std20"),("ut_guide","std")] if two else [("ut_one",v) for v in ("ca","std","std20")]
    fig,axes=plt.subplots(1,3,figsize=(9,1.92),layout="constrained")
    for a,(scene,v) in zip(axes,settings):
        row_layout(a,scene);tr=pd.read_csv(RAW/(scene+"__"+v)/"trace.csv");tr=tr[(tr.t==120)&(tr.arrived==0)]
        for color,d in [(OCHRE,0),(PURPLE,1)]:
            pts=tr[tr.direction==d]
            a.scatter(pts.x,pts.y,s=2.3,color=color,linewidths=0,alpha=.78,zorder=2)
        caption(a,"Standard + guidance" if scene=="ut_guide" else VN[v])
    return fig_img(fig)


def demo_fig():
    fig,axes=plt.subplots(1,3,figsize=(9,2.12),layout="constrained")
    for a in axes:row_layout(a,"demo")
    for a,t in zip(axes,("Initial scene and plan","Hero trajectories","Standard+2.0 path changes")):caption(a,t)
    traces={}
    for v,c in [("ca",PURPLE),("std",OCHRE),("std20",RED)]:
        tr=pd.read_csv(RAW/("demo__"+v)/"trace.csv");q=tr[tr.id==0];traces[v]=tr
        axes[1].plot(q.x,q.y,color=c,lw=1.05,zorder=3,label=VN[v])
    init=traces["std20"].query("t==0")
    for first,last,c in ((0,0,RED),(1,2,PURPLE),(3,7,"#359453"),(8,25,BLUE),(26,34,OCHRE)):
        q=init[init.id.between(first,last)];axes[0].scatter(q.x,q.y,color=c,s=5,zorder=3)
    # Only the geometry and marker positions from this exact run are shown.
    req=(GEOM/"demo.scene").read_text().splitlines()
    n=int(req[0].split()[1]);lead=req[2+n].split();goal=list(map(float,lead[3:5]))
    axes[0].scatter(*goal,color="#137c42",marker="*",s=24,zorder=3)
    caption(axes[0],"Initial scene")
    q=traces["std20"].query("id==0");axes[2].plot(q.x,q.y,c=RED,lw=1.2,zorder=2)
    e=pd.read_csv(RAW/"demo__std20/events.csv").query("id==0 and kind=='path_change'")
    axes[2].scatter(e.x,e.y,facecolors="none",edgecolors=DARK,s=14,lw=.65,zorder=3)
    for j,z in enumerate(e.head(4).itertuples(),1):
        axes[2].annotate(str(j),(z.x,z.y),xytext=(2,3),textcoords="offset points",fontsize=6,color=DARK)
    return fig_img(fig)


def circle_fig():
    fig,axes=plt.subplots(1,4,figsize=(9,2.35),layout="constrained")
    stats=[]
    for a,(s,v) in zip(axes,[("circle","ca"),("circle","std"),("circle","std05"),("circle_guide","std")]):
        lo,hi=row_layout(a,s);o=(lo+hi)/2
        d=RAW/(s+"__"+v);p=pd.read_csv(d/"individuals.csv");tr=pd.read_csv(d/"trace.csv")
        done=p[p.arrived==1];t=done.end.max() if len(done) else p.end.max()
        for _,q in tr[tr.t<=t+1e-7].groupby("id"):
            p0=q.iloc[0];last=q.iloc[-1];h=np.arctan2(p0.y-o[1],p0.x-o[0])/(2*np.pi)%1
            color=plt.cm.hsv(h)
            a.plot(q.x,q.y,color=color,lw=.54,alpha=.48,zorder=2)
            a.scatter(last.x,last.y,s=3.2,color=color,linewidth=0,zorder=3)
        caption(a,"Standard + guidance" if s=="circle_guide" else VN[v])
        stats.append(f"{len(done)}/80 · {t:.1f} s")
    return fig_img(fig),stats


def perf_fig():
    f=HERE/"selected_performance/doors_friction/measurements.csv"
    source=pd.read_csv(ROOT/"comparison/paper_timing.csv").set_index("variant").total_us
    if not f.is_file():return None
    d=pd.read_csv(f);d=d[(d.threads==4)&(d.motion_verified==True)].groupby("variant").substeps_us_agent_frame.median()
    ids=[k for k in VN if k in source and k in d]
    if not ids:return None
    st=pd.read_csv(HERE/"selected_performance/doors_friction/stages.csv")
    st=st[st.threads==4].groupby(["variant","stage"]).us_agent_frame.median()
    fig,ax=plt.subplots(figsize=(7.2,2.7),layout="constrained");x=np.arange(len(ids));bottom=np.zeros(len(ids))
    palette=["#9fc4c7","#568e98","#1a6778","#bed8a8","#739c79","#447159","#f1dca6","#d5aa5d","#ba783e","#93604d","#ac8eaa","#76627e"]
    for stage in range(1,13):
        vals=np.array([st.get((k,stage),0.) for k in ids])
        ax.bar(x,vals,bottom=bottom,color=palette[stage-1],width=.66,label=str(stage));bottom+=vals
    ax.set(xticks=x,xticklabels=[VN[k] for k in ids],ylabel="µs / agent / frame");ax.tick_params(axis="x",labelrotation=25,labelsize=6.1)
    ax.legend(loc="upper center",bbox_to_anchor=(.5,1.17),ncol=12,frameon=False,fontsize=6.2,handlelength=.7,columnspacing=.6)
    ax.grid(axis="y",alpha=.15)
    return fig_img(fig),len(ids),int(sum(abs(d[k]-source[k])<=.1*source[k] for k in ids))


def plate(title,paper,local,note):
    def panel(src,lab):
        return f'<figure><figcaption>{esc(lab)}</figcaption><button type="button" class="zoom" aria-label="放大{esc(lab)}"><img loading="lazy" alt="{esc(title+lab)}" src="{src}"></button></figure>'
    return '<article class="plate"><h3>'+esc(title)+'</h3><div class="pair">'+panel(paper,'论文原图')+panel(local,'所选模型 · 发现种子 20201203')+'</div><p>'+esc(note)+'</p></article>'


def grades():
    # Only the externally published aggregate may provide holdout values.
    published=HERE/"acceptance/summary.csv"
    acceptance={}
    if published.is_file():
        acceptance={int(z.seed):z for z in pd.read_csv(published).itertuples()}
    rows=[]
    for seed in [20201203,71001,81001,81002,81003]:
        cohort="发现" if seed in (20201203,71001) else "保留"
        if seed in acceptance:
            r=acceptance[seed];counts=[f"{getattr(r,k)}/82" for k in SCENES]
            rows.append([cohort,seed,f"{r.points:.2f}",f"{r.unknown:.2f}",*counts,"通过" if str(r.passed).lower()=="true" else "未通过","独立汇总"])
        elif cohort=="发现" and (RESULT/str(seed)/"score/score.json").is_file():
            s=readj(RESULT/str(seed)/"score/score.json");n=s["numbers"]
            rows.append([cohort,seed,f"{s['verified_points']:.2f}",f"{s['unverified_points']:.2f}",
                *[f"{n[k]}/82" for k in SCENES],"通过" if s["passed"] else "未通过","自动项，待独立汇总"])
        else:rows.append([cohort,seed,"待汇总","—","—","—","—","—","—"])
    return rows,acceptance


def movement_evidence():
    transfer=HERE/'speed_transfer/results_1800.csv'
    bounds=HERE/'speed_transfer/moving_bounds.csv'
    if not transfer.is_file() or not bounds.is_file():
        return ''
    b=pd.read_csv(bounds)
    b=b[(b.scene=='ut_guide')&(b.variant=='streams')].sort_values('seed',ascending=False)
    first=b.iloc[0]
    intervals=[('论文表 3',first.paper_low,first.paper_high)]
    intervals.extend((str(row.seed),row.local_low,row.local_high) for row in b.itertuples())
    fig,ax=plt.subplots(figsize=(6.4,1.85))
    for i,(label,lo,hi) in enumerate(intervals):
        color='#ba5e37' if i==0 else '#166c66'
        ax.plot([lo,hi],[i,i],lw=7,color=color,solid_capstyle='butt')
        ax.text(hi+.004,i,f'{lo:.3f}–{hi:.3f}',va='center',fontsize=9)
    ax.set_yticks(range(3),['Paper',*[str(int(k)) for k in b.seed]])
    ax.set_xlim(.99,1.25);ax.set_ylim(2.6,-.6);ax.set_xlabel('m/s')
    ax.spines[['top','right','left']].set_visible(False);ax.grid(axis='x',alpha=.18)
    fig.tight_layout()
    graph=fig_img(fig)
    section='<section id="movement"><h2>引导通行时，行人走得有多快？</h2>'
    section+='<figure><figcaption>引导 Streams · 速度至少为 0.5 m/s 的时段 · 人时加权平均速率可行区间</figcaption><img style="width:100%;max-width:650px;height:auto" alt="论文区间约 1.023 至 1.044 米每秒，两个发现种子的区间均在 1.16 米每秒以上" src="'+graph+'"></figure>'
    section+='<p>即使计入原表的舍入误差，两个发现组的下界仍比论文上界高至少 0.12 m/s。区间由平均路程、用时和慢行时长限定。</p>'
    obs=pd.read_csv(transfer)
    values=[]
    for seed in (20201203,71001):
        for scene,label in [('ut_one','单向'),('ut_guide','引导')]:
            rows=obs[(obs.seed==seed)&(obs.variant=='streams')&(obs.scene==scene)].set_index('mode')
            values.append([str(seed),label,*[f'{rows.loc[m,"SlowTime_mean"]:.3f}' for m in ('nominal','adjusted')]])
    section+='<details><summary>把避碰采样速度接到流速调整层后</summary>'+table(['发现种子','180 s 短测','标称半径 · 慢行秒数','调整半径 · 慢行秒数'],values)
    section+='<p>'+link('speed_transfer/results.md','计算依据及三层速度记录')+'　'+link('motion_policy/results.md','同期作者限幅和视向的分开检验')+'</p></details>'
    section+='<details><summary>有限墙段的首次接触</summary><p>斜向墙端的解析夹具中，旧核在 1.3173 s 报接触，修正后为 1.0000 s。两个发现种子的双向 Standard 合格人数分别由 133 降至 86、由 141 降至 114，论文为 37。四个双向变体合计 36 个数值，命中数分别从 11 到 3、从 5 到 6。</p><p>'+link('interfaces_audit/results.md','夹具、独立裁决与 300 s 逐格对照')+'</p></details>'
    if (HERE/'density_speed/comparison.csv').is_file():
        raw=pd.read_csv(HERE/'density_speed/cells.csv')
        subset=raw[(raw.scene=='ut_guide')&(raw.variant=='streams')&(raw.field=='Time_mean')]
        section+='<h3>密度分母与引导通行</h3>'+table(['发现种子','论文用时（s）','完整半圆（s）','扣除遮挡（s）'],
            [[str(r.seed),f'{r.target:.2f}',f'{r.baseline:.2f}',f'{r.local:.2f}'] for r in subset.itertuples()])
        section+='<p>'+link('density_speed/results.md','全表对照及 Complete 的行为退化')+'</p>'
    if (HERE/'orbit/same_state.png').is_file():
        image_data=img((HERE/'orbit/same_state.png').read_bytes())
        section+='<h3>只剩最后一人，为何还在绕圈？</h3><figure><figcaption>Circle · 黑点为两条轨迹的共同起点，绿圈为到达区域</figcaption><button class="zoom" aria-label="放大折返对照图"><img alt="灰线持续绕过目标，红线在同一状态切换选速规则后进入目标" src="'+image_data+'"></button></figure>'
        section+='<p>灰线按原代价走到 180 秒。红线只在其余 79 人离开后取消目标盘之后的碰撞惩罚，两人分别在 1.3 秒和 9.7 秒后抵达。到达半径均为 0.5 m。</p><p>'+link('orbit/results.md','路径证据与完整场景核验')+'　'+link('orbit/intervention.csv','同状态干预记录')+'</p>'
        cf=HERE/'orbit/comparison.csv'
        if cf.is_file():
            vals=pd.read_csv(cf)
            section+=table(['发现种子','表 1 / 82','表 2 / 82','表 3 / 82','单向七效应','Circle 七组到达'],
                [[str(r.seed),r.ut_one,r.ut_two,r.ut_guide,'通过' if r.all_7_time_signs else '未通过','通过' if r.circle_all_7 else '未通过'] for r in vals.itertuples()])
    return section+'</section>'


def body():
    primary=readj(SCORE/"score.json");numeric=pd.read_csv(SCORE/"numeric.csv");paper=pd.read_csv(PAPER)
    directions=pd.read_csv(SCORE/"direction.csv");sec=pd.read_csv(SCORE/"sections.csv")
    grade,files=grades()
    def val(s,v,field,who):
        r=numeric[(numeric.scene==s)&(numeric.variant==v)&(numeric.field==field)]
        return None if r.empty else float(r.iloc[0][who])
    def printable(x):return "—" if x is None or pd.isna(x) else f"{x:.2f}"
    numeric_summary=[];numerical=[]
    for s,label in SCENES.items():
        matches=primary["numbers"][s];numeric_summary.append([label,matches,82,f"{matches/82:.1%}",f"{74-matches:+d}" if matches<74 else "已达到"])
        detailed=[]
        for v,vname in VN.items():
            for who,who_label in [("paper","论文"),("local","本地")]:
                n=val(s,v,"N",who)
                cells=[]
                for f in ["Dist","Time","AvgSpeed","SlowTime"]:
                    mean=val(s,v,f+"_mean",who);sd=val(s,v,f+"_sd",who)
                    cells.append("—" if mean is None else printable(mean)+" ± "+printable(sd))
                detailed.append([vname,who_label,"—" if n is None else str(int(n)),*cells])
        numerical.append('<details><summary>'+label+' UTurn · 十个变体的原值与重建值</summary>'+table(["变体","来源","人数","路程 (m)","旅行时间 (s)","平均速率 (m/s)","慢行时间 (s)"],detailed)+'</details>')
    effect=[]
    for e in directions.itertuples():
        op=val("ut_one",e.variant,"Time_mean","paper")-val("ut_one",e.control,"Time_mean","paper")
        effect.append([VN[e.variant],VN[e.control],f"{op:+.2f}",f"{e.effect_s:+.2f}","相同" if e.matched else "不同"])
    circle,stats=circle_fig()
    with fitz.open(ROOT/"paper.pdf") as origin:
        perf_source=img(origin[11].get_pixmap(matrix=fitz.Matrix(2.2,2.2),clip=fitz.Rect(39,49,569,206)).tobytes("png"))
        plates=[plate("图 6　单智能体的路径和改道",source_img(origin,132),demo_fig(),
            "从左至右分别为起始场景、三种主角轨迹、Standard+2.0 的换路位置。本地绘出所有换路事件，数字标记最先四次。紫色、褐色、红色轨迹依次对应 CA-Only、Standard、Standard+2.0。"),
            plate("图 7　单向 UTurn",source_img(origin,152),uturn_fig(False),"两侧均在 120 s 取样。三幅依次为 CA-Only、Standard、Standard+2.0；每个点代表一名当时在场的行人。"),
            plate("图 8　双向 UTurn",source_img(origin,154),uturn_fig(True),"120 s 快照。橙色从左上出发，紫色从左下出发；最右为五处障碍启用引导。"),
            plate("图 9　Circle 四种情形",source_img(origin,165),circle,
                "本地各面板的到达数和末次到达时刻依次为 "+"；".join(stats)+"。每条线为实际轨迹，末点补绘当时或此前最后一次记录的位置。论文按最后一个未受阻者到达取帧，原始精确时刻未知。")]
    ev=pd.read_csv(RAW/"demo__std20/events.csv").query("id==0 and kind=='path_change'")
    dm=[]
    for v in ("ca","std","std20"):
        q=pd.read_csv(RAW/("demo__"+v)/"individuals.csv").query("id==0").iloc[0]
        dm.append([VN[v],"受阻" if v!="std20" else "到达",f"{q.end:.1f} s 到达" if q.arrived else f"{q.end:.0f} s 尚未到达"])
    sc_map={r.section:r for r in sec.itertuples()}
    per=perf_fig()
    links=lambda path,txt:link("../"+path,txt)
    header='''<header><h1>人群导航的拓扑策略</h1></header>'''
    assessment='''
    <section id="assessment">
    <h2>复现结论</h2>
    <p class="lead"><strong>独立复现研究已完成，论文结果部分重现。</strong> 全局规划与局部避碰共享绕行策略后，单向用时、双向通行和引导分流的主要趋势均得到支持。双向基础版的拥堵程度、逐表数值和 Demo 改道序列仍有实质差异。</p>
    <table><thead><tr><th scope="col">论文观察</th><th scope="col">独立核对</th></tr></thead><tbody>
    <tr><td>策略增强使单向行人更快抵达</td><td>三个保留种子共 21/21 个对照同向。Standard+2.0 在论文中节省 13.17 秒，本地节省 12.42–13.59 秒。</td></tr>
    <tr><td>重新选路和环境引导可以缓解双向拥堵</td><td>三个种子均重现主要方向。双向 Standard 有 113–128 人合格，原文为 37 人。</td></tr>
    <tr><td>Circle 的绕行效果</td><td>七个增强配置全员抵达，引导组 80 人按同方向绕行。两项均使用固定场景。</td></tr>
    <tr><td>Demo 的改道</td><td>三个主角结局一致。增强版接受 25 次换路，原文为 4 次。首次改道实际多走多少仍未知。</td></tr>
    <tr><td>实时开销</td><td>四线程测出可见区域和避碰通常占用最多时间。作者机器的绝对耗时和论文所述人群规模尚未验证。</td></tr>
    </tbody></table>
    <p>复现按可重跑性、主要结论、误差范围和差异披露评估。此前的逐单元 90% 带保留为定量诊断。<a href="https://sigsac.hosting.acm.org/ccs/CCS2025/call-for-artifacts/">ACM 制品评估口径</a> · <a href="README.md">代码与复算入口</a></p>
    </section>'''
    nstat=primary["numbers"]
    hold=[files[k] for k in (81001,81002,81003) if k in files]
    held_intro=''
    if len(hold)==3:
        earned=[r.points for r in hold]
        held_intro=f'按前期项目自定的严格逐项口径，三个保留种子的加权分为 {min(earned):.2f}–{max(earned):.2f}/100。'
        if all(str(getattr(r,key)).lower()=="true" for r in hold for key in ("all_7_time_signs","two_way_benefit","guidance_benefit","circle_all_7")):
            held_intro+='三个种子均满足四项核心行为门。'
    lead=(f'<section id="overview"><h2>逐项误差概览</h2><p>{esc(held_intro)}发现种子 20201203 的三张 UTurn 表分别命中 {nstat["ut_one"]}、{nstat["ut_two"]}、{nstat["ut_guide"]} 项，每表共 82 项。</p>'
          '<p class="meta">模型 <code>'+esc(MODEL)+'</code>　'+links('人群导航论文复现报告.html','首次盲复现及全部原始图组')+'　'+link('protocol.md','预登记评分口径')+'</p></section>')
    score_block='<section id="scores"><h2>前期逐项诊断</h2><p>以下保留原来登记的 90 分检查及三表逐数字命中数。未知分表示证据不足的权重。随机种子改变 UTurn 的发放样本。Demo 与图 9 的输入固定，各提供一份场景证据。</p>'+table(["组别","种子","得分","未知分","表 1 单向","表 2 双向","表 3 引导","旧门槛","证据"],grade)
    if files:
        sf=HERE/'acceptance/sections.csv'
        if sf.is_file():
            subs=pd.read_csv(sf);subs=subs[subs.seed==DISCOVERY].set_index("section")
            if {"method","performance"}<=set(subs.index):
                mv,pv=subs.loc["method"],subs.loc["performance"]
                score_block+=f'<p>独立核验中，方法项已验证 {mv.points:g}/{mv.max_points:g} 分，性能项已验证 {pv.points:g}/{pv.max_points:g} 分。每个种子的未知权重均单列，可与已证实未命中的条目区分。</p>'
        score_block+='<p>'+link('acceptance/summary.csv','统一评分')+'　'+link('acceptance/sections.csv','逐项得分与未知权重')+'</p>'
    score_block+='</section>'
    numbers='<section id="numbers"><h2>UTurn 数值与时间方向</h2><p>下列逐项对照采用发现种子 20201203。每张表包含十个合格人数及九个非空变体的四项均值、标准差。容差为原值绝对值的 10% 或半个刊载末位，两者取较大者。</p>'+table(["场景","命中","总数","命中率","距 74 项尚差"],numeric_summary)+''.join(numerical)+'<h3>增强方案相对本家族基线的旅行时间变化</h3><p>负值表示该组符合窗口的行人平均旅行时间缩短。各变体的合格人群可不同，表中没有把不同变体的个体当作配对样本。</p>'+table(["增强变体","基线","论文 Δ(s)","本地 Δ(s)","方向"],effect)+'</section>'
    pl='<section id="figures"><h2>论文图与本地输出</h2>'+''.join(plates)+'</section>'
    behavior='<section id="behavior"><h2>Demo 与 Circle 的行为核对</h2>'+table(["Demo 变体","论文主角结局","本地主角结局"],dm)+f'<p>论文有四次改道。本地 Standard+2.0 接受 {len(ev)} 次替换；按原有评分文件，前四次在真实外框 5% 宽容差内命中 {int(sc_map["demo_marker_positions"].hits)}/4。</p>'
    circle_rows=[[VN[k],v,80-v] for k,v in primary["circle"].items()]
    behavior+='<p><b>所选模型的 Demo。</b>主角在 3.8 s 首次接受换路，局部避碰要求从小柱另一侧绕行。这个事件的同点新旧计划长度差、以及它实际增加的步行路程，均缺少对应量测。</p><p><b>历史 UTurn 个案。</b>行人 ID 10 在 5.4 s 首次接受替换，23.2 s 首次改变所走通道。其同点新旧计划长度差为 +1.3113 m；这是该 UTurn 个案的计划量。</p><p>'+link("audit/routing_verdict.md","首次改道原因与额外路程的独立二审裁决")+'</p><details><summary>Circle 各变体的到达与截尾人数</summary>'+table(["变体","已到达","观察结束仍未到达"],circle_rows)+'</details><p>'+link("behavior_checks/报告.md","核对引导绕向、中央人数与四个圈的位置")+'　'+link("demo_decision/报告.md","修复前的 3.8 s 可行路径反例")+'</p></section>'
    perf=''
    if per:
        graph,n,matched=per
        perf='<section id="performance"><h2>计算开销</h2>'+plate('图 10　单向 UTurn 的十二个计算步骤',perf_source,graph,f'所选模型在本机使用四线程实测，图例数字为步骤编号。按每人每帧微秒数直接计算，已有 {n} 种变体，其中 {matched} 种总耗时落入论文的 ±10% 带。作者与本机使用不同处理器，严格验收时绝对时间的可比性仍未知。')+'<p>'+link('selected_performance/doors_friction/measurements.csv','逐次测量与线程设置')+'　'+links('comparison/paper_timing.csv','论文总耗时转录')+'</p></section>'
    methods='<section id="methods"><h2>方法与证据</h2><details><summary>场景、规划与计量口径</summary><p>Circle 采用视频恢复的双圈、每圈 40 人；Demo 从静止画面恢复墙面与紫色阻挡，两排逆向与一排同向配角每 1.5 s 补充。UTurn 使用视频标定和每秒三人的发放。单向、双向、带引导场景使用同一套行为参数。</p><p>所选模型采用历史碰撞避让内核；原搜索返回空时再检查门户之间的可行连接。切向接触项采用隐式阻尼，系数 60000，属于解盲后的实现选择。合格计量窗为实际加入晚于 50 s、到达早于 300 s。Circle、Demo 为确定性输入，跨种子重复不构成独立样本。</p></details><details><summary>原始数据与复跑入口</summary><p>'+link('inputs/视频溯源.md','作者补充视频与场景恢复')+'　'+link('study/'+MODEL+'/20201203/score/numeric.csv','246 项逐单元记录')+'　'+link('study/'+MODEL+'/20201203/score/sections.csv','已验证及未知权重')+'　'+link('report.py','阶段报告生成器')+'　'+links('paper.pdf','期刊 PDF')+'</p></details></section>'
    method_rows=[
        ('全局路径','在环境中轴上用 A* 选择通道，再在同一绕行类别内收紧路径，要求 0.5 m 净空。','deep/doors_friction/planning.cpp'),
        ('路径跟随','沿路径取最近的参考点，再向前找到可见的吸引点，前视距离上限 5 m。','deep/doors_friction/planning.cpp'),
        ('速度调整','Streams 用前方邻人的流向和速度调整行人偏好速度。局部密度和两个方向的夹角决定调整幅度。','historical_kernel/build/local.cpp'),
        ('碰撞规避','在半圆内比较 15 个方向、两档速度，共 30 个候选，结合预测碰撞距离与速度、角度代价选择下一速度。','historical_kernel/report.md'),
        ('冲突时重规划','将路径和候选速度转为面对各障碍时的左绕、右绕或未定。当上下层绕向冲突时，策略增强变体可请求满足新绕向的路径。','door_graph.inc'),
    ]
    story='<section id="story"><h2>作者怎样让规划与避碰配合</h2><p>全局路径可能要求从柱子左边走，眼前的人流却把行人引向右边。作者把两层决策都写成绕行方向，让行人在冲突时重新选路。</p>'
    for name,description,path in method_rows:
        story+='<details><summary>'+esc(name)+'</summary><p>'+esc(description)+'　'+link(path,'实现与依据')+'</p></details>'
    story+='</section>'
    diagnosis='<section id="residuals"><h2>差距集中在哪里</h2><p>保留种子 81001 的单向表中，合格人数命中 10/10，路程、用时和速度的均值各命中 9/9。慢行时长的均值只命中 1/9，标准差为 0/9。双向场景还存在通行量偏差，Standard 的合格人数为 113，原文为 37。</p><details><summary>两项已检验的原因</summary><table><thead><tr><th>发现集单因素试验</th><th>结果</th></tr></thead><tbody><tr><td>'+link('wall_response/report.md','触墙时保留沿墙运动')+'</td><td>单次触墙能保留切向速度，两个种子的通行量没有稳定改善。</td></tr><tr><td>'+link('stream_perception/results.md','流成员筛选与速度视锥')+'</td><td>三种改法的单向慢行变化均随种子反号。</td></tr></tbody></table></details><p>'+link('acceptance/numeric_by_metric.csv','全部种子、场景和指标的逐项命中')+'</p></section>' if 81001 in files else ''
    late=''
    path=HERE/'bottleneck/late_arrivals.png'
    if path.exists():
        late='<section id="late"><h2>双向 Standard 多出了哪些到达者？</h2>'
        late+='<figure><figcaption>每点一名满足原统计窗的行人，颜色表示最后一次穿过中央柱的哪一侧</figcaption><button class="zoom" aria-label="放大到达时刻与用时对照"><img alt="两组发现数据各有 31 和 27 人用时至少 180 秒，论文的矩上界最多允许一人" src="'+img(path.read_bytes())+'"></button></figure>'
        late+='<p>原表 37 人的用时为 81.81 ± 22.48 s。计入末位舍入，旅行至少 180 s 的最多 1 人。锁定版本的两组共 58 名这类行人，57 人最终都从中央柱内侧通过。</p>'
        late+='<details><summary>120 秒时堵塞已经有多大差别？</summary>'+table(['两条直臂中的下游颜色占比','论文图 8','发现 20201203','发现 71001'],[['Standard','4.4%','21.5%','27.4%'],['Standard+2','44.5%','43.8%','46.1%']])+'<p>上臂的紫色与下臂的橙色计作下游颜色，分母为两条直臂内的全部人群着色面积。</p>'
        arm_image=HERE/'bottleneck/downstream_arms.png'
        if arm_image.is_file():
            late+='<figure><button class="zoom" aria-label="放大直臂区域对照"><img alt="并排量测使用相同的直臂范围，两个本地发现画面均有更多下游颜色" src="'+img(arm_image.read_bytes())+'"></button></figure>'
        late+='</details>'
        late+='<p>'+link('bottleneck/results.md','人数上界、接触试验与数值验证')+'　'+link('bottleneck/passage_people.csv','逐人用时与穿越位置')+'</p></section>'
    return header+assessment+story+lead+score_block+numbers+diagnosis+late+movement_evidence()+pl+behavior+perf+methods


CSS='''
:root{color-scheme:light;--ink:#222e34;--sub:#506169;--blue:#106372;--rule:#d5dcdb;--paper:#fbfcfa}
*{box-sizing:border-box}body{margin:0;background:var(--paper);color:var(--ink);font-family:"Segoe UI","Microsoft YaHei",sans-serif;font-size:15px;line-height:1.65}
main,nav>div,footer>div{max-width:1360px;width:92%;margin:0 auto}nav{background:#17383e;color:#fff}nav>div{display:flex;align-items:center;justify-content:space-between;gap:20px;padding:11px 0}
nav strong{font-size:15px;letter-spacing:.08em}nav a{color:#e7f3f2;text-decoration:none;margin-left:17px;font-size:13px}a{color:var(--blue);text-underline-offset:3px}
header{padding:42px 0 27px;border-bottom:2px solid var(--ink)}.eyebrow{color:var(--blue);letter-spacing:.12em;font-weight:600;font-size:13px}
h1,h2,h3,p{margin:0}h1{font-size:clamp(34px,4.4vw,65px);line-height:1.18;letter-spacing:-.045em;margin:6px 0}.sub{font-size:19px;color:var(--sub)}
section{margin:36px 0}h2{font-size:25px;line-height:1.35;margin-bottom:12px}h3{font-size:18px;line-height:1.45;margin:20px 0 8px}
p{margin:8px 0 12px}.lead{max-width:940px;font-size:18px;line-height:1.65}.meta{font-size:13px;color:var(--sub)}code{font-size:12px;word-break:break-all}
.cards{display:grid;grid-template-columns:repeat(4,1fr);margin:20px 0;border-top:1px solid var(--rule);border-bottom:1px solid var(--rule)}
.cards div{padding:12px 16px;border-right:1px solid var(--rule)}.cards div:first-child{padding-left:0}.cards div:last-child{border:0}.cards span,.cards strong{display:block}.cards strong{font:600 36px/1.2 "Segoe UI",sans-serif;font-variant-numeric:tabular-nums;color:#154d57}.cards small{font-size:16px;color:var(--sub)}.cards span{font-size:13px;color:var(--sub)}
.scroll{overflow-x:auto;margin:7px 0 14px}table{width:100%;border-collapse:collapse;background:#fff;font-size:13px;font-variant-numeric:tabular-nums;white-space:nowrap}th,td{text-align:right;padding:7px 10px;border-bottom:1px solid #dce2df}th:first-child,td:first-child{text-align:left}th{background:#e9f0ed;font-weight:600;color:#345157}tbody tr:hover{background:#f1f6f4}
details{border-top:1px solid var(--rule);padding:9px 0}details:last-child{border-bottom:1px solid var(--rule)}summary{cursor:pointer;color:var(--blue);font-weight:600}details>p{margin-left:15px;max-width:900px}
.plate{border-top:2px solid #405d61;margin:18px 0 28px}.plate h3{margin-top:10px}.plate>p{color:var(--sub);font-size:13px}
.pair{display:grid;grid-template-columns:1fr 1fr;gap:12px}.pair figure{min-width:0}figure{margin:0;background:#fff;border:1px solid var(--rule);border-radius:3px;overflow:hidden}
figcaption{font-size:12px;padding:5px 9px;color:var(--sub);border-bottom:1px solid #e7ece9}.zoom{cursor:zoom-in;display:flex;align-items:center;justify-content:center;background:white;border:0;width:100%;padding:2px}.zoom img{display:block;max-width:100%;max-height:410px;height:auto;object-fit:contain}
dialog{box-sizing:border-box;max-width:96vw;width:max-content;max-height:94vh;border:1px solid var(--rule);padding:12px;border-radius:5px}dialog::backdrop{background:#10262bd9}dialog img{display:block;max-width:90vw;max-height:80vh;object-fit:contain}dialog button{display:block;margin-left:auto;padding:4px 10px;background:#f0f4f2;color:var(--ink);border:1px solid var(--rule);font:inherit;cursor:pointer}
footer{margin-top:38px;background:#eaf0ed;color:var(--sub);padding:16px 0;font-size:13px}
@media(max-width:780px){.pair{grid-template-columns:1fr}.cards{grid-template-columns:1fr 1fr}.cards div{padding:8px}.cards div:nth-child(2){border-right:0}nav>div{align-items:flex-start}nav a{margin-left:8px}header{padding-top:27px}}
@media print{nav,footer,dialog{display:none}body{background:white;font-size:11pt}main{width:100%}.pair{grid-template-columns:1fr 1fr}.plate{break-inside:avoid}.zoom{cursor:auto}}
'''
SCRIPT='''const box=document.querySelector("dialog");for(const b of document.querySelectorAll(".zoom")){b.addEventListener("click",()=>{const i=b.querySelector("img");const large=box.querySelector("img");large.src=i.src;large.alt=i.alt;box.showModal();});}box.querySelector("button").onclick=()=>box.close();box.addEventListener("click",e=>{if(e.target===box)box.close();});'''


def main():
    title="人群导航论文复现 · 阶段报告"
    text='<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>'+title+'</title><style>'+CSS+'</style></head><body>'
    text+='<nav aria-label="阶段报告导航"><div><strong>复现报告</strong><span><a href="#scores">计分</a><a href="#numbers">数值</a><a href="#figures">图像</a><a href="#methods">方法</a></span></div></nav><main>'+body()+'</main>'
    text+='<footer><div>'+link('../人群导航论文复现报告.html','返回首次盲复现报告及完整图集')+'</div></footer><dialog aria-label="放大图像"><button type="button">关闭</button><img alt=""></dialog><script>'+SCRIPT+'</script></body></html>'
    OUT.write_text(text,encoding="utf8")
    # Retain all original report bytes except for this single menu link. The blind
    # manifest and original archive are checked independently before touching it.
    in_manifest=ORIGINAL.name in readj(ROOT/"freeze/blind.json")["files"]
    with zipfile.ZipFile(ROOT/"freeze/blind.zip") as z:in_archive=ORIGINAL.name in z.namelist()
    if ORIGINAL.is_file() and not in_manifest and not in_archive:
        buf=ORIGINAL.read_bytes()
        new='<a href="search90/阶段报告.html">阶段报告</a>'.encode()
        anchor=b'<div class="links"><a href="#results">'
        if new not in buf:
            if buf.count(anchor)!=1:raise ValueError("Cannot locate unique original report menu")
            ORIGINAL.write_bytes(buf.replace(anchor,b'<div class="links">'+new+b'<a href="#results">',1))
    print(OUT)


if __name__=="__main__":main()
