"""Prepare compact reading crops, table facsimiles and executable-code references for the report."""
from pathlib import Path
import fitz
from ci import ROOT,HERE
from PIL import Image

# Crops exclude prose captions only. The original plates with captions remain available.
BOXES={'fig1':(42,54,568,177),'fig2':(301,54,559,143),'fig3':(42,54,299,209),
       'fig4':(311,54,568,222),'fig5':(32,54,289,164),'fig10':(42,54,568,207),
       'table1':(113,102,477,214),'table2':(113,253,477,367),'table3':(77,84,513,194)}
CODE={
 'geometry':('场景生成','scenes.py','def uturn(',28),
 'demo':('Demo 场景','scenes.py','def demo(',26),
 'circle':('Circle 布局','scenes.py','def circle(',13),
 'route':('净空路径','planning.cpp','Route plan(',23),
 'follow':('吸引点','planning.cpp','Vec attract(',32),
 'convert':('速度 → 绕行侧','local.cpp','Strategy velocity_strategy(',16),
 'sense':('邻域查询','local.cpp','Nearby perceive(',11),
 'streams':('Streams 调整','local.cpp','Vec streams(',34),
 'cost':('候选速度评分','local.cpp','const double lower=',24),
 'check':('接受重规划','sim.cpp','auto alternate=',10),
 'contact':('接触与积分','sim.cpp','a.v=a.v+',13),
 'tick':('分步计时','sim.cpp','auto measure=',6),
 'eligible':('筛选完成者','summarize.py','def eligible(',8),
 'stats':('逐人统计','summarize.py','def describe_ut(',14),
 'tests':('显著性检验','summarize.py','def test_groups(',18),
 'observation':('Circle 取帧','summarize.py','def circle_table(',24)
}

def clips():
    out=HERE/'display_crops';out.mkdir(exist_ok=True)
    pages=[2,3,4,4,5,8,9,9,10,12]
    with fitz.open(ROOT/'paper.pdf') as pdf:
        for key,box in BOXES.items():
            n=int(''.join(c for c in key if c.isdigit()))
            pg=pages[n-1] if key.startswith('fig') else 9 if n in (1,2) else 11
            pdf[pg-1].get_pixmap(matrix=fitz.Matrix(3.5,3.5),clip=fitz.Rect(*box),alpha=False).save(out/(key+'.png'))
        for n in range(6,10):
            p=pdf[pages[n-1]-1]
            imgs=sorted((i for i in p.get_image_info(xrefs=True) if i['width']>1500),key=lambda i:i['bbox'][1])
            sel=imgs[1 if n==8 else 0]
            # Use a page render so any embedding transformation / mask is respected.
            p.get_pixmap(matrix=fitz.Matrix(4,4),clip=fitz.Rect(*sel['bbox']),alpha=False).save(out/f'fig{n}.png')
    return out

def codes():
    entries={}
    for key,(name,file,needle,lines) in CODE.items():
        source=(ROOT/'experiment'/file).read_text(encoding='utf-8').splitlines()
        start=next(i for i,s in enumerate(source) if needle in s)
        entries[key]=dict(name=name,file='experiment/'+file,line=start+1,body='\n'.join(source[start:start+lines]))
    return entries
