"""Apply the same terminal-time semantics to every candidate and all simulated agents."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

DIR=Path(__file__).resolve().parent
sys.path.insert(0,str(DIR.parent))
from trial import HERE,ROOT,batch,csv_out,save,sha,stats,table
from study import CASES
from probe import change

BASE=HERE/'study/doors_friction_video3_aligned'
DENS=HERE/'density_speed'
HIST=HERE/'historical_kernel'
MODES=('visible_nominal','visible_neighbors')
SEEDS=(20201203,71001)


def build(mode):
    src=DENS/'build'/mode
    d=DIR/'terminal'/mode
    upstream=d/'upstream'
    shutil.copytree(HIST/'upstream',upstream,dirs_exist_ok=True)
    text=(upstream/'bodies.inc').read_text(encoding='utf8')
    text=change(text,'const float candidateTTC =','float candidateTTC =')
    anchor='// compute the distance to collision, bounded by the viewing distance'
    text=change(text,anchor,'''const double entry=goal_entry_time(double(agent->goal.x())-currentPos.x(),
        double(agent->goal.y())-currentPos.y(),velocity.x(),velocity.y(),.5);
    if(entry<candidateTTC)candidateTTC=MaxFloat;
    '''+anchor)
    (upstream/'bodies.inc').write_text(text,encoding='utf8')
    header=(HIST/'kernel.hpp').read_text(encoding='utf8')
    header=change(header,'Vector2D position,velocity,pref;','Vector2D position,velocity,pref,goal;')
    (d/'kernel.hpp').write_text('#include "search90/orbit/goal_time.hpp"\n'+header,encoding='utf8')
    local=(src/'local.cpp').read_text(encoding='utf8')
    local=change(local,'focal.position=to_float(a.p);','focal.goal=to_float(a.goal); focal.position=to_float(a.p);')
    lp=d/'local.cpp';lp.write_text(local,encoding='utf8')
    exe,fixture=d/'sim.exe',d/'fixture.exe'
    ref=src/'build.json';cmd=json.loads(ref.read_text())['inputs']['command'][:]
    cmd[-3]=os.path.relpath(lp,ROOT);cmd[-1]=os.path.relpath(exe,ROOT)
    test=['g++','-std=c++17','-O3','-fno-fast-math','-ffp-contract=off','-I.','-I'+os.path.relpath(d,ROOT),
          os.path.relpath(DIR/'goal_fixture.cpp',ROOT),'-o',os.path.relpath(fixture,ROOT)]
    inputs=dict(parent=sha(ref),command=cmd,test=test,source=[sha(p) for p in
        (lp,d/'kernel.hpp',upstream/'bodies.inc',DIR/'goal_time.hpp',DIR/'goal_fixture.cpp')])
    receipt=d/'build.json'
    if not receipt.exists():
        subprocess.run(test,check=True,cwd=ROOT);subprocess.run(cmd,check=True,cwd=ROOT)
        save(receipt,dict(inputs=inputs,binary=sha(exe),fixture=sha(fixture)))
    elif json.loads(receipt.read_text())!=dict(inputs=inputs,binary=sha(exe),fixture=sha(fixture)):raise ValueError(mode)
    subprocess.run([str(fixture)],check=True)
    return exe


def jobs_for(modes,seeds,conditions,kind,ticks):
    jobs=[]
    for m in modes:
        for seed in seeds:
            for s,v in conditions:
                d=DIR/'terminal_runs'/kind/m/str(seed)/'raw'/(s+'__'+v)
                d.parent.mkdir(exist_ok=True,parents=True)
                jobs.append((DIR/'terminal'/m/'sim.exe',BASE/str(seed)/'inputs/scenes'/(s+'.scene'),v,d,ticks))
    batch(jobs,8)
    return jobs


def main():
    for m in MODES:build(m)
    jobs=jobs_for(MODES,[20201203],[('circle','complete')],'circle',None)
    circle=[]
    for (m,who),job in zip(zip(MODES,(22,43)),jobs):
        a=table(job[3]/'individuals.csv')
        focal=next(r for r in a if int(r['id'])==who)
        circle.append(dict(mode=m,N=sum(r['arrived']=='1' for r in a),id=who,subject_arrived=focal['arrived'],
                           subject_end=focal['end'],subject_distance=focal['dist']))
    csv_out(DIR/'terminal_circle.csv',circle)
    if any(r['N']!=80 for r in circle):return
    conditions=[('ut_one',v) for v in ('complete','std','streams','streams20')]+[('ut_guide','streams')]
    jobs_for(MODES,SEEDS,conditions,'short',1800)
    ref={(int(r['seed']),r['scene'],r['variant']):r for r in table(DENS/'results_1800.csv') if r['mode']=='full_nominal'}
    checks=[]
    for m in MODES:
        for seed in SEEDS:
            d=DIR/'terminal_runs/short'/m/str(seed)/'raw'
            vals={v:stats(d/('ut_one__'+v),180)['Time_mean'] for v in ('complete','std','streams','streams20')}
            f=d/'ut_guide__streams'
            ids={p['id'] for p in table(f/'individuals.csv') if p['arrived']=='1' and float(p['added'])>50 and float(p['end'])<180}
            dist=sum(float(r['moving_distance']) for r in table(f/'walking.csv') if r['id'] in ids)
            time=sum(.1*(int(r['frames'])-int(r['actual_slow'])) for r in table(f/'transfer.csv') if r['id'] in ids)
            reduction=float(ref[seed,'ut_guide','streams']['moving_speed'])-dist/time
            c=vals['complete']-vals['std'];s=vals['streams20']-vals['streams']
            checks.append(dict(mode=m,seed=seed,complete_effect=c,streams_effect=s,speed_reduction=reduction,passed=c<0 and s<0 and reduction>=.02))
    csv_out(DIR/'terminal_gates.csv',checks)
    winners=[m for m in MODES if all(r['passed'] for r in checks if r['mode']==m)]
    if winners:
        conditions=[(s,v) for s in CASES for v in (CASES['ut_one'] if s=='circle' else CASES[s])]
        jobs_for(winners,SEEDS,conditions,'full',None)


if __name__=='__main__':main()
