"""Apply adjudicated changes independently to the frozen candidate's historical kernel."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

DIR=Path(__file__).resolve().parent
sys.path.insert(0,str(DIR.parent))
from trial import HERE,ROOT,batch,csv_out,save,sha,stats,table

HIST=HERE/'historical_kernel'
BASE=HERE/'study/doors_friction_video3_aligned'
MODES={'control':(0,0,0),'wall':(1,0,0),'signed_adj':(0,1,0),
       'signed_nom':(0,1,1),'wall_signed_nom':(1,1,1)}
SEEDS=(20201203,71001)
ARMS=('std','std20','streams','streams20')


def build(mode):
    wall,signed,nominal=MODES[mode]
    d=DIR/'build'/mode
    d.mkdir(parents=True,exist_ok=True)
    u=d/'upstream'
    shutil.copytree(HIST/'upstream',u,dirs_exist_ok=True)
    shutil.copyfile(HIST/'kernel.hpp',d/'kernel.hpp')
    shutil.copyfile(HIST/'build/local.cpp',d/'local.cpp')
    code=(u/'bodies.inc').read_text(encoding='utf8')
    if wall:
        anchor='float CostFunction::ComputeTimeToCollision_LineSegmentInterior('
        start=code.index('{',code.index(anchor))+1
        stop=code.index('\n}',start)
        code=code[:start]+'\n'+(DIR/'wall_interior.inc').read_text(encoding='utf8')+code[stop:]
    if signed:
        key='abs(speed - prefSpeed) / prefSpeed'
        if code.count(key)!=1:raise ValueError(key)
        speed='agent->getPreferredSpeed()' if nominal else 'prefSpeed'
        code=code.replace(key,f'(speed - {speed}) / {speed}')
    (u/'bodies.inc').write_text(code,encoding='utf8')
    cmd=json.loads((HERE/'deep/doors_friction/manifest.json').read_text())['cmd']
    exe=d/'sim.exe'
    cmd[-3]=os.path.relpath(d/'local.cpp',ROOT)
    cmd[-1]=os.path.relpath(exe,ROOT)
    fixture=d/'fixture.exe'
    test=['g++','-std=c++17','-O3','-fno-fast-math','-ffp-contract=off','-I'+os.path.relpath(d,ROOT),
          os.path.relpath(DIR/'fixture.cpp',ROOT),'-o',os.path.relpath(fixture,ROOT)]
    src=[d/'kernel.hpp',d/'local.cpp',*(p for p in sorted(u.iterdir()) if p.is_file()),DIR/'fixture.cpp',
         HERE/'friction_range/build/k60000/sim.cpp',HERE/'friction_range/build/k60000/tangent.hpp',
         HERE/'deep/doors_friction/planning.cpp',HERE/'door_graph.inc',ROOT/'experiment/model.hpp']
    inputs=dict(source={p.relative_to(ROOT).as_posix():sha(p) for p in src},command=cmd,fixture=test)
    receipt=d/'manifest.json'
    if receipt.exists():
        if json.loads(receipt.read_text())!=dict(inputs=inputs,fixture=sha(fixture),binary=sha(exe)):
            raise ValueError(f'Stale build at {d}')
    else:
        subprocess.run(test,cwd=ROOT,check=True)
        subprocess.run(cmd,cwd=ROOT,check=True)
        save(receipt,dict(inputs=inputs,fixture=sha(fixture),binary=sha(exe)))
    subprocess.run([str(fixture),str(wall),str(signed),str(nominal)],check=True)
    return exe


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--confirm-wall',action='store_true')
    args=parser.parse_args()
    modes=['wall'] if args.confirm_wall else list(MODES)
    ticks=3000 if args.confirm_wall else 1800
    with ThreadPoolExecutor(2) as pool:
        exes=dict(zip(modes,pool.map(build,modes)))
    jobs=[];entries=[]
    for m in modes:
        for seed in SEEDS:
            for s in (('ut_two',) if args.confirm_wall else ('ut_one','ut_two','ut_guide')):
                for v in ARMS:
                    key=s+'__'+v
                    base=BASE/str(seed)
                    d=DIR/'runs'/str(ticks)/m/str(seed)/key
                    if m=='control':d=base/'raw'/key
                    else:
                        d.parent.mkdir(exist_ok=True,parents=True)
                        jobs.append((exes[m],base/'inputs/scenes'/(s+'.scene'),v,d,ticks))
                    entries.append((m,seed,s,v,d))
    batch(jobs,8)
    rows=[]
    for m,seed,s,v,d in entries:
        info=stats(d,ticks/10)
        frames={float(r['t']):r for r in table(d/'frames.csv')}
        info['arrived']=int(frames[ticks/10]['arrived'])
        flux=info['arrived']-int(frames[ticks/10-60]['arrived'])
        rows.append(dict(mode=m,seed=seed,scene=s,variant=v,late_flux=flux,**info))
    csv_out(DIR/f'results_{ticks}.csv',rows)


if __name__=='__main__':
    main()
