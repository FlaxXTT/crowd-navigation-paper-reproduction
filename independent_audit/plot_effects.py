"""Plot the published contrasts beside each of the three held-out runs."""
from pathlib import Path
import csv

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib import font_manager
from matplotlib.lines import Line2D
from matplotlib.ticker import MultipleLocator

HERE=Path(__file__).resolve().parent
names={'std20':'Standard+2.0','std05':'Standard+0.5','std01s':'Standard+0.1+Strict',
       'streams20':'Streams+2.0','streams05':'Streams+0.5','streams01s':'Streams+0.1+Strict',
       'complete':'Complete+Strict'}
fontfile=Path('C:/Windows/Fonts/msyh.ttc')
if fontfile.exists():
    font_manager.fontManager.addfont(fontfile)
    plt.rcParams['font.family']=font_manager.FontProperties(fname=fontfile).get_name()
plt.rcParams['axes.unicode_minus']=False
with (HERE/'diagnostics/speed_cost/paired_effects.csv').open(newline='') as stream:
    rows=[r for r in csv.DictReader(stream) if r['seed'] in ('42001','42002','42003')]
styles=[('paper_time_s','期刊表 1','#303438','D'),('signed_time_s','有符号差','#0072B2','o'),
        ('absolute_time_s','绝对值','#C45112','^')]
fig,ax=plt.subplots(figsize=(8.5,4.8))
for i,key in enumerate(names):
    group=sorted((r for r in rows if r['variant']==key),key=lambda r:r['seed'])
    assert len(group)==3 and len({r['paper_time_s'] for r in group})==1
    for col,label,color,mark in styles:
        if col=='paper_time_s':
            ax.scatter(float(group[0][col]),i,marker=mark,s=30,color=color,zorder=3)
        else:
            vals=[float(r[col]) for r in group]
            ax.scatter(vals,[i-.10,i,i+.10],marker=mark,s=31,facecolors='white',edgecolors=color,zorder=3)
ax.axvline(0,color='#444444',lw=1)
ax.set_yticks(range(7),names.values())
ax.set_ylim(6.55,-.55)
ax.set_xlim(-16,16)
ax.xaxis.set_major_locator(MultipleLocator(5))
ax.grid(axis='x',lw=.5,color='#d6dce0')
ax.set_xlabel('增强版本减对应基线的平均旅行时间（秒）')
ax.tick_params(axis='y',length=0)
ax.spines[['top','right','left']].set_visible(False)
fig.subplots_adjust(left=.247,right=.97,top=.79,bottom=.20)
fig.text(.045,.925,'单向 UTurn：速度项如何改变七个增强版本的相对用时',fontsize=16)
handles=[Line2D([],[],ls='',marker=m,color=c,markerfacecolor=c if col=='paper_time_s' else 'white',label=label)
         for col,label,c,m in styles]
fig.legend(handles=handles,loc='upper left',bbox_to_anchor=(.241,.905),ncol=3,frameon=False)
fig.text(.045,.04,'每种实现每行的三个点来自预登记种子 42001–42003。负值表示增强后用时缩短。',fontsize=9,color='#43494C')
fig.savefig(HERE/'用时效应.png',dpi=225)
plt.close(fig)
