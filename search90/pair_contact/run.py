"""Test current-contact conventions and exact relative-motion degeneracies in the historical kernel."""
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

DIR=Path(__file__).resolve().parent
sys.path.insert(0,str(DIR.parent))
from trial import HERE,ROOT,batch,save,csv_out,sha,stats,table
from study import CASES

BASE=HERE/'study/doors_friction_video3_aligned'
HIST=HERE/'historical_kernel'
SEEDS=(20201203,71001)
MODES=('roots','separating','ignore_all')


def fix(text,anchor,new):
    if text.count(anchor)!=1:raise ValueError(anchor)
    return text.replace(anchor,new)


def build(mode):
    d=DIR/'build'/mode
    u=d/'upstream'
    shutil.copytree(HIST/'upstream',u,dirs_exist_ok=True)
    shutil.copyfile(HIST/'kernel.hpp',d/'kernel.hpp')
    shutil.copyfile(HIST/'build/local.cpp',d/'local.cpp')
    source=(u/'bodies.inc').read_text(encoding='utf8')
    source=fix(source,'answer1 = -b / 2 * a;','answer1 = -b / (2 * a);')
    source=fix(source,'const float a = VDiff.dot(VDiff);','const float a = VDiff.dot(VDiff);\n\tif (a == 0) return MaxFloat;')
    if mode=='ignore_all':
        source=fix(source,'agent->getNeighborSubsetInRange(range_), false','agent->getNeighborSubsetInRange(range_), true')
    if mode=='separating':
        mark='float ttc = ComputeTimeToCollision(position, velocity, radius, neighborAgent.position'
        source=fix(source,mark,'''const Vector2D separation=position-neighborAgent.position;
        const float radii=radius+neighborAgent.realAgent->getRadius();
        if(separation.sqrMagnitude()<=radii*radii && separation.dot(velocity-neighborAgent.velocity)>0)
            continue;
        '''+mark)
    (u/'bodies.inc').write_text(source,encoding='utf8')
    parent=HERE/'deep/doors_friction/manifest.json'
    cmd=json.loads(parent.read_text())['cmd']
    exe,probe=d/'sim.exe',d/'fixture.exe'
    cmd[-3]=os.path.relpath(d/'local.cpp',ROOT);cmd[-1]=os.path.relpath(exe,ROOT)
    test=['g++','-std=c++17','-O3','-fno-fast-math','-ffp-contract=off','-I'+os.path.relpath(d,ROOT),
          os.path.relpath(DIR/'fixture.cpp',ROOT),'-o',os.path.relpath(probe,ROOT)]
    inputs=dict(parent=sha(parent),sources=[sha(p) for p in (u/'bodies.inc',d/'local.cpp',d/'kernel.hpp',DIR/'fixture.cpp')],command=cmd,test=test)
    receipt=d/'build.json'
    if not receipt.exists():
        subprocess.run(test,cwd=ROOT,check=True)
        subprocess.run(cmd,cwd=ROOT,check=True)
        save(receipt,dict(inputs=inputs,exe=sha(exe),fixture=sha(probe)))
    elif json.loads(receipt.read_text())!=dict(inputs=inputs,exe=sha(exe),fixture=sha(probe)):
        raise ValueError(f'Stale build: {d}')
    subprocess.run([str(probe),mode],check=True)
    return exe


def run(modes,ticks):
    with ThreadPoolExecutor(2) as pool:binaries=dict(zip(modes,pool.map(build,modes)))
    entries=[];jobs=[]
    for seed in SEEDS:
        for mode in (*modes,'control'):
            folder=BASE/str(seed)
            for s in (('ut_one','ut_two') if ticks==1800 else CASES):
                variants=('std','std20','streams','streams20') if ticks==1800 else (CASES['ut_one'] if s=='circle' else CASES[s])
                for v in variants:
                    d=folder/'raw'/(s+'__'+v)
                    if mode!='control':
                        d=DIR/'runs'/str(ticks)/mode/str(seed)/'raw'/d.name
                        d.parent.mkdir(exist_ok=True,parents=True)
                        jobs.append((binaries[mode],folder/'inputs/scenes'/(s+'.scene'),v,d,1800 if ticks==1800 else None))
                    if s.startswith('ut_'):entries.append((mode,seed,s,v,d))
    batch(jobs,8)
    rows=[]
    for m,seed,s,v,d in entries:
        end=ticks/10
        frames={float(r['t']):r for r in table(d/'frames.csv')}
        values=stats(d,end);values['arrived']=int(frames[end]['arrived'])
        rows.append(dict(mode=m,seed=seed,scene=s,variant=v,flux=values['arrived']-int(frames[end-60]['arrived']),**values))
    csv_out(DIR/f'results_{ticks}.csv',rows)
    return rows


def main():
    rows=run(MODES,1800)
    d={(r['mode'],r['seed'],r['scene'],r['variant']):r for r in rows}
    checks=[]
    for mode in MODES:
        for seed in SEEDS:
            def val(s,v,k):return d[mode,seed,s,v][k]
            dif=[val('ut_two',v,'flux')-d['control',seed,'ut_two',v]['flux'] for v in ('std','streams')]
            faster=all(val('ut_one',v+'20','Time_mean')<val('ut_one',v,'Time_mean') for v in ('std','streams'))
            more=all(val('ut_two',v+'20','N')>val('ut_two',v,'N') for v in ('std','streams'))
            checks.append(dict(mode=mode,seed=seed,std_flux_delta=dif[0],streams_flux_delta=dif[1],faster=faster,more=more,
                               passed=max(dif)<=0 and min(dif)<0 and faster and more))
    csv_out(DIR/'gates.csv',checks)
    chosen=next((m for m in MODES if all(r['passed'] for r in checks if r['mode']==m)),None)
    save(DIR/'selection.json',dict(winner=chosen,rule=sha(DIR/'protocol.md'),evidence=sha(DIR/'results_1800.csv')))
    # Prior nominal observation is a byte-verified control prefix of the locked program.
    old=HERE/'speed_transfer/runs/1800/nominal/20201203/ut_one__streams'
    new=DIR/'runs/1800/roots/20201203/raw/ut_one__streams'
    save(DIR/'trace_check.json',{name:dict(control=sha(old/name),corrected=sha(new/name),identical=sha(old/name)==sha(new/name))
         for name in ('events.csv','trace.csv','frames.csv','individuals.csv','damping.csv')})
    print('Pair-contact winner:',chosen,flush=True)
    if chosen:run([chosen],3000)


if __name__=='__main__':
    main()
