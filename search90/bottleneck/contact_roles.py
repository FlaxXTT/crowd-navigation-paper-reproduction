"""Separate wall and interpersonal tangential coupling in the selected simulation."""
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import subprocess
import sys

DIR=Path(__file__).resolve().parent
sys.path.insert(0,str(DIR.parent))
from trial import HERE,ROOT,execute,csv_out,save,sha,stats,table
from cohorts import SEEDS,BASE

MODES=('people','walls','neither')


def build(mode):
    d=DIR/'build'/mode;d.mkdir(parents=True,exist_ok=True)
    parent=HERE/'deep/doors_friction/manifest.json'
    cmd=json.loads(parent.read_text())['cmd']
    source=ROOT/cmd[-5]
    sim=d/'sim.cpp';sim.write_bytes(source.read_bytes())
    head=(source.parent/'tangent.hpp').read_text(encoding='utf8')
    for disable,anchor in [(mode!='people','links.push_back({i,agents[j].fixed?-1:j,{-n.y,n.x},factor*depth});'),
                           (mode!='walls','for(auto& w:walls)links.push_back({i,-1,{-w.n.y,w.n.x},factor*w.depth});')]:
        if head.count(anchor)!=1:raise ValueError(anchor)
        if disable:head=head.replace(anchor,'/* Tangential link disabled for this contact class. */')
    (d/'tangent.hpp').write_text(head,encoding='utf8')
    exe=d/'sim.exe';cmd[-5]=os.path.relpath(sim,ROOT);cmd[-1]=os.path.relpath(exe,ROOT)
    inputs=dict(cmd=cmd,sim=sha(sim),header=sha(d/'tangent.hpp'),parent=sha(parent))
    rec=d/'build.json'
    if not rec.exists():
        subprocess.run(cmd,cwd=ROOT,check=True)
        save(rec,dict(inputs=inputs,exe=sha(exe)))
    elif json.loads(rec.read_text())!=dict(inputs=inputs,exe=sha(exe)):raise ValueError(mode)
    return exe


def observe(d,end):
    result=stats(d,end);f={float(r['t']):int(r['arrived']) for r in table(d/'frames.csv')}
    result.update(arrived=f[end],flux=f[end]-f[end-60])
    return result


def run(modes,ticks):
    with ThreadPoolExecutor(2) as pool:exes=dict(zip(modes,pool.map(build,modes)))
    jobs=[];keys=[];rows=[]
    for seed in SEEDS:
        for scene in ('ut_one','ut_two'):
            for v in ('std','std20'):
                case=scene+'__'+v
                base=BASE/str(seed)
                rows.append(dict(mode='both',seed=seed,scene=scene,variant=v,**observe(base/'raw'/case,ticks/10)))
                for m in modes:
                    d=DIR/'runs'/str(ticks)/m/str(seed)/case
                    d.parent.mkdir(exist_ok=True,parents=True)
                    jobs.append((exes[m],base/'inputs/scenes'/(scene+'.scene'),v,d,ticks));keys.append((m,seed,scene,v))
    def attempt(job):
        try:
            execute(job)
        except subprocess.CalledProcessError as exc:
            return dict(command=exc.cmd,returncode=exc.returncode)
        return None
    failures=[]
    with ThreadPoolExecutor(8) as pool:
        for (m,seed,s,v),job,failure in zip(keys,jobs,pool.map(attempt,jobs)):
            if failure:failures.append(dict(mode=m,seed=seed,scene=s,variant=v,**failure))
            else:rows.append(dict(mode=m,seed=seed,scene=s,variant=v,**observe(job[3],ticks/10)))
    save(DIR/f'failures_{ticks}.json',failures)
    csv_out(DIR/f'contact_{ticks}.csv',rows)
    return rows


def main():
    short=run(MODES,1800);checks=[]
    d={(r['mode'],r['seed'],r['scene'],r['variant']):r for r in short}
    for m in MODES:
        for seed in SEEDS:
            complete=all((m,seed,s,v) in d for s in ('ut_one','ut_two') for v in ('std','std20'))
            faster=more=False;delta=plus=None
            if complete:
                def value(s,v,k):return d[m,seed,s,v][k]
                faster=value('ut_one','std20','Time_mean')<value('ut_one','std','Time_mean')
                more=value('ut_two','std20','N')>value('ut_two','std','N')
                delta=value('ut_two','std','flux')-d['both',seed,'ut_two','std']['flux']
                plus=value('ut_two','std20','flux')-d['both',seed,'ut_two','std20']['flux']
            checks.append(dict(mode=m,seed=seed,complete=complete,faster=faster,more=more,
                               standard_flux_delta=delta,enhanced_flux_delta=plus,
                               passed=complete and faster and more and delta<0 and plus>=0))
    csv_out(DIR/'contact_gates.csv',checks)
    eligible=[m for m in MODES if all(r['passed'] for r in checks if r['mode']==m)]
    if eligible:run(eligible,3000)


if __name__=='__main__':main()
