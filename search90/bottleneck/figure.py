"""Plot measured, uncensored qualifying arrivals and the paper's partial-identification bound."""
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import pandas as pd

DIR=Path(__file__).resolve().parent


def main():
    people=pd.read_csv(DIR/'passage_people.csv')
    bound=pd.read_csv(DIR/'moment_bounds.csv').query('variant=="std" and metric=="Time" and threshold==180')
    fig,axes=plt.subplots(1,2,figsize=(9,3.5),sharex=True,sharey=True)
    for ax,(seed,data) in zip(axes,people[people.variant=='std'].groupby('seed',sort=False)):
        for outer,label,c in ((0,'Inner passage','#27686c'),(1,'Outer passage','#d17b38')):
            a=data[data.outer==outer]
            ax.scatter(a.end,a.time,color=c,s=14,alpha=.78,edgecolors='none',label=label)
        ax.axhline(180,ls='--',color='#933f40',lw=1)
        b=bound.query('seed==@seed').iloc[0]
        ax.text(.025,.96,f'Local ≥180 s: {b.observed} / {len(data)}\nPaper upper bound: {b.paper_max} / {b.paper_n}',
                transform=ax.transAxes,va='top',fontsize=8.5,bbox=dict(facecolor='white',edgecolor='none',alpha=.9))
        ax.set(title=f'Seed {seed}',xlabel='Arrival time (s)',xlim=(110,304),ylim=(35,257))
        ax.spines[['top','right']].set_visible(False);ax.grid(alpha=.13)
    axes[0].set_ylabel('Individual travel time (s)')
    handles,labels=axes[0].get_legend_handles_labels()
    fig.legend(handles,labels,loc='lower center',ncol=2,frameon=False)
    fig.tight_layout(rect=[0,.09,1,1])
    fig.savefig(DIR/'late_arrivals.png',dpi=175,bbox_inches='tight')
    plt.close(fig)


if __name__=='__main__':main()
