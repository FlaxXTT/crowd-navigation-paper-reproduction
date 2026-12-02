"""Factorial discovery experiment on the density estimate and the local sampling radius."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import subprocess
import sys

DIR=Path(__file__).resolve().parent
sys.path.insert(0,str(DIR.parent))
from streams_bank import AREA
from trial import HERE,ROOT,batch,csv_out,save,sha,stats,table

SEEDS=(20201203,71001)
SCENES=('ut_one','ut_two','ut_guide')
ARMS=('streams','streams20')
BASE=HERE/'study/doors_friction_video3_aligned'
MODES=[f'{density}_{speed}' for density in ('full','visible','near') for speed in ('nominal','adjusted')]


def edit(text,anchor,replacement):
    if text.count(anchor)!=1:
        raise ValueError(anchor)
    return text.replace(anchor,replacement)


def build(mode):
    density,speed=mode.split('_')
    prior=HERE/'speed_transfer/build'/speed
    d=DIR/'build'/mode
    d.mkdir(exist_ok=True,parents=True)
    old=json.loads((prior/'build.json').read_text())['inputs']
    sp,lp=prior/'sim.cpp',prior/'local.cpp'
    if (sha(sp),sha(lp))!=(old['sim'],old['local']):raise ValueError('Input sources changed')
    sim,local=sp.read_text(encoding='utf8'),lp.read_text(encoding='utf8')
    radius='const double rho=std::min(1.0,6.0*radius*radius*count/(stream_range*stream_range));'
    if density=='visible':local=edit(local,radius,AREA)
    if density=='near':
        start=local.index('int density_count(')
        end=local.index('\n}',start)
        block=local[start:end]
        if block.count('stream_range*stream_range')!=2:raise ValueError('density lookup changed')
        local=local[:start]+block.replace('stream_range*stream_range','25.')+local[end:]
        local=edit(local,radius,radius.replace('stream_range*stream_range','25.'))
    anchor='Vec streams(const std::vector<Agent>&'
    local=edit(local,anchor,'void stream_observation(int,double,double,double);\n'+anchor)
    anchor='    return rotate(unit(total),incentive*turn)*speed;'
    local=edit(local,anchor,'    stream_observation(a.id,rho,incentive,speed_sum/contributing);\n'+anchor)
    sim=edit(sim,'std::vector<Transfer> transfer;', '''std::vector<Transfer> transfer;
struct Walking {double distance=0,rho=0,individual=0,flow=0;int decisions=0;};
std::vector<Walking> walking;
std::ofstream walking_csv;
void stream_observation(int id,double rho,double individual,double flow){
    auto& w=walking.at(id);++w.decisions;
    w.rho+=rho;w.individual+=individual;w.flow+=flow;
}''')
    sim=edit(sim,'    transfer.resize(scene.requests.size());','    walking.resize(scene.requests.size());\n    transfer.resize(scene.requests.size());')
    sim=edit(sim,'            double distance=norm(q-a.p);','            double distance=norm(q-a.p);\n            if(norm2(a.v)>=.25)walking.at(a.id).distance+=distance;')
    sim=edit(sim,'    const auto& counts=transfer.at(a.id);',r'''    const auto& w=walking.at(a.id);
    walking_csv<<a.id<<','<<w.distance<<','<<w.decisions<<','<<w.rho<<','<<w.individual<<','<<w.flow<<'\n';
    const auto& counts=transfer.at(a.id);''')
    sim=edit(sim,'speed_audit.open(folder/"transfer.csv");',r'''walking_csv.exceptions(std::ios::badbit|std::ios::failbit);
        walking_csv.open(folder/"walking.csv");
        walking_csv<<std::setprecision(15)<<"id,moving_distance,decisions,rho_sum,individual_sum,flow_sum\n";
        speed_audit.open(folder/"transfer.csv");''')
    src=[d/'sim.cpp',d/'local.cpp']
    for p,content in zip(src,(sim,local)):
        if p.exists() and p.read_text(encoding='utf8')!=content:raise ValueError(f'Changed build: {d}')
        p.write_text(content,encoding='utf8')
    exe=d/'sim.exe'
    command=old['command'][:]
    command[-5],command[-3],command[-1]=[os.path.relpath(p,ROOT) for p in (*src,exe)]
    inputs=dict(sources=[sha(p) for p in src],parent=sha(prior/'build.json'),command=command)
    receipt=d/'build.json'
    if not receipt.exists():
        subprocess.run(command,check=True,cwd=ROOT)
        save(receipt,dict(inputs=inputs,binary=sha(exe)))
    elif json.loads(receipt.read_text())!=dict(inputs=inputs,binary=sha(exe)):
        raise ValueError(f'Inconsistent binary: {d}')
    return exe


def collect(mode,seed,s,v,d,ticks):
    end=ticks/10
    people=[r for r in table(d/'individuals.csv') if r['support']=='0' and r['arrived']=='1'
            and float(r['added'])>50 and float(r['end'])<end]
    by_id={r['id']:r for r in table(d/'walking.csv')}
    frames={r['id']:r for r in table(d/'transfer.csv')}
    total_time=total_dist=decisions=rho=individual=flow=total_frames=0.
    for a in people:
        w,t=by_id[a['id']],frames[a['id']]
        count,slow=int(t['frames']),int(t['actual_slow'])
        if abs(.1*slow-float(a['slow']))>1e-5 or abs(.1*count-(float(a['end'])-float(a['added'])))>1e-5:
            raise ValueError(f'Frame counts differ at {d}')
        distance=float(w['moving_distance'])
        lost=float(a['dist'])-distance
        if not -1e-6<=lost<=.5*.1*slow+1e-6:raise ValueError(f'Distance bounds violated: {d}')
        total_time+=.1*(count-slow);total_dist+=distance
        total_frames+=count;decisions+=int(w['decisions']);rho+=float(w['rho_sum'])
        individual+=float(w['individual_sum']);flow+=float(w['flow_sum'])
    if ticks==1800 and mode.startswith('full_'):
        old=HERE/'speed_transfer/runs/1800'/mode.split('_')[1]/str(seed)/d.name
        for file in ('events.csv','trace.csv','individuals.csv','frames.csv','damping.csv','transfer.csv'):
            if sha(d/file)!=sha(old/file):raise ValueError(f'Changed control: {d/file}')
    return dict(mode=mode,seed=seed,scene=s,variant=v,**stats(d,end),moving_speed=total_dist/total_time if total_time else None,
                stream_coverage=decisions/total_frames if total_frames else None,rho=rho/decisions if decisions else None,
                personal_weight=individual/decisions if decisions else None,flow_speed=flow/decisions if decisions else None)


def run(modes,ticks,all_cases=False):
    from study import CASES
    with ThreadPoolExecutor(2) as pool:binaries=dict(zip(modes,pool.map(build,modes)))
    jobs=[];entries=[]
    for m in modes:
        for seed in SEEDS:
            base=BASE/str(seed)/'inputs/scenes'
            for s in (CASES if all_cases else SCENES):
                arms=(CASES['ut_one'] if s=='circle' else CASES[s]) if all_cases else ARMS
                for v in arms:
                    d=DIR/'runs'/str(ticks)/m/str(seed)/'raw'/(s+'__'+v)
                    d.parent.mkdir(exist_ok=True,parents=True)
                    jobs.append((binaries[m],base/(s+'.scene'),v,d,None if all_cases else ticks))
                    if s in SCENES:entries.append((m,seed,s,v,d,ticks))
    batch(jobs,8)
    rows=[collect(*entry) for entry in entries]
    csv_out(DIR/f'results_{ticks}.csv',rows)
    return rows


def screen(rows):
    r={(x['mode'],x['seed'],x['scene'],x['variant']):x for x in rows}
    checks=[];rank=[]
    for m in MODES:
        deltas=[]
        for seed in SEEDS:
            def val(s,v,k):return r[m,seed,s,v][k]
            reduction=r['full_nominal',seed,'ut_guide','streams']['moving_speed']-val('ut_guide','streams','moving_speed')
            single=val('ut_one','streams20','Time_mean')<val('ut_one','streams','Time_mean')
            two=val('ut_two','streams20','N')>val('ut_two','streams','N')
            guide=val('ut_guide','streams','N')>val('ut_two','streams','N')
            passed=reduction>=.02 and single and two and guide
            checks.append(dict(mode=m,seed=seed,guide_speed_reduction=reduction,single=single,two=two,guide=guide,passed=passed))
            if passed:deltas.append(reduction)
        if len(deltas)==len(SEEDS):rank.append((min(deltas),m))
    csv_out(DIR/'gates.csv',checks)
    winner=max(rank)[1] if rank else None
    save(DIR/'selection.json',dict(winner=winner,rule=sha(DIR/'protocol.md'),short_results=sha(DIR/'results_1800.csv')))
    return winner


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--confirm',action='store_true')
    args=parser.parse_args()
    chosen=screen(run(MODES,1800))
    print('Eligible candidate:',chosen,flush=True)
    if args.confirm and chosen:run([chosen],3000,True)
