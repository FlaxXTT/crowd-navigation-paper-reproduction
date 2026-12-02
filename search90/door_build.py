"""Add portal-to-portal routing only after both historical searches have returned empty."""
import argparse
import os
from pathlib import Path
import subprocess
from trial import ROOT,HERE,save,sha


def create(mode):
    d=HERE/'deep'/('doors_'+mode);d.mkdir(exist_ok=True,parents=True)
    change=mode.split('-')[1] if '-' in mode else ''
    parent=HERE/'deep'/('k60000_historical_kernel_'+change) if change else ROOT/'experiment'
    original=(parent/'planning.cpp').read_text(encoding='utf8')
    header=HERE/'door_graph.inc'
    s=original.replace('} // namespace','#include "search90/door_graph.inc"\n} // namespace')
    s=s.replace('    build_fallback_graph();','    build_fallback_graph();\n    build_door_graph();')
    s=s.replace('        if (c.cells.empty()) return {};','''        const bool need_doors=c.cells.empty();
        if(need_doors)c=via_doors(a,b,guide,target);
        if(c.cells.empty())return {};''')
    s=s.replace('        if (line.empty() || path_cuts(line)!=c.cuts)', '''        bool legal=true;
        if(need_doors)for(size_t i=1;i<line.size();++i)
            legal=legal && allowed(crossings(line[i-1],line[i]),guide,target);
        if (!legal || line.empty() || path_cuts(line)!=c.cuts)''')
    assert s!=original and s.count('via_doors(')==1
    plan=d/'planning.cpp';plan.write_text(s,encoding='utf8')
    hist=HERE/'historical_kernel'
    simdir=HERE/'friction_range/build/k60000' if mode.startswith('friction') else ROOT/'experiment'
    simfile=(parent if change else simdir)/'sim.cpp'
    local=hist/'build/local.cpp'
    cmd=['g++','-std=c++17','-O3','-DNDEBUG','-fno-fast-math','-ffp-contract=off','-I.','-Iexperiment','-Iexperiment/vendor',
         '-I'+os.path.relpath(hist,ROOT),'-I'+os.path.relpath(simdir,ROOT),os.path.relpath(simfile,ROOT),os.path.relpath(plan,ROOT),
         os.path.relpath(local,ROOT),'-o',os.path.relpath(d/'sim.exe',ROOT)]
    subprocess.run(cmd,cwd=ROOT,check=True)
    save(d/'manifest.json',dict(source=sha(plan),helper=sha(header),sim=sha(simfile),local=sha(local),binary=sha(d/'sim.exe'),cmd=cmd))


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('modes',nargs='+',choices=['soft','friction','friction-keep','friction-timer']);a=p.parse_args()
    for mode in a.modes:create(mode)
