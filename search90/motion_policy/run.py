"""Test the published simulator's actuation limits and viewing-direction update independently."""
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import subprocess
import sys

DIR=Path(__file__).resolve().parent
sys.path.insert(0,str(DIR.parent))
from trial import HERE,ROOT,batch,csv_out,save,sha,stats,table

BASE=HERE/'study/doors_friction_video3_aligned'
MODES=('limits','view','both','limits_exact','both_exact')
SEEDS=(20201203,71001)
SCENES=('ut_one','ut_two','ut_guide')
ARMS=('std','std20','streams','streams20')


def substitute(source,anchor,value):
    if source.count(anchor)!=1:
        raise ValueError(anchor)
    return source.replace(anchor,value)


def build(mode):
    dest=DIR/'build'/mode
    dest.mkdir(exist_ok=True,parents=True)
    base=HERE/'deep/doors_friction/manifest.json'
    command=json.loads(base.read_text())['cmd']
    parent=ROOT/command[-5]
    source=parent.read_text(encoding='utf8')
    if mode in ('limits_exact','both_exact'):
        source=substitute(source,'prediction[i]=a.v+((z.next-a.v)/0.25+z.force/80.0)*dt;', '''const Vec acceleration=(z.next-a.v)/0.25;
              const double acceleration2=norm2(acceleration);
              const bool limit_acceleration=acceleration2>25.;
              const Vec active=limit_acceleration ? acceleration*(5./std::sqrt(acceleration2)) : acceleration;
              const Vec free_velocity=a.v+active*dt;
              const double speed2=norm2(free_velocity);
              if(speed2>1.8*1.8)
                  prediction[i]=free_velocity*(1.8/std::sqrt(speed2))+(z.force/80.0)*dt;
              else if(limit_acceleration)
                  prediction[i]=a.v+(active+z.force/80.0)*dt;
              else
                  prediction[i]=a.v+((z.next-a.v)/0.25+z.force/80.0)*dt;''')
    elif mode in ('limits','both'):
        source=substitute(source,'prediction[i]=a.v+((z.next-a.v)/0.25+z.force/80.0)*dt;', '''auto bounded=[](Vec v,double maximum){
                const double speed2=norm2(v);
                return speed2>maximum*maximum ? v*(maximum/std::sqrt(speed2)) : v;
              };
              const Vec acceleration=bounded((z.next-a.v)/0.25,5.0);
              const Vec active_velocity=bounded(a.v+acceleration*dt,1.8);
              prediction[i]=active_velocity+z.force*(dt/80.0);''')
    if mode in ('view','both','both_exact'):
        source=substitute(source,'a.dir=unit(a.dir+(unit(z.next)-a.dir)*(dt/0.25));',
                          '''const Vec view=(a.v*2.0+z.adj)/3.0;
            if(norm2(view)>.01)a.dir=unit(view);''')
    sim,exe=dest/'sim.cpp',dest/'sim.exe'
    if sim.exists() and sim.read_text(encoding='utf8')!=source:
        raise ValueError(f'Changed build at {dest}')
    sim.write_text(source,encoding='utf8')
    command[-5]=os.path.relpath(sim,ROOT)
    command[-1]=os.path.relpath(exe,ROOT)
    command.insert(5,'-I'+os.path.relpath(parent.parent,ROOT))
    inputs=dict(source=sha(sim),parent_manifest=sha(base),command=command)
    record=dest/'build.json'
    if not record.exists():
        subprocess.run(command,cwd=ROOT,check=True)
        save(record,dict(inputs=inputs,binary=sha(exe)))
    elif json.loads(record.read_text())!=dict(inputs=inputs,binary=sha(exe)):
        raise ValueError(f'Stale binary at {dest}')
    return exe


def observe(folder,end):
    rows={float(r['t']):r for r in table(folder/'frames.csv')}
    output=stats(folder,end)
    output['arrived']=int(rows[end]['arrived'])
    output['late_flux']=output['arrived']-int(rows[end-60]['arrived'])
    return output


def main():
    with ThreadPoolExecutor(2) as workers:
        binaries=dict(zip(MODES,workers.map(build,MODES)))
    jobs=[];entries=[]
    for seed in SEEDS:
        for s in SCENES:
            for v in ARMS:
                key=s+'__'+v
                entries.append(('locked',seed,s,v,BASE/str(seed)/'raw'/key))
                for mode,exe in binaries.items():
                    d=DIR/'runs'/mode/str(seed)/key
                    jobs.append((exe,BASE/str(seed)/'inputs/scenes'/(s+'.scene'),v,d,1800))
                    entries.append((mode,seed,s,v,d))
    for parent in sorted({job[3].parent for job in jobs}):
        parent.mkdir(parents=True,exist_ok=True)
    batch(jobs,8)
    rows=[dict(mode=m,seed=seed,scene=s,variant=v,**observe(d,180)) for m,seed,s,v,d in entries]
    csv_out(DIR/'short.csv',rows)
    data={(r['mode'],r['seed'],r['scene'],r['variant']):r for r in rows}
    decisions=[]
    for m in MODES:
        for seed in SEEDS:
            def value(mode,scene,v,metric):
                return data[mode,seed,scene,v][metric]
            delta=sum(value(m,'ut_two',v,'late_flux')-value('locked','ut_two',v,'late_flux') for v in ('std','streams'))
            positive=all(value(m,'ut_two',v+'20','N')>value(m,'ut_two',v,'N') for v in ('std','streams'))
            faster=all(value(m,'ut_one',v+'20','Time_mean')<value(m,'ut_one',v,'Time_mean') for v in ('std','streams'))
            decisions.append(dict(mode=m,seed=seed,baseline_flux_delta=delta,dual_positive=positive,single_faster=faster,eligible=delta<0 and positive and faster))
    csv_out(DIR/'screen.csv',decisions)
    print(decisions,flush=True)


if __name__=='__main__':
    main()
