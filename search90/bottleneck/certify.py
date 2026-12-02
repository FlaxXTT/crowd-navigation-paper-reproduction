"""Verify the complete gap at acceptance and compare confirmed baseline replays with the previous solver."""
import json
import os
from pathlib import Path
import subprocess
import sys
DIR=Path(__file__).resolve().parent
sys.path.insert(0,str(DIR.parent))
from trial import HERE,ROOT,sha,save,batch,table,csv_out
from cohorts import SEEDS,BASE


def build():
    old=DIR/'build/dry1_refined';d=DIR/'certified_build';d.mkdir(exist_ok=True)
    header=(old/'tangent.hpp').read_text()
    def change(anchor,updated):
        nonlocal header
        if header.count(anchor)!=1:raise ValueError(anchor)
        header=header.replace(anchor,updated)
    change('inline Audit finish_stick(', (DIR/'full_gap.inc').read_text()+'\ninline Audit finish_stick(')
    change('if(gap<=tolerance){','if(gap<=tolerance && (gap=certified_gap(rhs,velocity,links,next,ratio))<=tolerance){')
    change('if(gap<=tolerance)break;','if(gap<=tolerance && (out.residual=certified_gap(rhs,v,links,impulse,ratio))<=tolerance)break;')
    (d/'tangent.hpp').write_text(header)
    sim=d/'sim.cpp';sim.write_bytes((old/'sim.cpp').read_bytes())
    descriptor=old/'dry_build.json';cmd=json.loads(descriptor.read_text())['inputs']['cmd']
    exe=d/'sim.exe';cmd[-5]=os.path.relpath(sim,ROOT);cmd[-1]=os.path.relpath(exe,ROOT)
    inputs=dict(parent=sha(descriptor),header=sha(d/'tangent.hpp'),sim=sha(sim),command=cmd)
    rec=d/'build.json'
    if not rec.exists():
        subprocess.run(cmd,cwd=ROOT,check=True)
        save(rec,dict(inputs=inputs,binary=sha(exe)))
    elif json.loads(rec.read_text())!=dict(inputs=inputs,binary=sha(exe)):raise ValueError('Changed certificate')
    tests=[]
    for stem in ('static_fixture','shared_fixture','replay_static'):
        binary=d/(stem+'.exe')
        compile=['g++','-std=c++17','-O3','-Iexperiment','-I'+os.path.relpath(d,ROOT),os.path.relpath(DIR/(stem+'.cpp'),ROOT),'-o',os.path.relpath(binary,ROOT)]
        subprocess.run(compile,cwd=ROOT,check=True)
        extra=['search90/bottleneck/failed_system/state.dat'] if stem=='replay_static' else []
        s=subprocess.run([str(binary),*extra],check=True,cwd=ROOT,capture_output=True,text=True).stdout.strip()
        tests.append(dict(test=stem,source=sha(DIR/(stem+'.cpp')),output=s))
    save(d/'tests.json',tests)
    return exe


def main():
    exe=build()
    jobs=[]
    for seed in SEEDS:
        d=DIR/'certified_tail'/str(seed)/'ut_two__std';d.parent.mkdir(exist_ok=True,parents=True)
        jobs.append((exe,BASE/str(seed)/'inputs/scenes/ut_two.scene','std',d,3000))
    batch(jobs,2)
    outcomes=[]
    for seed,job in zip(SEEDS,jobs):
        d=job[3];other=DIR/'stick_runs/tail/dry1_refined'/str(seed)/'raw/ut_two__std'
        for f in ('events','individuals','frames','trace'):
            outcomes.append(dict(seed=seed,file=f,match=sha(d/(f+'.csv'))==sha(other/(f+'.csv'))))
    csv_out(DIR/'certificate_replays.csv',outcomes)


if __name__=='__main__':main()
