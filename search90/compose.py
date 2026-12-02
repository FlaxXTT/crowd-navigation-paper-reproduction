"""Cross a previously screened tangential contact model with a fixed local-kernel choice."""
import argparse
import os
import subprocess
from pathlib import Path
from trial import HERE,ROOT,sha,save


def create(contact,local):
    simdir=HERE/'friction_range/build'/contact
    if local=='historical_kernel':src=HERE/'historical_kernel/build/local.cpp'
    else:src=HERE/'deep'/local/'local.cpp'
    folder=HERE/'deep'/(contact+'_'+local)
    folder.mkdir(exist_ok=True,parents=True)
    flags=['-fno-fast-math','-ffp-contract=off'] if local=='historical_kernel' else []
    cmd=['g++','-std=c++17','-O3','-DNDEBUG',*flags,'-I.','-Iexperiment','-Iexperiment/vendor',
         '-I'+os.path.relpath(HERE/'historical_kernel',ROOT),
         os.path.relpath(simdir/'sim.cpp',ROOT),'experiment/planning.cpp',os.path.relpath(src,ROOT),
         '-o',os.path.relpath(folder/'sim.exe',ROOT)]
    subprocess.run(cmd,cwd=ROOT,check=True)
    save(folder/'manifest.json',dict(inputs={p.relative_to(ROOT).as_posix():sha(p) for p in
        [simdir/'sim.cpp',simdir/'tangent.hpp',src,ROOT/'experiment/planning.cpp',ROOT/'experiment/model.hpp']},
        command=cmd,binary=sha(folder/'sim.exe')))


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('contact');p.add_argument('local');a=p.parse_args();create(a.contact,a.local)
