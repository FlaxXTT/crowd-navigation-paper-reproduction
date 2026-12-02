import sys
import json
from collections import Counter
from pathlib import Path
import pandas as pd
from run import ROOT,HERE,CONTACT,SCENES,ARMS
sys.path.insert(0,str(ROOT/'search90/flow_evidence'))
from check import traced,metrics

def main():
    from statistics import mean
    out=[]
    effects=[]
    for sec_dir in sorted((HERE/'raw').iterdir()):
        sec=int(sec_dir.name)
        for model in sorted(sec_dir.iterdir()):
            by={}
            for scene in SCENES:
                for v in ARMS:
                    d=model/(scene+'__'+v); receipt=d/'run.json'
                    if not receipt.is_file():continue
                    meta=json.loads(receipt.read_text()); rows=pd.read_csv(d/'physics.csv')
                    r=dict(model=model.name,seconds=sec,scene=scene,arm=v,exit=meta['exit'],physics_to=rows.t.iloc[-1],
                           peak_speed=rows.max_speed.max(),pair_penetration_m=rows.pair_depth.max(),wall_penetration_m=rows.wall_depth.max(),
                           center_wall_crossings=rows.wall_cross.sum(),sweeps_max=rows.sweeps.max(),corrections=rows.corrections.sum(),
                           n=None,time=None,dist=None,slow=None,arrived=None,last60=None,right120=None,throat120=None)
                    if not meta['exit']:
                        df=pd.read_csv(d/'individuals.csv')
                        done=df[df.arrived==1];eligible=done[(done.added>50)&(done.end<sec)]
                        mask,n=traced(model,CONTACT/'inputs/20201203/scenes',scene,v); m=metrics(mask)
                        r.update(n=len(eligible),time=(eligible.end-eligible.added).mean(),dist=eligible.dist.mean(),slow=eligible.slow.mean(),
                                 arrived=len(done),last60=len(done[done.end>sec-60]),right120=m['right'],throat120=m['throat_fill'])
                    out.append(r);by[scene,v]=r
            for s in SCENES:
                if not all((s,v) in by and not by[s,v]['exit'] for v in ARMS):continue
                base,enh=[by[s,v] for v in ARMS]
                e={k:enh[k]-base[k] for k in ('n','time','dist','slow','arrived','last60','right120','throat120')}
                effects.append(dict(model=model.name,seconds=sec,scene=s,**e))
    pd.DataFrame(out).to_csv(HERE/'results.csv',index=False)
    pd.DataFrame(effects).to_csv(HERE/'effects.csv',index=False)
if __name__=='__main__':main()
