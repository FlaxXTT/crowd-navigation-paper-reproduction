"""Decompose qualifying arrivals and bound long journeys using only the printed moments."""
from math import floor
from pathlib import Path
from statistics import mean,stdev
import sys
DIR=Path(__file__).resolve().parent
sys.path.insert(0,str(DIR.parent))
from trial import ROOT,HERE,table,csv_out

BASE=HERE/'study/doors_friction_video3_aligned'
SEEDS=(20201203,71001)


def upper_bound(n,mu,sd,threshold):
    # Rounded reported SD can be population or sample. Population variance <= SD^2.
    delta=max(0.,threshold-(mu+.005))
    variance=(sd+.005)**2
    return floor(n*variance/(variance+delta**2)+1.e-10)


def main():
    paper=[r for r in table(ROOT/'comparison/paper_tables.csv') if r['scene']=='ut_two']
    slices=[];limits=[];early=[]
    for seed in SEEDS:
        for ref in paper:
            v=ref['variant'];n=int(ref['N'])
            if not n:continue
            a=table(BASE/str(seed)/'raw'/('ut_two__'+v)/'individuals.csv')
            people=sorted([dict(t=float(r['end']),journey=float(r['end'])-float(r['added']),slow=float(r['slow']),dist=float(r['dist']))
                for r in a if r['arrived']=='1' and r['support']=='0' and float(r['added'])>50 and float(r['end'])<300],key=lambda r:r['t'])
            for lo,hi in [(0,120),*( (x,x+30) for x in range(120,300,30))]:
                group=[r for r in people if lo<r['t']<=hi]
                slices.append(dict(seed=seed,variant=v,after=lo,through=hi,N=len(group),
                                   mean_journey=mean(r['journey'] for r in group) if group else None,
                                   mean_slow=mean(r['slow'] for r in group) if group else None))
            for k,field,cuts in [('Time','journey',[120,150,180]),('SlowTime','slow',[30,60,90])]:
                for threshold in cuts:
                    bound=upper_bound(n,float(ref[k+'_mean']),float(ref[k+'_sd']),threshold)
                    observed=sum(r[field]>=threshold-1e-9 for r in people)
                    limits.append(dict(seed=seed,variant=v,metric=k,threshold=threshold,paper_n=n,paper_max=bound,observed=observed,local_n=len(people)))
            if len(people)>=n and n>1:
                group=people[:n]
                early.append(dict(seed=seed,variant=v,N=n,cutoff=group[-1]['t'],
                    mean_journey=mean(r['journey'] for r in group),sd_journey=stdev(r['journey'] for r in group),
                    mean_slow=mean(r['slow'] for r in group),sd_slow=stdev(r['slow'] for r in group)))
    csv_out(DIR/'arrivals_by_time.csv',slices)
    csv_out(DIR/'moment_bounds.csv',limits)
    csv_out(DIR/'first_completers.csv',early)


if __name__=='__main__':main()
