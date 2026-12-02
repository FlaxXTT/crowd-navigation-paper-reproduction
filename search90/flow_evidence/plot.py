"""Plot measured time series on separate movie and simulation clocks."""
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib import font_manager
from matplotlib.patches import Rectangle
import pandas as pd
from check import HERE

plt.rcParams.update({'font.family':'Microsoft YaHei','axes.unicode_minus':False,'font.size':10,
                     'axes.spines.top':False,'axes.spines.right':False})
palette={'std':'#144c64','std20':'#d66424'}
variables=[('std','Standard'),('std20','Standard+2.0')]
d=pd.read_csv(HERE/'snapshots.csv')
local=pd.read_csv(HERE/'temporal.csv'); film=pd.read_csv(HERE/'video.csv').rename(columns={'time':'t'})
fig,ax=plt.subplots(2,3,figsize=(12,6.5),layout='constrained')
for j,(source,title,z) in enumerate([('paper','期刊图 8',film),('frozen','冻结实现',local),('raw_video_aligned','视频标定输入 + 原始角度',local)]):
    a=ax[0,j]
    subset=d[(d.source==source)&(d.scene=='ut_two')]
    for k,(v,label) in enumerate(variables):
        r=subset[subset.variant==v].iloc[0]
        bars=a.bar([0+k*.34,1+k*.34],[r['right']*100,r['throat_fill']*100],.30,color=palette[v],label=label)
        a.bar_label(bars,fmt='%.0f',fontsize=9,padding=2)
    a.set_xticks([.17,1.17],['右端占全图着色','瓶颈着色填充']);a.set_ylim(0,87);a.set_title(title)
    if j==0:a.set_ylabel('120 s 占比（%）')
    b=ax[1,j]
    for v,label in variables:
        ds=z[(z.scene=='ut_two')&(z.variant==v)]
        if j:ds=ds[ds.source==source]
        b.plot(ds.t,ds.throat_fill*100,color=palette[v],lw=2,label=label)
    b.set_ylim(0,80);b.set_xlabel('补充视频时刻（s）' if not j else '模拟时刻（s）')
    b.grid(axis='y',alpha=.2)
    if not j:b.set_ylabel('瓶颈着色填充（%）')
    if j==2:b.legend(loc='upper left',frameon=False)
fig.suptitle('双向 UTurn 的右端聚集与内侧折返口占用',fontsize=15,fontweight='bold')
fig.savefig(HERE/'bend_comparison.png',dpi=175)
