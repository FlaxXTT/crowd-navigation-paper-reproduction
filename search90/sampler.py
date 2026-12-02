"""Compare numerical compatibility with the public 2019 regular cone sampler."""
import argparse
import difflib
import os
import runpy
import subprocess
from pathlib import Path
from trial import ROOT,HERE,batch,csv_out,save,sha,stats
from input_model import write

OUTPUT=HERE/'sampler'
UPSTREAM=ROOT/'route_audit/open_local/build/upstream/include/tools'
VARIANTS=('std','std20','streams','streams20')


def build(name):
    transform=runpy.run_path(str(HERE/'local_motion/run.py'))['transform']
    raw,_=transform('raw_angle')
    if name=='raw':
        return HERE/'local_motion/build/raw_angle/sim.exe'
    start=raw.index('    const bool old_heading=',raw.index('auto raw_angle='))
    end=raw.index('            const double lower=raw_angle',start)
    setup=r'''
    double best=inf; LocalPlan winner{{},{},false};
    for (double fraction:{.5,1.0}) {
        for(int ai=0; ai<15; ++ai) {
            const double theta=pi*double(ai-7)/14;
            const Vec ray{center.x*std::cos(theta)-center.y*std::sin(theta),center.x*std::sin(theta)+center.y*std::cos(theta)};
            const double speed=a.speed*fraction;
            const Vec velocity=ray*speed;
            double wall_distance=sight;
            bool wall_known=false;
'''
    if name in ('float','clamp'):
        setup=r'''
    double best=inf; LocalPlan winner{{},{},false};
    Vector2D axis(float(adjusted.x),float(adjusted.y));
    axis.normalize();
    const float half_angle=float(180.0/360.0*3.1415926535897);
    const float delta=(half_angle+half_angle)/14;
    for (double fraction:{.5,1.0}) {
        float theta=-half_angle;
        for(int ai=0; ai<15; ++ai,theta+=delta) {
            const Vector2D rotated=rotateCounterClockwise(axis,theta);
            const float magnitude=float(a.speed)*float(fraction);
            const Vec velocity{rotated.x()*magnitude,rotated.y()*magnitude};
            const double speed=norm(velocity);
            const Vec ray=unit(velocity);
            double wall_distance=sight;
            bool wall_known=false;
'''
    code=raw[:start]+setup+raw[end:]
    if name in ('float','clamp'): code='#include "vector2D.h"\n'+code
    if name=='clamp':
        code=code.replace('std::acos(lengths==0?0.0f:float((ux*vx+uy*vy)/lengths))',
            'std::acos(std::clamp(lengths==0?0.0f:float((ux*vx+uy*vy)/lengths),-1.0f,1.0f))')
    d=OUTPUT/'build'/name;d.mkdir(parents=True,exist_ok=True)
    path=d/'local.cpp';exe=d/('sim.exe' if os.name=='nt' else 'sim')
    command=['g++','-std=c++17','-O3','-DNDEBUG','-Iexperiment','-Iexperiment/vendor',
             '-I'+os.path.relpath(UPSTREAM,ROOT),'experiment/sim.cpp','experiment/planning.cpp',
             os.path.relpath(path,ROOT),'-o',os.path.relpath(exe,ROOT)]
    import hashlib,json
    signature={'source':hashlib.sha256(code.encode()).hexdigest(),'command':command,'header':sha(UPSTREAM/'vector2D.h'),
               'snapshot':{f:sha(ROOT/'experiment'/f) for f in ('sim.cpp','planning.cpp','model.hpp')}}
    stamp=d/'build.json'
    if stamp.exists():
        prev=json.loads(stamp.read_text())
        if prev['inputs']!=signature or sha(exe)!=prev['binary']:raise ValueError(name)
    else:
        path.write_bytes(code.encode())
        (d/'against_raw.diff').write_text(''.join(difflib.unified_diff(raw.splitlines(True),code.splitlines(True))),encoding='utf8')
        subprocess.run(command,cwd=ROOT,check=True);save(stamp,dict(inputs=signature,binary=sha(exe)))
    return exe


if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--names',nargs='+',default=['raw','enum','float','clamp'])
    ap.add_argument('--seed',type=int,default=20201203);ap.add_argument('--ticks',type=int,default=1800)
    args=ap.parse_args();jobs=[];items=[]
    scene=write(args.seed,'ut_one',OUTPUT/'inputs'/str(args.seed))
    for name in args.names:
        exe=build(name)
        for v in VARIANTS:
            dest=OUTPUT/'runs'/name/str(args.seed)/str(args.ticks)/v
            jobs.append((exe,scene,v,dest,args.ticks));items.append((name,v,dest))
    batch(jobs)
    rows=[dict(name=k,variant=v,**stats(p,args.ticks/10)) for k,v,p in items]
    csv_out(OUTPUT/f'scores_{args.seed}_{args.ticks}.csv',rows)
    for name in args.names:
        vals={r['variant']:r['Time_mean'] for r in rows if r['name']==name}
        print(name,vals['std20']-vals['std'],vals['streams20']-vals['streams'])
