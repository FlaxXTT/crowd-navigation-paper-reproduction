"""Typeset re-executed tables using the original column order and printed precision."""
import csv
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from ci import HERE,RERUN

OUT=HERE/'matched_tables'
SCENES=('ut_one','ut_two','ut_guide')
METRICS=('Dist','Time','AvgSpeed','SlowTime')


def rows(path):
    with path.open(encoding='utf-8-sig',newline='') as stream:
        return list(csv.DictReader(stream))


def draw():
    OUT.mkdir(exist_ok=True)
    tests={(r['variant'],r['metric']) for r in rows(RERUN/'tables/uturn_t_tests.csv')
           if r['scene']=='ut_one' and r['p_lt_0_001']=='1'}
    for n,scene in enumerate(SCENES,1):
        data=rows(RERUN/f'tables/table{n}_{scene}.csv')
        fig,ax=plt.subplots(figsize=(10.5,3.05))
        fig.patch.set_facecolor('white')
        fig.subplots_adjust(left=.008,right=.998,bottom=.015,top=.985)
        ax.set_axis_off()
        body=[]
        for r in data:
            row=[r['label'],r['NrAgents']]
            for metric in METRICS:
                value,sd=r[metric+'_mean'],r[metric+'_sd']
                mark='*' if n==1 and (r['variant'],metric) in tests else ''
                row.append(f'{mark}{float(value):.2f} [{float(sd):.2f}]' if value and sd else '—')
            body.append(row)
        tab=ax.table(cellText=body,colLabels=['Simulation variant','NrAgents',*METRICS],cellLoc='left',
                     colLoc='left',colWidths=[.19,.104,.177,.173,.176,.18],bbox=(0,0,1,1))
        tab.auto_set_font_size(False)
        for (i,j),cell in tab.get_celld().items():
            cell.set_linewidth(.7);cell.set_edgecolor('#666666')
            cell.visible_edges='TB' if i==0 else 'B' if i==len(data) else ''
            cell.set_text_props(fontname='DejaVu Serif',fontsize=10.3,
                                style='italic' if j==0 and i else 'normal')
        fig.savefig(OUT/f'table{n}.png',dpi=200)
        plt.close(fig)


if __name__=='__main__': draw()
