"""Draw the event-frame plans and the measured trajectories on separate axes."""
import json
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
from matplotlib import font_manager
from matplotlib.patches import Polygon
from walked import HERE,REPLAY,read_lines

font=Path('C:/Windows/Fonts/msyh.ttc')
if font.exists():
    font_manager.fontManager.addfont(font)
    plt.rcParams['font.family']=font_manager.FontProperties(fname=font).get_name()
plt.rcParams['axes.unicode_minus']=False
BLUE,ORANGE='#126689','#be531a'


def field(ax,rings,xlim,ylim):
    ax.set_facecolor('#e8ecee')
    for j,ring in enumerate(rings):
        ax.add_patch(Polygon(ring,closed=True,facecolor='#ffffff' if j==0 else '#77818a',
                             edgecolor='#59666e',linewidth=.8,zorder=0))
    ax.set(xlim=xlim,ylim=ylim,aspect='equal',xlabel='x（m）')
    ax.set_ylabel('y（m）')
    ax.tick_params(labelsize=9)
    ax.spines[['top','right']].set_visible(False)


def line(ax,points,color,label,style='-',width=2):
    a=np.asarray(points)
    ax.plot(a[:,0],a[:,1],linestyle=style,color=color,lw=width,label=label,zorder=3)


def trace(folder):
    f=read_lines(folder/'frames_id.jsonl')
    return [f[0]['p0']]+[r['p1'] for r in f]


def draw():
    d=json.loads((REPLAY/'event_232.json').read_text())
    fig,axes=plt.subplots(1,2,figsize=(11.8,4.8))
    for a in axes:
        field(a,d['world'],(13.6,26),(14.2,20.0))
        a.text(20.04,17.35,'5',color='white',ha='center',va='center',weight='bold')
    left,right=axes
    left.set_title('A  从同一位置重算的剩余计划',loc='left',fontsize=12)
    line(left,d['old_remaining'],BLUE,'原计划')
    line(left,d['new_remaining'],ORANGE,'接受的新计划','--')
    left.scatter(*d['agent']['p'],marker='*',s=110,color='#2f3539',zorder=5)
    left.annotate('23.2 s',(d['agent']['p']),xytext=(-2,11),textcoords='offset points',ha='left')
    left.legend(loc='upper center',ncol=2,fontsize=9,frameon=False)
    right.set_title('B  实际行走，两条共同截线之间',loc='left',fontsize=12)
    tracked=json.loads((HERE/'measurements/walked.json').read_text())['same_gate_pair_id10']
    for k,color,tag,style in [('10_standard',BLUE,'Standard','-'),('10_enhanced',ORANGE,'Standard+2.0','--')]:
        f=read_lines(REPLAY/('std' if k.endswith('standard') else 'std20')/'frames_id.jsonl')
        s,e=tracked[k]['start'],tracked[k]['end']
        pts=[[s['x'],s['y']]]+[r['p0'] for r in f if s['t']<r['tick']/10<e['t']]+[[e['x'],e['y']]]
        line(right,pts,color,tag,style)
        right.scatter([s['x'],e['x']],[s['y'],e['y']],s=18,color=color,zorder=4)
    cuts={r['id']:r for r in d['cuts']}
    for cut in (12,30):
        a,b=cuts[cut]['a'],cuts[cut]['b']
        right.plot([a[0],b[0]],[a[1],b[1]],color='#8a9195',lw=.9,ls=':',zorder=1)
        right.text(a[0],14.5,f'−{cut}',ha='center',color='#555d65',fontsize=9)
    right.legend(loc='upper center',ncol=2,fontsize=9,frameon=False)
    fig.subplots_adjust(left=.07,right=.98,bottom=.15,top=.85,wspace=.18)
    fig.suptitle('ID 10 在第 5 号柱处首次改变通道',x=.07,y=.96,ha='left',fontsize=16)
    fig.text(.07,.055,'左图只画当帧计划的局部。右图按两臂各自穿越截线的时刻截取，圆点表示实际交点。',fontsize=10)
    fig.savefig(HERE/'路线对照.png',dpi=230)
    plt.close(fig)

    fig,ax=plt.subplots(figsize=(8.5,5.7))
    field(ax,d['world'],(-.6,40.6),(-.6,24.6))
    line(ax,trace(REPLAY/'secondary/std'),BLUE,'Standard')
    line(ax,trace(REPLAY/'secondary/std20'),ORANGE,'Standard+2.0','--')
    e=json.loads((REPLAY/'secondary/event_608.json').read_text())
    ax.scatter(*e['agent']['p'],marker='*',s=110,color='#343c40',zorder=5)
    ax.annotate('首次改变计划通道（60.8 s）',e['agent']['p'],xytext=(1,22.3),textcoords='data',
                fontsize=9,arrowprops={'arrowstyle':'-','color':'#525c62','lw':.75})
    ax.set_title('表 1 窗口内的首个共同请求：ID 151 实际全程',loc='left',fontsize=14)
    ax.legend(loc='center left',frameon=False)
    fig.tight_layout()
    fig.savefig(HERE/'窗口内轨迹.png',dpi=200)
    plt.close(fig)


if __name__=='__main__': draw()
