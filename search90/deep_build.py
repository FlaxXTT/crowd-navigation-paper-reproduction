"""One-factor probes of the connection between Streams and the public local sampler."""
import argparse
import json
import os
import subprocess
from pathlib import Path
from sampler import build as basebuild,UPSTREAM
from trial import ROOT,HERE,save,sha


def once(s,a,b):
    if s.count(a)!=1:raise ValueError(a)
    return s.replace(a,b)


def build(name):
    basebuild('float');ref=HERE/'sampler/build/float/local.cpp'
    local=ref.read_text(encoding='utf8');sim=(ROOT/'experiment/sim.cpp').read_text(encoding='utf8')
    flags=set(name.split('-'))
    valid={'cost','radius','angle19','dist8','vfloat','raw','k5000','safe','oldorder','feb13','feb19','preN','fixedN'}
    if not flags<=valid:raise ValueError(flags)
    if 'oldorder' in flags:
        basebuild('enum');local=(HERE/'sampler/build/enum/local.cpp').read_text(encoding='utf8')
    for revision in ('feb13','feb19'):
        if revision in flags:
            header=HERE/'contact_search/history'/(revision+'_vector2D.h')
            inc='#include "'+header.relative_to(ROOT).as_posix()+'"'
            local=local.replace('#include "vector2D.h"',inc) if '#include "vector2D.h"' in local else inc+'\n'+local
            beg=local.index('    auto raw_angle=')
            end=local.index('    double best=inf; LocalPlan',beg)
            local=local[:beg]+'''    auto raw_angle=[](Vec u,Vec v){
        return angle(Vector2D(float(u.x),float(u.y)),Vector2D(float(v.x),float(v.y)));
    };
'''+local[end:]
    if 'k5000' in flags:
        local=once(local,'constexpr double stiffness=2000','constexpr double stiffness=5000')
    if flags & {'preN','fixedN'}:
        denom='used' if 'preN' in flags else '5'
        local=once(local,'speed_sum/contributing*(1-incentive)',f'speed_sum/{denom}*(1-incentive)')
    if 'safe' in flags:
        local=once(local,'return std::acos(lengths==0?0.0f:float((ux*vx+uy*vy)/lengths));',
                   '''if(lengths==0) return 0.0f;
        return std::acos(std::clamp(float((ux*vx+uy*vy)/lengths),-1.0f,1.0f));''')
    if 'cost' in flags or 'radius' in flags:
        anchor='    double best=inf; LocalPlan winner{{},{},false};'
        local=once(local,anchor,'''    const double adjusted_speed=norm(adjusted);
    const double input_speed=adjusted_speed>eps && std::abs(adjusted_speed-a.speed)>1e-9
        ? adjusted_speed : a.speed;
'''+anchor)
    if 'radius' in flags:
        if 'oldorder' in flags:
            local=once(local,'const double speed=a.speed*fraction;','const double speed=input_speed*fraction;')
        else:local=once(local,'const float magnitude=float(a.speed)*float(fraction);',
                        'const float magnitude=float(input_speed)*float(fraction);')
    if flags & {'cost','radius'}:
        denominator='input_speed' if 'cost' in flags else 'a.speed'
        local=once(local,'+std::abs(fraction-1);',f'+(input_speed==a.speed ? std::abs(fraction-1) : std::abs(speed-{denominator})/{denominator});')
    if 'angle19' in flags:
        local=once(local,'(half_angle+half_angle)/14','(half_angle+half_angle)/18')
        local=once(local,'ai<15;','ai<19;')
    if 'dist8' in flags:
        beg=local.index('LocalPlan avoid(');end=local.index('Vec contact(',beg)
        local=local[:beg]+local[beg:end].replace('sight','8.0')+local[end:]
    if 'vfloat' in flags:
        sim=once(sim,'            Vec q=a.p+a.v*dt;', '            a.v={float(a.v.x),float(a.v.y)};\n            Vec q=a.p+a.v*dt;')
    d=HERE/'deep'/name;d.mkdir(parents=True,exist_ok=True)
    for f,s in [('sim.cpp',sim),('local.cpp',local)]:
        if (d/f).exists() and (d/f).read_text(encoding='utf8')!=s:raise ValueError('Changed deep config: '+name)
        (d/f).write_text(s,encoding='utf8')
    exe=d/'sim.exe'
    if not exe.is_file():
        cmd=['g++','-std=c++17','-O3','-DNDEBUG','-I.','-Iexperiment/vendor','-Iexperiment',
             '-I'+os.path.relpath(UPSTREAM,ROOT),os.path.relpath(d/'sim.cpp',ROOT),'experiment/planning.cpp',
             os.path.relpath(d/'local.cpp',ROOT),'-o',os.path.relpath(exe,ROOT)]
        subprocess.run(cmd,cwd=ROOT,check=True)
        save(d/'manifest.json',dict(binary=sha(exe),command=cmd,base=sha(ref),sim=sha(d/'sim.cpp'),local=sha(d/'local.cpp')))
    return exe


if __name__=='__main__':
    from concurrent.futures import ThreadPoolExecutor
    parser=argparse.ArgumentParser();parser.add_argument('targets',nargs='*');args=parser.parse_args()
    targets=args.targets or ('cost','radius','cost-radius','angle19','dist8','angle19-dist8','vfloat')
    with ThreadPoolExecutor(2) as pool:
        for p in pool.map(build,targets):print(p,flush=True)
