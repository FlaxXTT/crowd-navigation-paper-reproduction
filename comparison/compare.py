"""Compare frozen simulator outputs with transcribed paper tables without refitting."""

from pathlib import Path
from itertools import product
import subprocess
import sys

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy.stats import ttest_ind_from_stats

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
MEASURES = ['N', *[m+'_'+a for m in ('Dist','Time','AvgSpeed','SlowTime') for a in ('mean','sd')]]


def main():
    subprocess.run([sys.executable,str(ROOT/'tools/freeze.py'),'verify'],check=True)
    paper = pd.read_csv(HERE/'paper_tables.csv')
    tables = ROOT/'runs/blind/tables'
    sim = pd.concat([pd.read_csv(p) for p in sorted(tables.glob('table[123]_*.csv'))])
    sim = sim.rename(columns={'NrAgents':'N'})
    keys = ['scene','variant']
    joined = sim[keys+['label']+MEASURES].merge(paper[keys+MEASURES],on=keys,how='outer',
                                                suffixes=('_blind','_paper'),validate='one_to_one',
                                                indicator=True)
    if len(joined)!=30 or not joined['_merge'].eq('both').all():
        raise ValueError('Expected 30 matched configurations')
    del joined['_merge']
    for measure in MEASURES:
        joined[measure+'_difference'] = joined[measure+'_blind']-joined[measure+'_paper']
    joined.to_csv(HERE/'table_differences.csv',index=False,float_format='%.8g')
    accounting=sim[keys+['admitted','arrived','censored','N','stagnation_proxy']].merge(
        paper[keys+['N','deadlock']],on=keys,suffixes=('_blind','_paper'),validate='one_to_one')
    exposure=[]
    for r in accounting.itertuples():
        frames=pd.read_csv(ROOT/'runs/blind/raw'/f'{r.scene}__{r.variant}'/'frames.csv')
        n=int(frames.n.sum()+frames.arrived.iloc[-1])
        guard=int(frames.wall_guard.iloc[-1])
        exposure.append([n,guard,guard/n])
    accounting[['updated_agent_frames','wall_guard_events','guard_fraction']]=exposure
    accounting.to_csv(HERE/'flow_and_guards.csv',index=False,float_format='%.8g')
    tests=pd.read_csv(tables/'uturn_t_tests.csv')
    tests=tests[tests.scene.eq('ut_one')].merge(paper[keys+['significant_metrics']],on=keys)
    tests['paper_star']=tests.apply(lambda row:row.metric in str(row.significant_metrics).split('|'),axis=1)
    tests['same_star']=tests.paper_star.eq(tests.p_lt_0_001.eq(1))
    tests.to_csv(HERE/'table1_significance.csv',index=False,float_format='%.8g')
    original=paper[paper.scene.eq('ut_one')].set_index('variant')
    summaries=[]
    for row in tests.itertuples():
        a,b=original.loc[row.variant],original.loc[row.control]
        mean,sd=row.metric+'_mean',row.metric+'_sd'
        values=np.asarray([a[mean],a[sd],b[mean],b[sd]],dtype=float)
        def pooled(x):
            return ttest_ind_from_stats(x[0],x[1],int(a.N),x[2],x[3],int(b.N),equal_var=True)
        t_value,p_value=pooled(values)
        data=dict(variant=row.variant,control=row.control,metric=row.metric,
                  paper_effect=a[mean]-b[mean],blind_effect=row.difference,
                  paper_star=row.paper_star,df=int(a.N+b.N-2),t_from_print=t_value,
                  p_from_print=p_value,recomputed_star=p_value<.001)
        if row.variant=='complete' and row.metric=='Dist':
            corners=[pooled(values+offset).pvalue for offset in product([-.005,.005],repeat=4)]
            data.update(rounding_corner_min_p=min(corners),rounding_corner_max_p=max(corners))
        summaries.append(data)
    pd.DataFrame(summaries).to_csv(HERE/'table1_paper_recheck.csv',index=False,float_format='%.9g')
    fig, axes = plt.subplots(2,3,figsize=(12.7,8.0),sharey=True)
    scenes = [('ut_one','One-way'), ('ut_two','Two-way'), ('ut_guide','Guided two-way')]
    labels = list(sim[sim.scene.eq('ut_one')].label)
    for j,(scene,title) in enumerate(scenes):
        part = joined[joined.scene.eq(scene)].set_index('label').loc[labels]
        y = np.arange(len(part))
        for i,(metric,label) in enumerate([('N','Eligible agents'),('Time_mean','Travel time (s)')]):
            ax = axes[i,j]
            for source,color,mark,dy in [('paper','#B04D13','s',-.12),('blind','#006A9F','o',.12)]:
                vals = part[metric+'_'+source]
                error = part['Time_sd_'+source] if i else None
                ax.errorbar(vals,y+dy,xerr=error,color=color,marker=mark,ms=3.8,elinewidth=.8,
                            lw=0,capsize=1.4,label='Paper' if source=='paper' else 'Blind run')
            if i==0:
                ax.set_title(title,loc='left',weight='bold',fontsize=12)
            ax.set_yticks(y,labels)
            ax.set_xlabel(label)
            ax.grid(axis='x',color='#D9DDDF',lw=.55)
            ax.tick_params(axis='y',length=0,labelsize=8.5)
            ax.spines[['top','right','left']].set_visible(False)
            ax.set_axisbelow(True)
    axes[0,0].set_ylim(len(labels)-.45,-.55)
    for row in axes:
        low=min(ax.get_xlim()[0] for ax in row)
        high=max(ax.get_xlim()[1] for ax in row)
        for ax in row: ax.set_xlim(min(0,low),high)
    handles,legend = axes[0,0].get_legend_handles_labels()
    fig.legend(handles,legend,loc='upper center',bbox_to_anchor=(.54,1),ncol=2,frameon=False)
    fig.text(.17,.025,'Whiskers show between-agent SD within one condition. Missing measurements are omitted.',
             fontsize=9,color='#37444B')
    fig.subplots_adjust(left=.16,right=.985,bottom=.105,top=.91,hspace=.29,wspace=.13)
    fig.savefig(HERE/'uturn_comparison.png',dpi=300)
    fig.savefig(HERE/'uturn_comparison.pdf')
    plt.close(fig)


if __name__=='__main__':
    main()
