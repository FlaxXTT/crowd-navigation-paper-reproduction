"""Isolate the angular sampler's radius and log the realized command-to-motion transfer."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys

DIR=Path(__file__).resolve().parent
sys.path.insert(0,str(DIR.parent))
from trial import HERE,ROOT,batch,csv_out,save,sha,stats,table

BASE=HERE/'study/doors_friction_video3_aligned'
SEEDS=(20201203,71001)
SCENES=('ut_one','ut_two','ut_guide')
ARMS=('std','streams','streams20')
MODES=('nominal','adjusted')
FIELDS=('frames','adjusted_under_one','command_slow','actual_slow','both_slow')


def replace_once(source,anchor,value):
    if source.count(anchor)!=1:
        raise ValueError(anchor)
    return source.replace(anchor,value)


def build(mode):
    folder=DIR/'build'/mode
    folder.mkdir(parents=True,exist_ok=True)
    parent=HERE/'deep/doors_friction/manifest.json'
    command=json.loads(parent.read_text())['cmd']
    simpath=ROOT/command[-5]
    localpath=ROOT/command[-3]
    sim=simpath.read_text(encoding='utf8')
    local=localpath.read_text(encoding='utf8')
    if mode=='adjusted':
        anchor='focal.nominal=float(a.speed);'
        local=replace_once(local,anchor,anchor+'''
    if(std::abs(norm(adjusted)-a.speed)>1e-9)
        focal.nominal=focal.pref.magnitude();''')
    sim=replace_once(sim,'std::ofstream damping_audit;', '''std::ofstream damping_audit, speed_audit;
struct Transfer { int frames=0, low_adjusted=0, low_command=0, low_actual=0, low_both=0; };
std::vector<Transfer> transfer;''')
    sim=replace_once(sim,'    setup_planner(scene.world);','    transfer.resize(scene.requests.size());\n    setup_planner(scene.world);')
    sim=replace_once(sim,'    out.individuals<<a.id',r'''    const auto& counts=transfer.at(a.id);
    speed_audit<<a.id<<','<<counts.frames<<','<<counts.low_adjusted<<','<<counts.low_command<<','
               <<counts.low_actual<<','<<counts.low_both<<'\n';
    out.individuals<<a.id''')
    sim=replace_once(sim,'            double distance=norm(q-a.p);','''            auto& counts=transfer.at(a.id);
            ++counts.frames;
            counts.low_adjusted+=norm2(z.adj)<1.;
            counts.low_command+=norm2(z.next)<.25;
            counts.low_actual+=norm2(a.v)<.25;
            counts.low_both+=norm2(z.next)<.25 && norm2(a.v)<.25;
            double distance=norm(q-a.p);''')
    sim=replace_once(sim,'Output out(folder);',r'''speed_audit.exceptions(std::ios::badbit|std::ios::failbit);
        speed_audit.open(folder/"transfer.csv");
        speed_audit<<"id,frames,adjusted_under_one,command_slow,actual_slow,both_slow\n";
        Output out(folder);''')
    sp,lp,exe=(folder/n for n in ('sim.cpp','local.cpp','sim.exe'))
    for path,content in [(sp,sim),(lp,local)]:
        if path.exists() and path.read_text(encoding='utf8')!=content:
            raise ValueError(f'Changed build source: {path}')
        path.write_text(content,encoding='utf8')
    command[-5],command[-3],command[-1]=[os.path.relpath(p,ROOT) for p in (sp,lp,exe)]
    command.insert(5,'-I'+os.path.relpath(simpath.parent,ROOT))
    inputs={'command':command,'sim':sha(sp),'local':sha(lp),'parent':sha(parent)}
    receipt=folder/'build.json'
    if not receipt.exists():
        subprocess.run(command,cwd=ROOT,check=True)
        save(receipt,dict(inputs=inputs,binary=sha(exe)))
    elif json.loads(receipt.read_text())!=dict(inputs=inputs,binary=sha(exe)):
        raise ValueError(f'Stale executable at {folder}')
    return exe


def eligible(folder,end):
    return [r for r in table(folder/'individuals.csv') if r['arrived']=='1' and r['support']=='0'
            and float(r['added'])>50 and float(r['end'])<end]


def run(ticks):
    jobs=[]; entries=[]
    for mode in MODES:
        exe=build(mode)
        for seed in SEEDS:
            for s in SCENES:
                for v in ARMS:
                    key=s+'__'+v
                    dest=DIR/'runs'/str(ticks)/mode/str(seed)/key
                    jobs.append((exe,BASE/str(seed)/'inputs/scenes'/(s+'.scene'),v,dest,ticks))
                    entries.append((mode,seed,s,v,dest))
    batch(jobs,7)
    rows=[]
    for mode,seed,s,v,dest in entries:
        people=eligible(dest,ticks/10)
        original=BASE/str(seed)/'raw'/dest.name
        if mode=='nominal' and eligible(original,ticks/10)!=people:
            raise ValueError(f'Instrumented result differs: {dest}')
        if mode=='adjusted' and v=='std':
            control=DIR/'runs'/str(ticks)/'nominal'/str(seed)/dest.name
            for file in ('events.csv','trace.csv','frames.csv','individuals.csv','damping.csv','transfer.csv'):
                if sha(control/file)!=sha(dest/file):
                    raise ValueError(f'Standard should not change: {dest/file}')
        probe={r['id']:r for r in table(dest/'transfer.csv')}
        for p in people:
            if abs(float(p['slow'])-.1*int(probe[p['id']]['actual_slow']))>1e-6:
                raise ValueError(f'SlowTime mismatch: {dest}')
        counts={k:sum(int(probe[p['id']][k]) for p in people) for k in FIELDS}
        values=stats(dest,ticks/10)
        rows.append(dict(mode=mode,seed=seed,scene=s,variant=v,**values,**counts))
    csv_out(DIR/f'results_{ticks}.csv',rows)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--ticks',type=int,choices=(1800,3000),default=1800)
    run(parser.parse_args().ticks)
