"""Collect counterfactual straight-line and accepted-path evidence for the two observed cycles."""
import csv
import json
import os
from pathlib import Path
import subprocess
import sys

DIR=Path(__file__).resolve().parent
sys.path.insert(0,str(DIR.parent))
from trial import HERE,ROOT,execute,save,sha,table

DENSITY=HERE/'density_speed'
BASE=HERE/'study/doors_friction_video3_aligned/20201203/inputs/scenes/circle.scene'
MODELS={'visible_nominal':(22,3000),'visible_neighbors':(43,1800)}

HELPER=r'''
void write_route_check(std::ostream& log,const World& world,Vec start,Vec goal,const Strategy& g,
                       const Strategy& target,const Route& accepted) {
    const int from=locate(start),to=locate(goal);
    const bool clear=from>=0 && to>=0 && !trace(start,from,goal,to).empty();
    const auto cuts=crossings(start,goal);
    const auto decisions=strategy(int(world.rings.size()),cuts);
    const bool legal=allowed(cuts,g,target);
    const bool compatible=consistent(decisions,g)&&consistent(decisions,target);
    const bool same_class=cuts==path_cuts(accepted.points);
    double distance=0;
    for(size_t j=1;j<accepted.points.size();++j)distance+=norm(accepted.points[j]-accepted.points[j-1]);
    log<<','<<clear<<','<<legal<<','<<compatible<<','<<same_class<<','<<norm(goal-start)
       <<','<<distance<<','<<cuts.size()<<','<<accepted.points.size();
    for(const auto& p:accepted.points)log<<' '<<p.x<<':'<<p.y;
    log<<'\n';
}
'''


def change(src,needle,replacement):
    if src.count(needle)!=1:raise ValueError(needle)
    return src.replace(needle,replacement)


def main():
    for mode,(who,ticks) in MODELS.items():
        origin=DENSITY/'build'/mode
        receipt=origin/('build.json')
        cmd=json.loads(receipt.read_text())['inputs']['command'][:]
        sim,plan=(ROOT/cmd[i] for i in (-5,-4))
        d=DIR/mode;d.mkdir(exist_ok=True,parents=True)
        s=sim.read_text(encoding='utf8');p=plan.read_text(encoding='utf8')
        s=change(s,'std::ofstream damping_audit, speed_audit;',
                 'std::ofstream damping_audit, speed_audit, orbit_log, route_log;\nvoid write_route_check(std::ostream&,const World&,Vec,Vec,const Strategy&,const Strategy&,const Route&);')
        a='a.route=std::move(candidate);a.last_plan=t;'
        s=change(s,a,f'''if(a.id=={who}){{
                route_log<<t<<','<<agents.size()<<','<<layer<<','<<a.p.x<<','<<a.p.y;
                write_route_check(route_log,world,a.p,a.goal,scene.guide,s,candidate);
            }}
            '''+a)
        a='auto& counts=transfer.at(a.id);'
        s=change(s,'            '+a,f'''            if(a.id=={who}){{
                orbit_log<<t<<','<<agents.size()<<','<<a.p.x<<','<<a.p.y<<','<<a.goal.x<<','<<a.goal.y
                         <<','<<z.att.x<<','<<z.att.y<<','<<z.pref.x<<','<<z.pref.y<<','<<z.next.x<<','<<z.next.y
                         <<','<<a.v.x<<','<<a.v.y<<'\\n';
            }}
            '''+a)
        a='walking_csv.open(folder/"walking.csv");'
        s=change(s,a,a+r'''
        orbit_log.open(folder/"orbit.csv");route_log.open(folder/"routes.csv");
        orbit_log<<std::setprecision(14)<<"t,n,x,y,gx,gy,ax,ay,px,py,nx,ny,vx,vy\n";
        route_log<<std::setprecision(14)<<"t,n,layer,x,y,clear,legal,compatible,same_class,chord,planned,ncuts,points\n";''')
        p='#include <ostream>\n'+p+HELPER
        sp,pp,exe=d/'sim.cpp',d/'planning.cpp',d/'probe.exe'
        sp.write_text(s,encoding='utf8');pp.write_text(p,encoding='utf8')
        cmd[-5],cmd[-4],cmd[-1]=[os.path.relpath(q,ROOT) for q in (sp,pp,exe)]
        manifest=d/'build.json'
        inputs=dict(command=cmd,sources=[sha(sp),sha(pp)],parent=sha(receipt))
        if not manifest.exists():
            subprocess.run(cmd,cwd=ROOT,check=True)
            save(manifest,dict(inputs=inputs,exe=sha(exe)))
        elif json.loads(manifest.read_text())!=dict(inputs=inputs,exe=sha(exe)):raise ValueError(mode)
        execute((exe,BASE,'complete',d/'raw',None))
        reference=DENSITY/'runs'/str(ticks)/mode/'20201203/raw/circle__complete'
        verified=[]
        for name in ('events','trace','individuals','frames','damping','transfer','walking'):
            if sha(d/'raw'/(name+'.csv'))!=sha(reference/(name+'.csv')):raise ValueError(f'Replay mismatch: {name}')
            verified.append(name)
        save(d/'verification.json',dict(reference=str(reference.relative_to(ROOT)),identical=verified))


if __name__=='__main__':main()
