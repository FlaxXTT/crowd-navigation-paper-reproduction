"""Show the exact straight-arm regions used for the downstream-color measurement."""
import csv
import json
import runpy
from pathlib import Path

import cv2
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Ellipse,Polygon,Rectangle

DIR=Path(__file__).resolve().parent
SEARCH=DIR.parent
BASE=SEARCH/'study/doors_friction_video3_aligned'


def main():
    metrics={(r['mode'],int(r['seed'])):float(r['downstream']) for r in csv.DictReader(
        (DIR/'spatial_120.csv').open()) if r['variant']=='std'}
    image=runpy.run_path(str(SEARCH/'flow_evidence/check.py'))['paper_images']()[3]
    fig,axes=plt.subplots(3,1,figsize=(8.2,9))
    axes[0].imshow(cv2.cvtColor(image,cv2.COLOR_BGR2RGB),extent=(0,40,0,20))
    axes[0].set_title(f'Paper Figure 8(a)   |   {metrics["paper",0]:.1%} downstream color',loc='left')
    for ax,seed in zip(axes[1:],(20201203,71001)):
        case=BASE/str(seed)
        walls=json.loads((case/'inputs/scenes/ut_two.json').read_text())['rings']
        ax.set_facecolor('#e6e8e8')
        ax.add_patch(Polygon(walls[0],facecolor='white',edgecolor='#9aa3a5',lw=.7))
        for p in walls[1:]:
            ax.add_patch(Polygon(p,facecolor='#aaa9a4',edgecolor='none'))
        for r in csv.DictReader((case/'raw/ut_two__std/trace.csv').open()):
            if float(r['t'])!=120 or r['arrived']=='1':continue
            color=('#f8ab28','#9e588f')[int(r['direction'])]
            ax.add_patch(Ellipse((float(r['x']),float(r['y'])),.5,.5,facecolor=color,edgecolor='none'))
        ax.set_title(f'Reproduction {seed}   |   {metrics["locked",seed]:.1%} downstream color',loc='left')
    for ax in axes:
        for y in (0,12):
            ax.add_patch(Rectangle((0,y),32,8,facecolor='none',edgecolor='#087270',lw=1.1,ls='--',zorder=9))
        ax.set(xlim=(-.16,40.16),ylim=(-.16,20.16),aspect='equal')
        ax.set_xticks([]);ax.set_yticks([])
        ax.spines[:].set_visible(False)
    fig.tight_layout(pad=1.2)
    fig.savefig(DIR/'downstream_arms.png',dpi=165)
    plt.close(fig)


if __name__=='__main__':main()
