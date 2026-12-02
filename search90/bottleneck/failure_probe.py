"""Capture one numerically rejected contact system with the unchanged dry-friction equations."""
import json
import os
from pathlib import Path
import subprocess
import sys
DIR=Path(__file__).resolve().parent
sys.path.insert(0,str(DIR.parent))
from trial import ROOT,HERE,save,sha
from cohorts import BASE


def main():
    base=DIR/'build/dry1';d=DIR/'failed_system'
    d.mkdir(exist_ok=True)
    code=(base/'tangent.hpp').read_text()
    anchor='    for(int sweep=0;sweep<8192;++sweep){'
    if code.count(anchor)!=1:raise ValueError(anchor)
    code=code.replace(anchor,'    const auto rhs=v;\n'+anchor)
    marker='throw std::runtime_error("dry-contact convergence or energy guard");'
    save_case=r'''{
        std::ofstream f("search90/bottleneck/failed_system/state.dat");
        f<<std::setprecision(17)<<v.size()<<' '<<links.size()<<' '<<mu<<' '<<out.before<<' '<<out.after<<' '<<out.residual<<' '<<tolerance<<'\n';
        for(const auto& w:rhs)f<<w.x<<' '<<w.y<<'\n';
        for(const auto& l:links)f<<l.i<<' '<<l.j<<' '<<l.tangent.x<<' '<<l.tangent.y<<' '<<l.a<<'\n';
        throw std::runtime_error("rejected contact system saved");
    }'''
    if code.count(marker)!=1:raise ValueError(marker)
    (d/'tangent.hpp').write_text(code.replace(marker,save_case))
    sim=d/'sim.cpp';sim.write_bytes((base/'sim.cpp').read_bytes())
    cmd=json.loads((base/'dry_build.json').read_text())['inputs']['cmd']
    exe=d/'probe.exe';cmd[-5]=os.path.relpath(sim,ROOT);cmd[-1]=os.path.relpath(exe,ROOT)
    if not (d/'state.dat').is_file():
        subprocess.run(cmd,cwd=ROOT,check=True)
        result=subprocess.run([str(exe),os.path.relpath(BASE/'20201203/inputs/scenes/ut_two.scene',ROOT),'std',
                               os.path.relpath(d/'partial',ROOT),'2400'],cwd=ROOT,capture_output=True)
        if result.returncode==0 or not (d/'state.dat').exists():raise ValueError(result.stderr)
    fields=(d/'state.dat').open().readline().split()
    save(d/'reason.json',dict(n=int(fields[0]),links=int(fields[1]),mu=float(fields[2]),energy_before=float(fields[3]),
        energy_after=float(fields[4]),gap=float(fields[5]),limit=float(fields[6]),state=sha(d/'state.dat')))


if __name__=='__main__':main()
