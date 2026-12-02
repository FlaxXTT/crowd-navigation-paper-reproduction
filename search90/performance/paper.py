"""Extract the 108 filled bars directly from vector paths on p. 35."""
from collections import defaultdict
from pathlib import Path
import statistics
import fitz
from measure import VARIANTS,csv_out,save,sha,ROOT,P

pdf=ROOT/'paper.pdf'
doc=fitz.open(pdf)
page=doc[11]
bars=defaultdict(list)
for shape in page.get_drawings():
    if not shape['fill'] or len(shape['items'])!=1:continue
    item=shape['items'][0]
    if item[0]!='re':continue
    box=item[1]
    if 16.5<box.width<16.7 and 50<box.y0<190:bars[round(box.x0)].append(box)
assert len(bars)==9 and all(len(x)==12 for x in bars.values())
rows=[];totals=[]
baseline=189.4265
scale=(189.4265-59.7181)/20
for arm,x in zip(VARIANTS,sorted(bars)):
    layers=sorted(bars[x],key=lambda b:b.y0,reverse=True)
    ys=[baseline]+[r.y0 for r in layers]
    heights=[(a-b)/scale for a,b in zip(ys,ys[1:])]
    for i,(r,v) in enumerate(zip(layers,heights),1):
        rows.append(dict(variant=arm,stage=i,x_pt=r.x0,top_pt=r.y0,bottom_fill_pt=r.y1,us_agent_frame=v,share=v/sum(heights)))
    top=sorted(range(1,13),key=lambda i:heights[i-1],reverse=True)
    totals.append(dict(variant=arm,vector_total_us=sum(heights),top3=' '.join(map(str,top[:3])),
        share_394=sum(heights[i-1] for i in (3,9,4))/sum(heights)))
csv_out(P/'paper_stages_estimated.csv',rows)
csv_out(P/'paper_totals_estimated.csv',totals)
page.get_pixmap(matrix=fitz.Matrix(1.6,1.6),clip=fitz.Rect(48,45,550,211)).save(str(P/'figure10_crop.png'))
doc.close()
