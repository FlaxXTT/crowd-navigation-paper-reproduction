"""Bound pooled moving speed from the three published means and the 0.5 m/s slow threshold."""
import itertools
from pathlib import Path
import sys

DIR=Path(__file__).resolve().parent
sys.path.insert(0,str(DIR.parent))
from trial import HERE,ROOT,csv_out,table

FIELDS=('Dist_mean','Time_mean','SlowTime_mean')


def bounds(values,error):
    lower=[];upper=[]
    for distance,duration,slow in itertools.product(*[(max(0,v-error),v+error) for v in values]):
        moving=duration-slow
        if moving<=0:
            raise ValueError('Observation contains no guaranteed moving time')
        lower.append((distance-.5*slow)/moving)
        upper.append(distance/moving)
    return max(.5,min(lower)),max(upper)


def main():
    published={(r['scene'],r['variant']):r for r in table(ROOT/'comparison/paper_tables.csv') if int(r['N'])}
    outputs=[]
    for seed in (20201203,71001):
        cells=table(HERE/'study/doors_friction_video3_aligned'/str(seed)/'score/numeric.csv')
        lookup={(r['scene'],r['variant'],r['field']):r['local'] for r in cells}
        for (s,v),p in published.items():
            ref=[float(p[k]) for k in FIELDS]
            observed=[lookup[s,v,k] for k in FIELDS]
            if not all(observed):
                outputs.append(dict(seed=seed,scene=s,variant=v,paper_low=None,paper_high=None,
                   local_low=None,local_high=None,paper_slow_share=None,local_slow_share=None,separated=None))
                continue
            obs=list(map(float,observed))
            a,b=bounds(ref,.005)
            c,d=bounds(obs,0)
            outputs.append(dict(seed=seed,scene=s,variant=v,paper_low=a,paper_high=b,
                local_low=c,local_high=d,paper_slow_share=ref[2]/ref[1],local_slow_share=obs[2]/obs[1],
                separated=b<c or d<a))
    csv_out(DIR/'moving_bounds.csv',outputs)


if __name__=='__main__':
    main()
