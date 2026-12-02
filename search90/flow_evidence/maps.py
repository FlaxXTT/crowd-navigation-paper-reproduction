"""Normalized spatial mass per direction, with a fixed color scale in all nine panels."""
import json
import cv2
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon,Rectangle,Patch
import numpy as np
from check import ROOT,HERE,W,H,paper_images,segment,traced

plt.rcParams.update({'font.family':'Microsoft YaHei','axes.unicode_minus':False,'font.size':10})
sc=ROOT/'experiment/scenes'
d=ROOT/'search90/study/raw_video_aligned/20201203'
images=paper_images()
groups=[('期刊图 8',None,None),('冻结实现',ROOT/'runs/blind/raw',sc),('视频标定重建',d/'raw',d/'inputs/scenes')]
modes=[('ut_two','std','Standard'),('ut_two','std20','Standard+2.0'),('ut_guide','std','引导 Standard')]
fig,axes=plt.subplots(3,3,figsize=(12,6.9),layout='constrained')
for i,(label,raw,inputs) in enumerate(groups):
    for j,(scene,variant,title) in enumerate(modes):
        ax=axes[i,j]
        mask=segment(images[3+j]) if i==0 else traced(raw,inputs,scene,variant)[0]
        # Equal total mass within each color. One common linear scale and identical smoothing.
        means=mask.sum(axis=(1,2))
        fields=np.array([cv2.GaussianBlur(ch*(W*H/total),(0,0),4) for ch,total in zip(mask,means)])
        density=np.clip(fields/5,0,1)
        orange=np.array([.96,.55,.10]);purple=np.array([.46,.25,.62])
        rgb=(1-density[0,:,:,None]*(1-orange))*(1-density[1,:,:,None]*(1-purple))
        ax.imshow(np.clip(rgb,0,1),extent=(0,1,1,0),aspect=.5)
        # The gray outlines orient the reader. Use aligned artwork geometry for the author panel.
        rings=json.loads(((inputs or d/'inputs/scenes')/(scene+'.json')).read_text())['rings']
        ext=np.max(rings[0],axis=0)
        for idx,ring in enumerate(rings):
            pts=np.array(ring)/ext;pts[:,1]=1-pts[:,1]
            ax.add_patch(Polygon(pts,closed=True,facecolor=('#d7dadc' if idx else 'none'),
                                 edgecolor='#9ca4a7',lw=.6))
        ax.add_patch(Rectangle((.8,.4),.1,.2,fill=False,edgecolor='#163d4c',lw=.9,ls='--'))
        ax.set_xticks([]);ax.set_yticks([])
        for s in ax.spines.values():s.set_visible(False)
        if i==0:ax.set_title(title,fontweight='bold')
        if j==0:ax.set_ylabel(label,fontsize=11,fontweight='bold')
fig.suptitle('120 s 两向通行分布',fontsize=16,fontweight='bold')
fig.legend(handles=[Patch(color=orange,label='橙色：左上出发'),Patch(color=purple,label='紫色：左下出发'),
                    Patch(facecolor='none',edgecolor='#163d4c',ls='--',label='内侧瓶颈')],
           loc='outside lower center',ncols=3,frameon=False)
fig.savefig(HERE/'direction_maps.png',dpi=175)
