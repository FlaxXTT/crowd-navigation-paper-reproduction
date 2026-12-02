"""Test inherited angle semantics and the velocity-oriented field of view on discovery inputs."""
import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

DIR=Path(__file__).resolve().parent
sys.path.insert(0,str(DIR.parent))
from trial import ROOT,HERE,batch,csv_out,sha,stats

BASE=HERE/'study/doors_friction_video3_aligned'
SEEDS=(20201203,71001)
SCENES=('ut_one','ut_two','ut_guide')
VARIANTS=('streams','streams20')


def change(s,old,new):
    if s.count(old)!=1:
        raise ValueError(f'Unexpected source anchor: {old}')
    return s.replace(old,new)


def build(mode):
    out=DIR/'build'/mode
    out.mkdir(parents=True,exist_ok=True)
    original=HERE/'historical_kernel/build/local.cpp'
    s=original.read_text(encoding='utf8')
    if mode=='velocity_cone':
        s=change(s,'if(n.agents.empty() || norm2(preferred)<eps*eps)return preferred;','if(norm2(preferred)<eps*eps)return preferred;')
        s=change(s,'const Vec d=heading(a);\n    const Vec alignment=', '''const Vec d=norm2(a.v)>eps*eps ? unit(a.v) : heading(a);
    const Vec alignment=''')
        s=change(s,'for(int j:n.agents){\n        Vec displacement=', '''NeighborSearch query{agents,i,a.p,d,{},0,{}};
    if(!people.nodes.empty())query.visit(0);
    for(int slot=0;slot<query.size;++slot){
        int j=query.top[slot].second;
        Vec displacement=''')
    else:
        gate='if(dot(alignment,b.v)<=0)continue;'
        if mode=='include_still':
            s=change(s,gate,'if(norm2(b.v)>0 && dot(alignment,b.v)<=0)continue;')
        elif mode=='native_angle':
            s=change(s,'    const Vec alignment=norm2(a.v)>eps*eps?a.v:preferred;','')
            s=change(s,gate,'''const Vector2D self_velocity(float(a.v.x),float(a.v.y));
        const Vector2D other_velocity(float(b.v.x),float(b.v.y));
        if(!(angle(self_velocity,other_velocity)<float(pi/2)))continue;''')
        else:
            raise ValueError(mode)
    src=out/'local.cpp'
    if src.exists() and src.read_text(encoding='utf8')!=s:
        raise ValueError(f'Changed candidate in existing output: {out}')
    src.write_text(s,encoding='utf8')
    exe=out/'sim.exe'
    manifest=json.loads((HERE/'deep/doors_friction/manifest.json').read_text())
    cmd=manifest['cmd'][:]
    cmd[-3]=os.path.relpath(src,ROOT)
    cmd[-1]=os.path.relpath(exe,ROOT)
    receipt=out/'build.json'
    if not receipt.exists():
        subprocess.run(cmd,cwd=ROOT,check=True)
        receipt.write_text(json.dumps(dict(cmd=cmd,source=sha(src),binary=sha(exe)),indent=2),encoding='utf8')
    elif json.loads(receipt.read_text())!={'cmd':cmd,'source':sha(src),'binary':sha(exe)}:
        raise ValueError(f'Stale binary: {exe}')
    return exe


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('modes',nargs='+',choices=['include_still','native_angle','velocity_cone'])
    parser.add_argument('--ticks',type=int,choices=[1800,3000],default=1800)
    args=parser.parse_args()
    jobs=[]; scores=[]
    for mode in args.modes:
        exe=build(mode)
        for seed in SEEDS:
            for scene in SCENES:
                for v in VARIANTS:
                    key=scene+'__'+v
                    folder=DIR/'runs'/str(args.ticks)/mode/str(seed)/key
                    jobs.append((exe,BASE/str(seed)/'inputs/scenes'/(scene+'.scene'),v,folder,args.ticks))
                    scores.append((mode,seed,scene,v,folder))
    batch(jobs,6)
    for seed in SEEDS:
        for scene in SCENES:
            for v in VARIANTS:
                scores.append(('locked_control',seed,scene,v,BASE/str(seed)/'raw'/(scene+'__'+v)))
    rows=[dict(mode=m,seed=seed,scene=s,variant=v,**stats(folder,args.ticks/10)) for m,seed,s,v,folder in scores]
    # A full-run total arrival count is not a short-window observation.
    for r in rows:
        del r['arrived']
    csv_out(DIR/f'results_{args.ticks}.csv',rows)


if __name__=='__main__':
    main()
