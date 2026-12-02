"""Screen UTurn geometry and insertion-area hypotheses without opening the final seeds."""
import argparse
from input_model import write
from trial import HERE,FROZEN_ABS,batch,stats,csv_out


def main(ticks,seeds,selected):
    variants=('std','std20','streams','streams20')
    candidates=[('G0','S0'),('G1','S0'),('G2','S0'),('G0','S1'),('G0','S2'),('G0','S3')]
    if selected:candidates=[tuple(k.split('_')) for k in selected]
    jobs=[];items=[]
    for seed in seeds:
        for g,s in candidates:
            key=g+'_'+s
            folder=HERE/'geometry'/key/str(seed)
            scene=write(seed,'ut_one',folder,g,s)
            for v in variants:
                raw=folder/(str(ticks)+'ticks')/v
                jobs.append((FROZEN_ABS,scene,v,raw,ticks))
                items.append((seed,key,v,raw))
    batch(jobs)
    rows=[dict(seed=seed,hypothesis=k,variant=v,**stats(p,ticks/10)) for seed,k,v,p in items]
    csv_out(HERE/'geometry'/('screen_'+str(ticks)+'_'+'-'.join(map(str,seeds))+'.csv'),rows)
    for seed in seeds:
        for g,s in candidates:
            a={r['variant']:r for r in rows if r['seed']==seed and r['hypothesis']==g+'_'+s}
            print(seed,g,s,[(v,round(a[v]['Time_mean']-a[b]['Time_mean'],2)) for v,b in [('std20','std'),('streams20','streams')] if a[v]['N'] and a[b]['N']])


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--ticks',type=int,default=1600);p.add_argument('--seed',type=int,action='append')
    p.add_argument('--candidate',action='append');a=p.parse_args();main(a.ticks,a.seed or [20201203],a.candidate)
