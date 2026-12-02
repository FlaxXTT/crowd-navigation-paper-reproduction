"""Compile the Feb 13 GetCost and regular sampler verbatim and run video UTurn cases."""
import argparse
import csv
import difflib
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
F=HERE.relative_to(ROOT)
UP=F/'upstream'
BUILD=F/'build'
GIT=Path('search90/contact_search/sources/git-history.git')
REV='b4afbbd271df9c405e4d10f631da8b2d3f86ed92'
sys.path.insert(0,str(HERE.parent))
from trial import batch,stats,csv_out,sha,save

def source(name):
    return subprocess.check_output(['git','--git-dir='+str(GIT),'show',REV+':'+name])

def build():
    UP.mkdir(exist_ok=True)
    BUILD.mkdir(exist_ok=True)
    (UP/'vector2D.h').write_bytes(source('include/tools/vector2D.h'))
    (UP/'COPYING').write_bytes(Path('search90/contact_search/sources/2019/COPYING').read_bytes())
    inputs=dict(CostFunction=source('src/core/costFunction.cpp'),VanToll=source('src/CostFunctions/VanToll.cpp'))
    bodies=[]
    hashes={}
    for cls,symbols in [('CostFunction',['ApproximateGlobalMinimumBySampling','SolveQuadraticEquation','ComputeTimeToCollision',
        'ComputeTimeToFirstCollision','ComputeTimeToCollision_LineSegment','ComputeTimeToCollision_LineSegmentInterior']),('VanToll',['GetCost'])]:
        defs=[]
        for sym in symbols:
            name=cls+'::'+sym
            pat=rb'^(?:Vector2D|float|int) '+name.encode()+rb'\(.*?^\}'
            body=re.search(pat,inputs[cls],flags=re.S|re.M).group()
            hashes[name]=hashlib.sha256(body).hexdigest()
            defs.append(body.split(b'{',1)[0].strip().replace((cls+'::').encode(),b'')+b';')
            bodies.append(body)
        (UP/('decl'+cls+'.inc')).write_bytes(b'\n'.join(defs)+b'\n')
    (UP/'bodies.inc').write_bytes(b'\n\n'.join(bodies)+b'\n')
    base=Path('experiment/local.cpp').read_text()
    start=base.index('LocalPlan avoid('); end=base.index('Vec contact(',start)
    local='#include "kernel.hpp"\n'+base[:start]+(F/'avoid.inc').read_text()+'\n'+base[end:].replace('constexpr double stiffness=2000;', 'constexpr double stiffness=5000;')
    path=BUILD/'local.cpp'; path.write_text(local,encoding='utf8')
    (BUILD/'against_frozen.diff').write_text(''.join(difflib.unified_diff(base.splitlines(True),local.splitlines(True),'frozen/local.cpp','historical/local.cpp')),encoding='utf8')
    exe=BUILD/'sim.exe'
    cmd=['g++','-std=c++17','-O3','-DNDEBUG','-fno-fast-math','-ffp-contract=off','-Iexperiment','-Iexperiment/vendor','-I'+str(F),
         'experiment/sim.cpp','experiment/planning.cpp',str(path),'-o',str(exe)]
    record=dict(commit=REV,function_sha256=hashes,header_sha256=sha(UP/'vector2D.h'),shim_sha256=sha(F/'kernel.hpp'),local_sha256=sha(path),command=cmd)
    receipt=BUILD/'manifest.json'
    if receipt.exists():
        old=json.loads(receipt.read_text())
        assert record==old['inputs'] and sha(exe)==old['binary']
    else:
        subprocess.run(cmd,check=True)
        save(receipt,dict(inputs=record,binary=sha(exe)))
    return exe

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--ticks',type=int,nargs='+',default=[1800,3000])
    p.add_argument('--jobs',type=int,default=5)
    p.add_argument('--build-only',action='store_true')
    args=p.parse_args(); exe=build()
    if args.build_only:sys.exit()
    for ticks in args.ticks:
        jobs=[];rows=[]
        for scene in ['ut_one','ut_two']:
            input_path=Path('search90/contact_search/inputs/20201203/scenes')/(scene+'.scene')
            for arm in ['std','std20','streams','streams20']:
                dest=F/'raw'/str(ticks)/(scene+'__'+arm)
                jobs.append((exe,input_path,arm,dest,ticks))
                rows.append((scene,arm,dest))
        batch([(ROOT/x,ROOT/y,a,ROOT/p,t) for x,y,a,p,t in jobs],args.jobs)
        csv_out(F/('results_'+str(ticks)+'.csv'),[dict(seed=20201203,scene=s,arm=a,ticks=ticks,**stats(p,ticks/10)) for s,a,p in rows])
