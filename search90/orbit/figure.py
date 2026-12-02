"""Plot the common-state trajectories from the first frame in which only the focal person remains."""
import json
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Circle,Polygon
import pandas as pd

DIR=Path(__file__).resolve().parent


def main():
    cases=pd.read_csv(DIR/'intervention.csv')
    scene=json.loads((DIR.parent/'study/doors_friction_video3_aligned/20201203/inputs/scenes/circle.json').read_text())
    fig,axes=plt.subplots(1,2,figsize=(8.8,4.0),sharex=True,sharey=True)
    for ax,r in zip(axes,cases.itertuples(index=False)):
        for ring in scene['rings'][1:]:
            ax.add_patch(Polygon(ring,facecolor='#d7ddd9',edgecolor='#747e75',lw=.75))
        tracks=[]
        for folder in [DIR/r.mode/'raw',DIR/'same_state'/r.mode/'raw']:
            track=pd.read_csv(folder/'trace.csv')
            tracks.append(track[(track.id==r.id)&(track.t>=r.onset)])
        state=pd.read_csv(DIR/r.mode/'raw/orbit.csv').iloc[0]
        for q,color,label in zip(tracks,['#7a838d','#cb492e'],['Original cost','Goal-aware cost']):
            ax.plot(q.x,q.y,color=color,lw=1.3 if color.startswith('#7') else 2.2,label=label)
        ax.scatter(tracks[0].x.iloc[0],tracks[0].y.iloc[0],s=22,c='#202f32',zorder=4,label='Common state')
        ax.add_patch(Circle((state.gx,state.gy),.5,fc='#97d7be',ec='#086753',lw=1.3,label='Arrival disk'))
        ax.set(xlim=(-4,9.5),ylim=(-8.8,4.7),aspect='equal',xlabel='x (m)',title=f'ID {r.id}   |   t = {r.onset:g} s')
        ax.grid(alpha=.12);ax.spines[['right','top']].set_visible(False)
    axes[0].set_ylabel('y (m)')
    handles,labels=axes[0].get_legend_handles_labels()
    fig.legend(handles,labels,loc='lower center',ncol=4,frameon=False,fontsize=9)
    fig.tight_layout(rect=(0,.09,1,1))
    fig.savefig(DIR/'same_state.png',dpi=180,bbox_inches='tight')
    plt.close(fig)


if __name__=='__main__':main()
