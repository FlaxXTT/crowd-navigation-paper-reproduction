"""Test an independently bounded sticking impulse in the interpersonal contact network."""
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import subprocess
import sys

DIR=Path(__file__).resolve().parent
sys.path.insert(0,str(DIR.parent))
from trial import HERE,ROOT,batch,save,sha,table,csv_out
from contact_roles import observe
from cohorts import SEEDS,BASE
from study import CASES


def build(mode):
    d=DIR/'build'/mode;d.mkdir(exist_ok=True,parents=True)
    old=HERE/'deep/doors_friction/manifest.json'
    cmd=json.loads(old.read_text())['cmd']
    src=ROOT/cmd[-5]
    header=(src.parent/'tangent.hpp').read_text()
    at=header.rfind('}')
    if at<0:raise ValueError('Unexpected namespace')
    solver=(DIR/'static_friction.inc').read_text()
    if mode.endswith('_refined'):
        solver=solver.replace('    if(links.empty())return out;','    if(links.empty())return out;\n    const auto rhs=v;')
        marker='    out.after=40*inner(v,v);'
        if solver.count(marker)!=1:raise ValueError(marker)
        solver=solver.replace(marker,'    if(out.residual>tolerance)return finish_stick(rhs,v,links,impulse,ratio,tolerance,out);\n'+marker)
        solver=(DIR/'accelerated.inc').read_text()+solver
    (d/'tangent.hpp').write_text(header[:at]+solver+header[at:])
    code=src.read_text(encoding='utf8')
    anchor='friction::solve(prediction,links)'
    if code.count(anchor)!=1:raise ValueError(anchor)
    mu={'dry05':'.5','dry1':'1.'}[mode.removesuffix('_refined')]
    sim=d/'sim.cpp';sim.write_text(code.replace(anchor,f'friction::solve_stick(prediction,links,{mu})'),encoding='utf8')
    exe=d/'sim.exe';fixture=d/'fixture.exe';cmd[-5]=os.path.relpath(sim,ROOT);cmd[-1]=os.path.relpath(exe,ROOT)
    test=['g++','-std=c++17','-O3','-Iexperiment','-I'+os.path.relpath(d,ROOT),os.path.relpath(DIR/'static_fixture.cpp',ROOT),'-o',os.path.relpath(fixture,ROOT)]
    inp=dict(cmd=cmd,test=test,parent=sha(old),sources=[sha(p) for p in (sim,d/'tangent.hpp',DIR/'static_fixture.cpp')])
    manifest=d/'dry_build.json'
    if not manifest.exists():
        subprocess.run(test,cwd=ROOT,check=True)
        subprocess.run(cmd,cwd=ROOT,check=True)
        save(manifest,dict(inputs=inp,exe=sha(exe),fixture=sha(fixture)))
    elif json.loads(manifest.read_text())!=dict(inputs=inp,exe=sha(exe),fixture=sha(fixture)):raise ValueError(mode)
    subprocess.run([str(fixture)],check=True)
    return exe


def dispatch(exes,entries):
    # Record guard messages outside trial.execute's temporary staging directory.
    from trial import execute
    jobs=[];outputs={}
    for m,seed,s,v,kind,ticks in entries:
        d=DIR/'stick_runs'/kind/m/str(seed)/'raw'/(s+'__'+v)
        d.parent.mkdir(parents=True,exist_ok=True)
        jobs.append((exes[m],BASE/str(seed)/'inputs/scenes'/(s+'.scene'),v,d,ticks))
    def attempt(job):
        try:execute(job)
        except subprocess.CalledProcessError as exc:return dict(exit=exc.returncode,command=exc.cmd)
        return None
    with ThreadPoolExecutor(7) as pool:
        for e,j,f in zip(entries,jobs,pool.map(attempt,jobs)):
            if f:save(j[3].parent/(j[3].name+'.failed.json'),f)
            else:outputs[e]=j[3]
    return outputs


def observation(d,end):
    vals=observe(d,end);people=[float(r['end'])-float(r['added']) for r in table(d/'individuals.csv')
        if r['support']=='0' and r['arrived']=='1' and float(r['added'])>50 and float(r['end'])<end]
    for threshold in (120,150,180):
        vals[f'at_least_{threshold}']=sum(t>=threshold-1e-9 for t in people)
    return vals


def main(refined=False):
    suffix='_refined' if refined else ''
    modes=('dry05'+suffix,'dry1'+suffix)
    with ThreadPoolExecutor(2) as p:exes=dict(zip(modes,p.map(build,modes)))
    cases=[(seed,s,v,1800 if s=='ut_one' else 2400) for seed in SEEDS for s in ('ut_one','ut_two') for v in ('std','std20')]
    entries=[(m,seed,s,v,'screen',tick) for m in modes for seed,s,v,tick in cases]
    out=dispatch(exes,entries)
    rows=[dict(mode=m,seed=seed,scene=s,variant=v,**observation(d,tick/10)) for (m,seed,s,v,_,tick),d in out.items()]
    for seed,s,v,tick in cases:
        rows.append(dict(mode='locked',seed=seed,scene=s,variant=v,**observation(BASE/str(seed)/'raw'/(s+'__'+v),tick/10)))
    csv_out(DIR/f'stick_screen{suffix}.csv',rows)
    data={(r['mode'],r['seed'],r['scene'],r['variant']):r for r in rows};checks=[]
    for m in modes:
        for seed in SEEDS:
            ok=all((m,seed,s,v) in data for s in ('ut_one','ut_two') for v in ('std','std20'))
            tail=extra=None;faster=False
            if ok:
                def delta(v,k):return data[m,seed,'ut_two',v][k]-data['locked',seed,'ut_two',v][k]
                tail=delta('std','at_least_120');extra=delta('std20','N')
                t=[data[m,seed,'ut_one',v]['Time_mean'] for v in ('std20','std')]
                faster=None not in t and t[0]<t[1]
            checks.append(dict(mode=m,seed=seed,complete=ok,tail_delta=tail,enhanced_N_delta=extra,faster=faster,
                               passed=ok and tail<0 and extra>0 and faster))
    csv_out(DIR/f'stick_gates{suffix}.csv',checks)
    tail=dispatch(exes,[('dry1'+suffix,seed,'ut_two','std','tail',3000) for seed in SEEDS])
    if tail:
        csv_out(DIR/f'stick_tail{suffix}.csv',[dict(seed=seed,**observation(d,300)) for (_,seed,_,_,_,_),d in tail.items()])
    winner=next((m for m in modes if all(r['passed'] for r in checks if r['mode']==m)),None)
    save(DIR/f'stick_selection{suffix}.json',dict(winner=winner,gates=sha(DIR/f'stick_gates{suffix}.csv')))
    if winner:dispatch(exes,[(winner,seed,s,v,'full',None) for seed in SEEDS for s in CASES for v in (CASES['ut_one'] if s=='circle' else CASES[s])])


if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--refined',action='store_true')
    main(parser.parse_args().refined)
