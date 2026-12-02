import json
import sys
from pathlib import Path
import pandas as pd
from run import HERE,ROOT,CONTACT
sys.path.insert(0,str(ROOT/'search90/flow_evidence'))
from check import traced,metrics

def main():
    out=[]
    for receipt in sorted((HERE/'raw').glob('*/*/*/run.json')):
        raw=receipt.parent;sec=int(raw.parents[1].name);model=raw.parent.name;scene,var=raw.name.split('__')
        m=json.loads(receipt.read_text())
        r=dict(seconds=sec,model=model,scene=scene,variant=var,exit=m['exit'])
        if not m['exit']:
            people=pd.read_csv(raw/'individuals.csv');done=people[people.arrived==1]
            eligible=done[(done.added>50)&(done.end<sec)];frames=pd.read_csv(raw/'frames.csv')
            r.update(arrived=len(done),last60=int((done.end>sec-60).sum()),remaining=int(frames.n.iloc[-1]),observed_end=float(frames.t.iloc[-1]),
                     n=len(eligible),time=(eligible.end-eligible.added).mean(),dist=eligible.dist.mean(),slow=eligible.slow.mean(),wall_guard=frames.wall_guard.iloc[-1])
            if scene.startswith('ut_'):
                mask,_=traced(raw.parent,CONTACT/'inputs/20201203/scenes',scene,var);s=metrics(mask)
                r.update(right=s['right'],throat=s['throat_fill'])
            if (raw/'damping.csv').is_file():
                a=pd.read_csv(raw/'damping.csv')
                r.update(peak_speed=a.max_speed.max(),max_residual=a.residual.max(),max_iterations=int(a.iterations.max()),contacts=int(a.contacts.sum()),
                         positive_energy_gain=(a.energy_after-a.energy_before).max(),energy_dissipated_J=(a.energy_before-a.energy_after).sum())
        out.append(r)
    data=pd.DataFrame(out);data.to_csv(HERE/'results.csv',index=False)
    effects=[]
    for (sec,name,s),g in data[data.scene!='circle'].groupby(['seconds','model','scene']):
        for base in ['std','streams']:
            d=g.set_index('variant')
            if not {base,base+'20'}.issubset(d.index):continue
            e=d.loc[base+'20'];b=d.loc[base]
            effects.append(dict(seconds=sec,model=name,scene=s,enhanced=base+'20',
                **{key:e[key]-b[key] for key in ['n','time','slow','arrived','last60','right','throat']}))
    pd.DataFrame(effects).to_csv(HERE/'effects.csv',index=False)

if __name__=='__main__':main()
