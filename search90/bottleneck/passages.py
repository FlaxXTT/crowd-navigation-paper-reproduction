"""Replay the selected program and record which side of the central pillar qualifying people cross."""
import json
import os
from pathlib import Path
import subprocess
import sys
from statistics import mean,median
DIR=Path(__file__).resolve().parent
sys.path.insert(0,str(DIR.parent))
from trial import ROOT,HERE,batch,save,sha,table,csv_out
from cohorts import BASE,SEEDS


def build():
    d=DIR/'passage_build';d.mkdir(exist_ok=True)
    base=HERE/'deep/doors_friction/manifest.json'
    cmd=json.loads(base.read_text())['cmd']
    src=ROOT/cmd[-5];code=src.read_text(encoding='utf8')
    def change(anchor,value):
        nonlocal code
        if code.count(anchor)!=1:raise ValueError(anchor)
        code=code.replace(anchor,value)
    change('std::ofstream damping_audit;', '''std::ofstream damping_audit,cross_log,location_log;
struct Dwell {int bend=0,arm=0,bend_slow=0,arm_slow=0;};
std::vector<Dwell> dwell;''')
    change('    setup_planner(scene.world);','    dwell.resize(scene.requests.size());\n    setup_planner(scene.world);')
    change('    out.individuals<<a.id',r'''    const auto& l=dwell.at(a.id);
    location_log<<a.id<<','<<l.bend<<','<<l.arm<<','<<l.bend_slow<<','<<l.arm_slow<<'\n';
    out.individuals<<a.id''')
    change('            double distance=norm(q-a.p);',r'''            auto& l=dwell.at(a.id);
            const Vec mid=(q+a.p)*.5;
            const bool slow=norm2(a.v)<.25;
            if(mid.x>=32.){++l.bend;l.bend_slow+=slow;}else{++l.arm;l.arm_slow+=slow;}
            if((a.p.y<10.)!=(q.y<10.)){
                const double frac=(10.-a.p.y)/(q.y-a.p.y);
                cross_log<<t+dt*frac<<','<<a.id<<','<<a.p.x+(q.x-a.p.x)*frac<<','<<(q.y>a.p.y?1:-1)<<'\n';
            }
            double distance=norm(q-a.p);''')
    change('Output out(folder);',r'''cross_log.open(folder/"cross.csv");location_log.open(folder/"dwell.csv");
        cross_log<<std::setprecision(15)<<"t,id,x,sign\n";location_log<<"id,bend,arm,bend_slow,arm_slow\n";
        Output out(folder);''')
    sim=d/'sim.cpp';sim.write_text(code,encoding='utf8');exe=d/'sim.exe'
    cmd[-5]=os.path.relpath(sim,ROOT);cmd[-1]=os.path.relpath(exe,ROOT);cmd.insert(5,'-I'+os.path.relpath(src.parent,ROOT))
    rec=d/'manifest.json';inputs=dict(command=cmd,source=sha(sim),parent=sha(base))
    if not rec.exists():
        subprocess.run(cmd,check=True,cwd=ROOT)
        save(rec,dict(inputs=inputs,binary=sha(exe)))
    elif json.loads(rec.read_text())!=dict(inputs=inputs,binary=sha(exe)):raise ValueError('Stale probe')
    return exe


def main():
    jobs=[];exe=build()
    for seed in SEEDS:
        for v in ('std','std20'):
            d=DIR/'passage_runs'/str(seed)/v;d.parent.mkdir(parents=True,exist_ok=True)
            jobs.append((exe,BASE/str(seed)/'inputs/scenes/ut_two.scene',v,d,None))
    batch(jobs,4)
    groups=[];details=[];verified=[]
    for _,_,v,d,_ in jobs:
        seed=int(d.parent.name);old=BASE/str(seed)/'raw'/('ut_two__'+v)
        for f in ('events','trace','individuals','frames','damping'):
            if sha(old/(f+'.csv'))!=sha(d/(f+'.csv')):raise ValueError(f'Replay changed {d/f}')
            verified.append(dict(seed=seed,variant=v,file=f,sha256=sha(d/(f+'.csv'))))
        individual=table(d/'individuals.csv')
        people={int(a['id']):a for a in individual}
        dwell={int(x['id']):x for x in table(d/'dwell.csv')}
        crossings={}
        for r in table(d/'cross.csv'):
            idx=int(r['id']);x=float(r['x'])
            if not (32-1e-6<=x<=35.5+1e-6 or 36.5-1e-6<=x<=40+1e-6):
                raise ValueError(f'Geometric crossing in solid: {x}')
            crossings.setdefault(idx,[]).append((float(r['t']),x))
        subset=[]
        for idx,a in people.items():
            end,added=float(a['end']),float(a['added'])
            if a['arrived']!='1' or added<=50 or end>=300:continue
            l=dwell[idx];c=crossings[idx]
            slow=float(a['slow'])
            if abs(.1*(int(l['bend_slow'])+int(l['arm_slow']))-slow)>1e-5:raise ValueError(idx)
            if abs(.1*(int(l['bend'])+int(l['arm']))-(end-added))>1e-5:raise ValueError(idx)
            subset.append(dict(seed=seed,variant=v,id=idx,added=added,end=end,time=end-added,slow=slow,
                bend_time=.1*int(l['bend']),bend_slow=.1*int(l['bend_slow']),arm_slow=.1*int(l['arm_slow']),
                first_cross=c[0][0],last_cross=c[-1][0],last_x=c[-1][1],outer=int(c[-1][1]>36.5),crossings=len(c)))
        details.extend(subset)
        for label,group in [('all',subset),('time_lt120',[a for a in subset if a['time']<120-1e-9]),
                            ('time_ge120',[a for a in subset if a['time']>=120-1e-9]),
                            ('time_ge180',[a for a in subset if a['time']>=180-1e-9])]:
            if group:groups.append(dict(seed=seed,variant=v,group=label,N=len(group),outer=sum(a['outer'] for a in group),
                recross=sum(a['crossings']>1 for a in group),mean_bend_slow=mean(a['bend_slow'] for a in group),
                mean_arm_slow=mean(a['arm_slow'] for a in group),before_cross=median(a['last_cross']-a['added'] for a in group),
                after_cross=median(a['end']-a['last_cross'] for a in group)))
    csv_out(DIR/'passage_groups.csv',groups);csv_out(DIR/'passage_people.csv',details);csv_out(DIR/'passage_verified.csv',verified)


if __name__=='__main__':main()
