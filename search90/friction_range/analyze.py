import json
import sys
import pandas as pd
from run import HERE,ROOT,ARMS,SEEDS,MODELS,inputs,observed
sys.path.insert(0,str(ROOT/'search90/flow_evidence'))
from check import metrics,traced

def summarize():
    rows=[]
    for seed in SEEDS:
        for sec in (180,300):
            for model in MODELS:
                for scene in ('ut_one','ut_two','circle'):
                    if scene=='circle' and (sec!=180 or seed!=20201203):continue
                    for v in [('ca','std','std05'),ARMS][scene!='circle']:
                        path=observed(seed,sec,model,scene,v)
                        if not (path/'run.json').exists():continue
                        m=json.loads((path/'run.json').read_text())
                        r=dict(seed=seed,seconds=sec,model=model,scene=scene,variant=v,exit=m['exit'])
                        if not m['exit']:
                            df=pd.read_csv(path/'individuals.csv');done=df[df.arrived==1]
                            elig=done[(done.added>50)&(done.end<sec)];frames=pd.read_csv(path/'frames.csv')
                            r.update(arrived=len(done),remaining=int(frames.n.iloc[-1]),last60=int((done.end>sec-60).sum()),end=frames.t.iloc[-1],
                                     n=len(elig),time=(elig.end-elig.added).mean(),dist=elig.dist.mean(),slow=elig.slow.mean())
                            if scene!='circle':
                                mask,_=traced(path.parent,inputs(seed),scene,v);w=metrics(mask);r.update(right=w['right'],throat=w['throat_fill'])
                            if (path/'damping.csv').exists():
                                a=pd.read_csv(path/'damping.csv')
                                r.update(peak_speed=a.max_speed.max(),residual_max=a.residual.max(),iterations_max=a.iterations.max(),energy_gain=(a.energy_after-a.energy_before).max())
                        rows.append(r)
    return pd.DataFrame(rows)

def rank(data):
    initial=data[(data.seconds==180)&(data.seed==20201203)]
    ref=initial[initial.model=='k0'].set_index(['scene','variant'])
    paper=pd.read_csv(ROOT/'search90/flow_evidence/snapshots.csv')
    paper=paper[(paper.source=='paper')&(paper.scene=='ut_two')].rename(columns={'throat_fill':'throat'}).set_index('variant')
    results=[]
    for model,g in initial.groupby('model'):
        if len(g)!=11 or g.exit.sum()!=0:continue
        f=g.set_index(['scene','variant'])
        def val(s,v,k):return f.loc[(s,v),k]
        circle=[val('circle',v,'arrived') for v in ('ca','std','std05')]
        c=[circle[0]<80,circle[1]<circle[0],circle[2]==80]
        flux1=[val('ut_two',v,'last60')<ref.loc[('ut_two',v),'last60'] for v in ('std','streams')]
        flux2=[val('ut_two',v+'20','last60')>val('ut_two',v,'last60') for v in ('std','streams')]
        time=[val('ut_one',v+'20','time')<val('ut_one',v,'time') for v in ('std','streams')]
        space=[val('ut_two','std20',k)<val('ut_two','std',k) for k in ['right','throat']]
        errs=[abs(val('ut_two',v,k)-paper.loc[v,k]) for v in ('std','std20') for k in ['right','throat']]
        results.append(dict(model=model,kappa=240000 if model=='cap1' else int(model[1:]),circle_gates=sum(c),other_gates=sum(flux1+flux2+time+space),
            spatial_mae=sum(errs)/4,ca_arr=circle[0],std_arr=circle[1],std05_arr=circle[2],flux_gates=sum(flux1+flux2),time_gates=sum(time),space_gates=sum(space),
            right_std=val('ut_two','std','right'),right_std20=val('ut_two','std20','right'),throat_std=val('ut_two','std','throat'),throat_std20=val('ut_two','std20','throat')))
    return pd.DataFrame(results).sort_values(['circle_gates','other_gates','spatial_mae','kappa'],ascending=[False,False,True,True])

if __name__=='__main__':
    data=summarize();data.to_csv(HERE/'results.csv',index=False)
    ranking=rank(data);ranking.to_csv(HERE/'ranking.csv',index=False);print(ranking.round(3).to_string(index=False))
    if len(ranking)==6:
        names=list(ranking.model);linear=[m for m in names if m!='cap1'];chosen=[linear[0]]
        if linear[0] in ('k15000','k60000','k120000'):chosen.append(linear[1])
        else:chosen.append(next(m for m in linear if m in ('k15000','k60000','k120000')))
        if names.index('cap1')<names.index(chosen[1]):chosen.append('cap1')
        out=HERE/'selection.json'
        if out.exists():assert json.loads(out.read_text())==chosen
        else:out.write_text(json.dumps(chosen,indent=2))
