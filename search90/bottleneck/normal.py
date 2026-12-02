"""Screen unilateral implicit normal response at two stiffnesses."""
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import subprocess
import sys
DIR=Path(__file__).resolve().parent
sys.path.insert(0,str(DIR.parent))
from trial import HERE,ROOT,csv_out,save,sha
from stick import dispatch,observation
from cohorts import SEEDS,BASE
from study import CASES


def build(stiffness):
    name='normal'+str(stiffness)
    d=DIR/'build'/name
    d.mkdir(exist_ok=True,parents=True)
    parent=HERE/'deep/doors_friction/manifest.json'
    cmd=json.loads(parent.read_text())['cmd']
    path=ROOT/cmd[-5]
    s=path.read_text(encoding='utf8')
    terms={'+z.force/80.0':'', 'friction::solve(prediction,links)':f'friction::solve_normal(prediction,links,{stiffness}.)'}
    for anchor,new in terms.items():
        if s.count(anchor)!=1:raise ValueError(anchor)
        s=s.replace(anchor,new)
    sim=d/'sim.cpp';sim.write_text(s,encoding='utf8')
    header=(path.parent/'tangent.hpp').read_text()
    end=header.rfind('}')
    inc=d/'tangent.hpp';inc.write_text(header[:end]+(DIR/'normal.inc').read_text()+header[end:])
    exe=d/'sim.exe';probe=d/'fixture.exe'
    cmd[-5]=os.path.relpath(sim,ROOT);cmd[-1]=os.path.relpath(exe,ROOT)
    test=['g++','-std=c++17','-O3','-Iexperiment','-I'+os.path.relpath(d,ROOT),
          os.path.relpath(DIR/'normal_fixture.cpp',ROOT),'-o',os.path.relpath(probe,ROOT)]
    inputs=dict(command=cmd,test=test,source=[sha(p) for p in (sim,inc,DIR/'normal_fixture.cpp',parent)])
    rec=d/'manifest.json'
    if not rec.exists():
        subprocess.run(test,cwd=ROOT,check=True);subprocess.run(cmd,cwd=ROOT,check=True)
        save(rec,dict(inputs=inputs,binary=sha(exe),probe=sha(probe)))
    elif json.loads(rec.read_text())!=dict(inputs=inputs,binary=sha(exe),probe=sha(probe)):raise ValueError(name)
    subprocess.run([str(probe)],check=True)
    return name,exe


def main():
    with ThreadPoolExecutor(2) as p:exes=dict(p.map(build,(5000,20000)))
    cases=[(seed,s,v,1800 if s=='ut_one' else 2400) for seed in SEEDS for s in ('ut_one','ut_two') for v in ('std','std20')]
    found=dispatch(exes,[(m,seed,s,v,'normal_screen',ticks) for m in exes for seed,s,v,ticks in cases])
    data={(m,seed,s,v):observation(d,ticks/10) for (m,seed,s,v,_,ticks),d in found.items()}
    for seed,s,v,ticks in cases:
        data['locked',seed,s,v]=observation(BASE/str(seed)/'raw'/(s+'__'+v),ticks/10)
    csv_out(DIR/'normal_screen.csv',[dict(mode=m,seed=seed,scene=s,variant=v,**x) for (m,seed,s,v),x in data.items()])
    checks=[]
    for m in exes:
        for seed in SEEDS:
            complete=all((m,seed,s,v) in data for s in ('ut_one','ut_two') for v in ('std','std20'))
            d_count=d_tail=d_enhanced=None;faster=more=False
            if complete:
                def value(s,v,key):return data[m,seed,s,v][key]
                def delta(v,key):return value('ut_two',v,key)-data['locked',seed,'ut_two',v][key]
                d_count=delta('std','N');d_tail=delta('std','at_least_120');d_enhanced=delta('std20','N')
                t=[value('ut_one',v,'Time_mean') for v in ('std20','std')]
                faster=None not in t and t[0]<t[1]
                more=value('ut_two','std20','N')>value('ut_two','std','N')
            checks.append(dict(mode=m,seed=seed,complete=complete,faster=faster,more=more,baseline_change=d_count,
                tail_change=d_tail,enhanced_change=d_enhanced,
                passed=complete and faster and more and d_count<0 and d_tail<0 and d_enhanced>=0))
    csv_out(DIR/'normal_gates.csv',checks)
    winner=next((m for m in exes if all(r['passed'] for r in checks if r['mode']==m)),None)
    if winner:
        dispatch(exes,[(winner,seed,s,v,'normal_full',None) for seed in SEEDS for s in CASES
                       for v in (CASES['ut_one'] if s=='circle' else CASES[s])])


if __name__=='__main__':main()
