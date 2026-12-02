"""Instrument the first 120 s without changing motion; verify exact reference prefixes."""
import collections
import csv
import hashlib
import json
import subprocess
from concurrent.futures import ThreadPoolExecutor
from check import HERE, ROOT, PANELS, save

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def build(model):
    d=HERE/'build'/model;d.mkdir(parents=True,exist_ok=True)
    planner=(ROOT/'experiment/planning.cpp').read_text()
    planner+='''
std::vector<int> anchored_sequence(const Route& r, double height) {
    if(r.points.empty()) return {};
    auto p=r.points;
    auto anchor=[height](Vec q){return Vec{2., q.y>height/2?.8*height:.2*height};};
    p.insert(p.begin(),anchor(p.front()));
    p.push_back(anchor(p.back()));
    return path_cuts(p);
}
'''
    sim=(ROOT/'experiment/sim.cpp').read_text().replace('struct Variant {','std::vector<int> anchored_sequence(const Route&,double);\nstd::ofstream paths, temporal;\nstruct Variant {')
    a='if(a.route.points.size()>1) a.dir=unit(a.route.points[1]-a.p);'
    sim=sim.replace(a,a+'''
                double h=0;for(Vec q:world.rings.front())h=std::max(h,q.y);
                auto sequence=anchored_sequence(a.route,h);
                paths<<a.id<<','<<t<<','<<direction(scene,a.id)<<','<<a.p.x<<','<<a.p.y<<','<<a.route.points.empty()<<',';
                for(int cut:sequence) paths<<cut<<' ';
                paths<<'\\n';
''')
    marker='if(!corridor || tick+1==1200 || tick+1==3000)'
    sim=sim.replace(marker,'''if((tick+1)%10==0 && !arrived) temporal<<end<<','<<a.id<<','<<a.p.x<<','<<a.p.y<<','<<direction(scene,a.id)<<'\\n';
            '''+marker)
    sim=sim.replace('Output out(folder);','''Output out(folder);
        paths.open(folder/"initial.csv"); paths<<"id,t,dir,x,y,failed,cuts\\n";
        temporal.open(folder/"temporal.csv"); temporal<<std::setprecision(10)<<"t,id,x,y,dir\\n";
''')
    (d/'sim.cpp').write_text(sim,encoding='ascii');(d/'planning.cpp').write_text(planner,encoding='ascii')
    local=ROOT/('experiment/local.cpp' if model=='frozen' else 'search90/local_motion/build/raw_angle/local.cpp')
    exe=d/'sim.exe'
    manifest=d/'build.json'
    filehashes={p.relative_to(ROOT).as_posix():sha(p) for p in (d/'sim.cpp',d/'planning.cpp',local,ROOT/'experiment/model.hpp')}
    if not (exe.is_file() and manifest.is_file() and json.loads(manifest.read_text())==dict(files=filehashes,binary=sha(exe))):
        cmd=['g++','-std=c++17','-O3','-DNDEBUG','-Iexperiment','-Iexperiment/vendor',str((d/'sim.cpp').relative_to(ROOT)),str((d/'planning.cpp').relative_to(ROOT)),str(local.relative_to(ROOT)),'-o',str(exe.relative_to(ROOT))]
        subprocess.run(cmd,check=True,cwd=ROOT)
        manifest.write_text(json.dumps(dict(files=filehashes,binary=sha(exe)),indent=2))
    return exe

def execute(job):
    model,exe,scene,v,scenes,orig=job
    dest=HERE/'replay'/model/(scene+'__'+v)
    if not (dest/'temporal.csv').exists():
        subprocess.run([str(exe),str((scenes/(scene+'.scene')).relative_to(ROOT)),v,str(dest.relative_to(ROOT)),'1200'],check=True,cwd=ROOT)
    for name in ('frames','trace','events'):
        prefix=(dest/(name+'.csv')).read_bytes()
        assert (orig/(scene+'__'+v)/(name+'.csv')).read_bytes().startswith(prefix),(model,scene,v,name)
    with (dest/'initial.csv').open() as f:
        rows=list(csv.DictReader(f))
    stats=[]
    for direct in sorted({r['dir'] for r in rows}):
        relevant=[r for r in rows if r['dir']==direct and r['failed']=='0']
        counts=collections.Counter(r['cuts'].strip() for r in relevant)
        stats.append(dict(model=model,scene=scene,variant=v,direction=direct,n=len(relevant),
                          failed=sum(r['failed']=='1' and r['dir']==direct for r in rows),
                          classes=len(counts),top_count=max(counts.values()),top_share=max(counts.values())/len(relevant),top_sequence=counts.most_common(1)[0][0]))
    return stats

def main():
    jobs=[]
    for model in ['frozen','raw_video_aligned']:
        exe=build(model)
        d=ROOT/'search90/study/raw_video_aligned/20201203'
        scenes,orig=(ROOT/'experiment/scenes',ROOT/'runs/blind/raw') if model=='frozen' else (d/'inputs/scenes',d/'raw')
        for scene,v in PANELS:
            jobs.append((model,exe,scene,v,scenes,orig))
    with ThreadPoolExecutor(max_workers=3) as pool:
        datasets=list(pool.map(execute,jobs))
    save('initial_routes.csv',[r for d in datasets for r in d])
    (HERE/'replay_verified.json').write_text(json.dumps([dict(model=m,scene=s,variant=v,outputs=['frames','trace','events']) for m,_,s,v,_,_ in jobs],indent=2))

if __name__=='__main__':main()
