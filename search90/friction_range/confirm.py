"""Summarize formal 300-s effect sizes and published numerical cells for the sampled arms."""
import json
import pandas as pd
from run import ROOT,HERE,ARMS,SEEDS,observed

def main():
    published=pd.read_csv(ROOT/'comparison/paper_tables.csv').set_index(['scene','variant'])
    selected=json.loads((HERE/'selection.json').read_text())
    rows=[];details=[]
    for seed in SEEDS:
        for model in selected:
            for scene in ('ut_one','ut_two'):
                metrics={}
                for v in ARMS:
                    path=observed(seed,300,model,scene,v)
                    rec=path/'run.json'
                    if not rec.exists():continue
                    meta=json.loads(rec.read_text())
                    if meta['exit']:continue
                    d=pd.read_csv(path/'individuals.csv')
                    q=d[(d.arrived==1)&(d.added>50)&(d.end<300)].copy()
                    travel=q.end-q.added
                    vals=dict(N=len(q))
                    for key,series in zip(['Time','Dist','SlowTime','AvgSpeed'],[travel,q.dist,q.slow,q.dist/travel]):
                        vals[key+'_mean']=series.mean(); vals[key+'_sd']=series.std(ddof=1)
                    metrics[v]=vals
                    p=published.loc[scene,v]
                    for k,x in vals.items():
                        target=p[k];tol=max(.1*abs(target),.5 if k=='N' else .005)
                        details.append(dict(seed=seed,model=model,scene=scene,variant=v,field=k,obs=x,paper=target,tol=tol,hit=abs(x-target)<=tol+1e-12))
                if len(metrics)!=4:continue
                sub=[r for r in details if (r['seed'],r['model'],r['scene'])==(seed,model,scene)]
                rows.append(dict(seed=seed,model=model,scene=scene,hits=sum(r['hit'] for r in sub),total=len(sub),
                    **{v+'_N':metrics[v]['N'] for v in ARMS},
                    **{v+'_time':metrics[v]['Time_mean'] for v in ARMS},
                    std_effect=metrics['std20']['Time_mean']-metrics['std']['Time_mean'],
                    streams_effect=metrics['streams20']['Time_mean']-metrics['streams']['Time_mean']))
    pd.DataFrame(rows).to_csv(HERE/'confirmations.csv',index=False)
    pd.DataFrame(details).to_csv(HERE/'confirmation_cells.csv',index=False)

if __name__=='__main__':main()
