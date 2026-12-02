"""Test float motion-state interfaces and compare downstream-arm occupancy at the published frame."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import runpy
import subprocess
import sys
import numpy as np

DIR=Path(__file__).resolve().parent
sys.path.insert(0,str(DIR.parent))
from trial import ROOT,HERE,batch,save,sha,table,csv_out,stats
from cohorts import BASE,SEEDS
from study import CASES

MODES=('position32','motion32')


def build(mode):
    parent=HERE/'deep/doors_friction/manifest.json'
    cmd=json.loads(parent.read_text())['cmd'];path=ROOT/cmd[-5]
    code=path.read_text(encoding='utf8')
    def change(anchor,replacement):
        nonlocal code
        if code.count(anchor)!=1:raise ValueError(anchor)
        code=code.replace(anchor,replacement)
    if mode=='launch_speed':
        change('agents.push_back(std::move(a));','if(!a.fixed)a.v=a.dir*a.speed;\n            agents.push_back(std::move(a));')
    else:
        change('a.p=start;','a.p={float(start.x),float(start.y)};')
    if mode=='position32':
        change('Vec q=a.p+a.v*dt;','Vec q={float(a.p.x+a.v.x*dt),float(a.p.y+a.v.y*dt)};')
    elif mode=='motion32':
        change('prediction[i]=a.v+((z.next-a.v)/0.25+z.force/80.0)*dt;', '''auto advance=[](float current,float next,float force){
                const float acceleration=(next-current)/.25f+force/80.f;
                return current+acceleration*.1f;
              };
              prediction[i]={advance(a.v.x,z.next.x,z.force.x),advance(a.v.y,z.next.y,z.force.y)};''')
        change('a.v=prediction[i];','a.v={float(prediction[i].x),float(prediction[i].y)};')
        change('Vec q=a.p+a.v*dt;','Vec q={float(a.p.x)+float(a.v.x)*.1f,float(a.p.y)+float(a.v.y)*.1f};')
    d=DIR/'build'/mode;d.mkdir(parents=True,exist_ok=True)
    sim=d/'sim.cpp';sim.write_text(code,encoding='utf8');exe=d/'sim.exe'
    cmd[-5]=os.path.relpath(sim,ROOT);cmd[-1]=os.path.relpath(exe,ROOT);cmd.insert(5,'-I'+os.path.relpath(path.parent,ROOT))
    rec=d/'build.json';inputs=dict(command=cmd,source=sha(sim),base=sha(parent))
    if not rec.exists():
        subprocess.run(cmd,cwd=ROOT,check=True);save(rec,dict(inputs=inputs,binary=sha(exe)))
    elif json.loads(rec.read_text())!=dict(inputs=inputs,binary=sha(exe)):raise ValueError(mode)
    return exe


def shares(a):
    _,h,w=a.shape
    top=a[:,:round(.4*h),:round(.8*w)].sum(axis=(1,2));bottom=a[:,round(.6*h):,:round(.8*w)].sum(axis=(1,2))
    downstream=float((top[1]+bottom[0])/(top.sum()+bottom.sum()))
    sy=slice(round(.45*h),round(.55*h))
    inner=a[:,sy,round(.8*w):round(.8875*w)].sum()
    outer=a[:,sy,round(.9125*w):].sum()
    return downstream,float(outer/(inner+outer)) if inner+outer else None


def main(launch=False):
    modes=('launch_speed',) if launch else MODES
    prefix='launch_' if launch else 'precision_'
    m=runpy.run_path(str(HERE/'flow_evidence/check.py'))
    with ThreadPoolExecutor(2) as pool:exes=dict(zip(modes,pool.map(build,modes)))
    a=m['paper_images']()
    spatial=[];entries=[];jobs=[]
    for v,img in [('std',a[3]),('std20',a[4])]:
        share,outer=shares(m['segment'](img));spatial.append(dict(mode='paper',seed=0,variant=v,downstream=share,outer=outer))
    for seed in SEEDS:
        base=BASE/str(seed)
        for mode in ('locked',*modes):
            for s in ('ut_one','ut_two'):
                for v in ('std','std20'):
                    d=base/'raw'/(s+'__'+v)
                    if mode!='locked':
                        d=DIR/'precision_runs/screen'/mode/str(seed)/'raw'/d.name
                        d.parent.mkdir(parents=True,exist_ok=True)
                        jobs.append((exes[mode],base/'inputs/scenes'/(s+'.scene'),v,d,2400))
                    entries.append((mode,seed,s,v,d))
    batch(jobs,8);results=[]
    for mode,seed,s,v,d in entries:
        values=stats(d,240)
        if mode=='locked':
            values['arrived']=int(next(r for r in table(d/'frames.csv') if float(r['t'])==240)['arrived'])
        results.append(dict(mode=mode,seed=seed,scene=s,variant=v,**values))
        if s=='ut_two':
            mask,_=m['traced'](d.parent,BASE/str(seed)/'inputs/scenes',s,v)
            share,outer=shares(mask);spatial.append(dict(mode=mode,seed=seed,variant=v,downstream=share,outer=outer))
    csv_out(DIR/('launch_spatial_120.csv' if launch else 'spatial_120.csv'),spatial)
    csv_out(DIR/(prefix+'screen.csv'),results)
    fractions={(r['mode'],r['seed'],r['variant']):r['downstream'] for r in spatial}
    data={(r['mode'],r['seed'],r['scene'],r['variant']):r for r in results}
    checks=[]
    for mode in modes:
        for seed in SEEDS:
            def error(v,m):return abs(fractions[m,seed,v]-fractions['paper',0,v])
            deltas={v:error(v,mode)-error(v,'locked') for v in ('std','std20')}
            single=data[mode,seed,'ut_one','std20']['Time_mean']<data[mode,seed,'ut_one','std']['Time_mean']
            two=data[mode,seed,'ut_two','std20']['N']>data[mode,seed,'ut_two','std']['N']
            checks.append(dict(mode=mode,seed=seed,baseline_error_delta=deltas['std'],enhanced_error_delta=deltas['std20'],
                               single=single,two=two,passed=single and two and deltas['std']<0 and deltas['std20']<=0))
    csv_out(DIR/(prefix+'gates.csv'),checks)
    winners=[m for m in modes if all(r['passed'] for r in checks if r['mode']==m)]
    jobs=[]
    for m in winners:
        for seed in SEEDS:
            for s in CASES:
                for v in (CASES['ut_one'] if s=='circle' else CASES[s]):
                    d=DIR/'precision_runs/full'/m/str(seed)/'raw'/(s+'__'+v)
                    d.parent.mkdir(parents=True,exist_ok=True)
                    jobs.append((exes[m],BASE/str(seed)/'inputs/scenes'/(s+'.scene'),v,d,None))
    if jobs:batch(jobs,8)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--launch',action='store_true')
    main(parser.parse_args().launch)
