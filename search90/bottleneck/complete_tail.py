"""Complete any remaining 300-second tail using a verified dual rescue at rejected frames only."""
import json
import os
from pathlib import Path
import subprocess
import sys
DIR=Path(__file__).resolve().parent
sys.path.insert(0,str(DIR.parent))
from trial import ROOT,batch,csv_out,save,sha,table
from cohorts import BASE,SEEDS
from stick import observation


def main(active=False):
    parent=DIR/'certified_build'
    name='active' if active else 'sparse'
    d=DIR/(name+'_build');d.mkdir(exist_ok=True)
    h=(parent/'tangent.hpp').read_text()
    anchor='inline Audit finish_stick('
    failure='throw std::runtime_error("refined static contact gap guard");'
    if h.count(anchor)!=1 or h.count(failure)!=1:raise ValueError('Unexpected fallback structure')
    bridge=(DIR/'bridge.inc').read_text()
    if active:bridge=bridge.replace('dual_rescue.py','dual_rescue_active.py')
    h=h.replace(anchor,bridge+'\n'+anchor).replace(failure,'return sparse_fallback(rhs,velocity,links,impulse,ratio,tolerance,out);')
    (d/'tangent.hpp').write_text(h)
    s=(parent/'sim.cpp').read_text(encoding='utf8')
    s=s.replace('#include "tangent.hpp"','#include <process.h>\nstd::filesystem::path rescue_folder;\n#include "tangent.hpp"')
    s=s.replace('Output out(folder);','rescue_folder=folder; Output out(folder);')
    sim=d/'sim.cpp';sim.write_text(s,encoding='utf8');exe=d/'sim.exe'
    cmd=json.loads((parent/'build.json').read_text())['inputs']['command']
    cmd[-5]=os.path.relpath(sim,ROOT);cmd[-1]=os.path.relpath(exe,ROOT)
    sources=[d/'tangent.hpp',sim,DIR/'dual_rescue.py']
    if active:sources.extend(DIR/f for f in ('active_dual.py','dual_rescue_active.py'))
    conf=dict(source=[sha(p) for p in sources],parent=sha(parent/'build.json'),cmd=cmd)
    rec=d/'manifest.json'
    if not rec.exists():
        subprocess.run(cmd,check=True,cwd=ROOT);save(rec,dict(inputs=conf,exe=sha(exe)))
    elif json.loads(rec.read_text())!=dict(inputs=conf,exe=sha(exe)):raise ValueError('Source changed')
    jobs=[];cases=[]
    for seed in SEEDS:
        target=DIR/'certified_tail'/str(seed)/'ut_two__std'
        if not (target/'receipt.json').exists():
            target=DIR/(name+'_tail')/str(seed)/'ut_two__std';target.parent.mkdir(parents=True,exist_ok=True)
            jobs.append((exe,BASE/str(seed)/'inputs/scenes/ut_two.scene','std',target,3000))
        cases.append((seed,target))
    batch(jobs,2)
    tail=[];verification=[]
    for seed,target in cases:
        dt=table(target/'damping.csv')
        pops={r['t']:int(r['n']) for r in table(target/'frames.csv')}
        # Solver used frame-start count. Include arrived agents removed at the end of the step.
        counts={r['t']:(int(r['admitted']),int(r['arrived'])) for r in table(target/'frames.csv')}
        previous_arrivals=0;largest=0.
        for r in dt:
            admitted,arrived=counts[r['t']]
            n=max(1,admitted-previous_arrivals);previous_arrivals=arrived
            largest=max(largest,(2*float(r['residual'])/n)**.5)
        if len(dt)!=3000 or largest>1.000001e-4:raise ValueError(f'Invalid full-frame certificate: {seed}')
        prev=DIR/'stick_runs/tail/dry1_refined'/str(seed)/'raw/ut_two__std'
        if (prev/'receipt.json').exists():
            for f in ('events','frames','individuals','trace'):
                if sha(target/(f+'.csv'))!=sha(prev/(f+'.csv')):raise ValueError(f'Replay mismatch {seed}/{f}')
                verification.append(dict(seed=seed,file=f,sha256=sha(target/(f+'.csv'))))
        calls=target/'sparse_calls.csv'
        tail.append(dict(seed=seed,certified_frames=len(dt),max_rms_bound=largest,sparse_calls=len(calls.read_text().splitlines()) if calls.exists() else 0,
                         **observation(target,300)))
    csv_out(DIR/'certified_tail.csv',tail)
    if verification:csv_out(DIR/'certificate_replays.csv',verification)


if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--active',action='store_true')
    main(parser.parse_args().active)
