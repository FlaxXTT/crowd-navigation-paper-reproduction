"""Run the registered wall-response discovery checks, without regenerating any scene."""
import argparse
import csv
import difflib
import hashlib
import json
import math
import os
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import statistics
import subprocess

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
F=HERE.relative_to(ROOT);D=F/'build'
BASE=Path('search90/study/doors_friction_video3_aligned')
SEEDS=(20201203,71001)
ARMS=('std','std20','streams','streams20')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):
    with p.open() as f:return list(csv.DictReader(f))
def write(p,rows):
    with p.open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=rows[0]);w.writeheader();w.writerows(rows)
def once(s,x,y):
    if s.count(x)!=1:raise ValueError(x)
    return s.replace(x,y)
def spec(seed):
    assert seed in SEEDS
    return BASE/str(seed)/'inputs/scenes/ut_two.scene'
def stats(d,ticks):
    frames=read(d/'frames.csv');t=ticks*.1
    frame=next(r for r in frames if abs(float(r['t'])-t)<1e-5)
    left=next(r for r in frames if abs(float(r['t'])-(t-60))<1e-5)
    rows=[r for r in read(d/'individuals.csv') if r['arrived']=='1' and r['support']=='0' and float(r['end'])<t and float(r['added'])>50]
    af=sum(int(r['n']) for r in frames if float(r['t'])<=t)+int(frame['arrived'])
    return dict(guards=int(frame['wall_guard']),guard_per_1000_frames=1000*int(frame['wall_guard'])/af,
       eligible=len(rows),mean_time=statistics.mean(float(r['end'])-float(r['added']) for r in rows) if rows else None,
       slow=statistics.mean(float(r['slow']) for r in rows) if rows else None,
       arrivals=int(frame['arrived']),last60=int(frame['arrived'])-int(left['arrived']),remaining=int(frame['n']))
def archived():
    rows=[]
    for seed in SEEDS:
        for folder in sorted((BASE/str(seed)/'raw').glob('ut_two__*')):
            if not (folder/'receipt.json').exists():raise RuntimeError(folder)
            arm=folder.name.split('__')[1]
            for ticks in (1800,3000):rows.append(dict(seed=seed,ticks=ticks,arm=arm,**stats(folder,ticks)))
    write(F/'archived.csv',rows)
def build():
    D.mkdir(parents=True,exist_ok=True)
    base=json.loads(Path('search90/deep/doors_friction/manifest.json').read_text())
    cmd=base['cmd'].copy()
    old=next(Path(p) for p in cmd if p.endswith('sim.cpp'))
    assert sha(old)==base['sim']
    sim=old.read_text()
    sim=once(sim,'std::ofstream damping_audit;','''#include "slide.hpp"
#include <cstdlib>
std::ofstream damping_audit,wall_audit;
bool enable_slide=false;''')
    sim=once(sim,'    const auto& world=scene.world;', '''    const auto& world=scene.world;
    const wall_slide::FreeSpace free_space(world);''')
    sim=once(sim,'        const int n=int(agents.size());','''        int triggers=0,grazes=0,retained=0,corner=0,multi=0,limits=0,outside=0,after_outside=0;
        double tangent_chord=0,walked=0,discarded=0;
        const int n=int(agents.size());''')
    sim=once(sim,'                q=a.p;a.v={};++totals.wall_guard;',
        '''                const auto response=wall_slide::respond(world,a.p,a.v,dt);
                ++triggers;grazes+=response.impacts==0;retained+=norm2(response.v)>1.e-14;
                corner+=response.corners>0;multi+=response.impacts>1;limits+=response.limit;
                tangent_chord+=norm(response.p-a.p);walked+=response.walked;discarded+=norm(q-a.p);
                after_outside+=!free_space.permits(world,response.p);
                if(enable_slide){q=response.p;a.v=response.v;}
                else {q=a.p;a.v={};}
                ++totals.wall_guard;''')
    sim=once(sim,'            double distance=norm(q-a.p);','''            outside+=!free_space.permits(world,q);
            double distance=norm(q-a.p);''')
    sim=once(sim,'        final_tick=tick+1;','''        wall_audit<<end<<','<<triggers<<','<<grazes<<','<<retained<<','<<corner<<','<<multi<<','<<limits<<','<<outside<<','<<after_outside<<','<<tangent_chord<<','<<walked<<','<<discarded<<'\\n';
        final_tick=tick+1;''')
    sim=once(sim,'        Output out(folder);','''        const char* mode=std::getenv("WALL_RESPONSE_MODE");
        if(!mode || (std::string(mode)!="zero" && std::string(mode)!="slide"))throw std::runtime_error("set WALL_RESPONSE_MODE to zero or slide");
        enable_slide=std::string(mode)=="slide";
        wall_audit.open(folder/"wall_response.csv");
        wall_audit<<std::setprecision(14)<<"t,triggers,grazes,retain_velocity,corner_frames,multi_hit_frames,limit_freezes,solid_center_frames,solid_response_centers,recovered_chord,clipped_path,proposed_length\\n";
        Output out(folder);''')
    sim_path=D/'sim.cpp';sim_path.write_text(sim,encoding='utf8')
    (F/'against_locked.diff').write_text(''.join(difflib.unified_diff(old.read_text().splitlines(True),sim.splitlines(True),'locked/sim.cpp','wall_response/sim.cpp')),encoding='utf8')
    cmd=[str(sim_path) if p==str(old) else p for p in cmd]
    cmd[1:1]=['-I'+str(F),'-I'+str(old.parent)]
    binary=D/'sim.exe';cmd[-1]=str(binary)
    provenance=dict(command=cmd,official_sim=sha(old),original_executable=base['binary'],generated_sim=sha(sim_path),slide=sha(F/'slide.hpp'))
    receipt=D/'build.json'
    if not receipt.exists() or json.loads(receipt.read_text())['inputs']!=provenance:
        subprocess.run(cmd,check=True)
        receipt.write_text(json.dumps(dict(inputs=provenance,exe=sha(binary)),indent=2))
    fixture=D/'fixtures.exe'
    subprocess.run(['g++','-std=c++17','-O3','-fno-fast-math','-ffp-contract=off','-Iexperiment',str(F/'fixtures.cpp'),'-o',str(fixture)],check=True)
    (F/'fixture_results.csv').write_bytes(subprocess.check_output([str(fixture)]))
    return binary
def run(job):
    exe,seed,arm,mode,ticks=job
    out=F/'runs'/str(seed)/str(ticks)/mode/arm
    receipt=out/'receipt.json';scene=spec(seed)
    if receipt.exists():
        old=json.loads(receipt.read_text())
        assert old['binary']==sha(exe) and old['scene']==sha(scene) and all(sha(out/f)==h for f,h in old['outputs'].items())
        return
    cmd=[str(exe),str(scene),arm,str(out),str(ticks)]
    subprocess.run(cmd,env={**os.environ,'WALL_RESPONSE_MODE':mode},check=True)
    hashes={f.name:sha(f) for f in out.glob('*.csv')}
    if mode=='zero':
        ref=BASE/str(seed)/'raw'/('ut_two__'+arm)
        if ticks==3000:
            for f in ('frames.csv','events.csv','trace.csv','individuals.csv','damping.csv'):
                assert hashes[f]==sha(ref/f),(seed,arm,f)
        else:
            for f in ('frames.csv','events.csv','trace.csv','damping.csv'):
                assert (ref/f).read_bytes().startswith((out/f).read_bytes()),(seed,arm,f)
    receipt.write_text(json.dumps(dict(command=cmd,mode=mode,binary=sha(exe),scene=sha(scene),outputs=hashes),indent=2))
def collect():
    records=[]
    for r in sorted((F/'runs').glob('*/*/*/*/receipt.json')):
        seed,ticks,mode,arm=r.parent.parts[-4:]
        audit=read(r.parent/'wall_response.csv')
        a={k:sum(float(row[k]) for row in audit) for k in audit[0] if k not in ('t','triggers')}
        records.append(dict(seed=int(seed),ticks=int(ticks),mode=mode,arm=arm,**stats(r.parent,int(ticks)),**a))
    write(F/'results.csv',records)
    return records
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--ticks',type=int,choices=[1800,3000],default=1800)
    p.add_argument('--arms',nargs='+',choices=ARMS,default=ARMS);p.add_argument('--baseline-only',action='store_true')
    p.add_argument('--build-only',action='store_true');p.add_argument('--jobs',type=int,default=3);args=p.parse_args()
    archived()
    if not args.baseline_only:
        exe=build()
        if not args.build_only:
            jobs=[(exe,s,a,m,args.ticks) for s in SEEDS for a in args.arms for m in ('zero','slide')]
            with ThreadPoolExecutor(args.jobs) as pool:list(pool.map(run,jobs))
            collect()
