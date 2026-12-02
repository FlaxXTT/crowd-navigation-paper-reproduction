"""Build and run single-factor discoveries against frozen+abs from the workspace root."""
import argparse
import csv
import difflib
import hashlib
import json
import math
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
import statistics
import subprocess

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
F = HERE.relative_to(ROOT)
EXP = Path('experiment')
BUILD = F / 'build'
RAW = F / 'raw'
ALL = ('control', 'people_only', 'raw_angle', 'ignore_zero', 'raw_disc', 'stream_fov')
ARMS = ('std', 'std20', 'streams', 'streams20')


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def once(s, old, new):
    if s.count(old) != 1:
        raise ValueError(old)
    return s.replace(old, new)


def transform(name):
    src = (EXP / 'local.cpp').read_text()
    base = once(src, 'direction_cost+fraction-1', 'direction_cost+std::abs(fraction-1)')
    s = base
    if name == 'people_only':
        s = once(s, '''    for(const Edge& e:n.edges){
        obstacles.emplace_back(a.p,e);touching|=obstacles.back().touching;
    }
''', '')
    elif name == 'ignore_zero':
        s = once(s, 'obstacles.emplace_back(a.p,e);touching|=obstacles.back().touching;',
                 'obstacles.emplace_back(a.p,e);if(obstacles.back().touching)obstacles.pop_back();')
        s = once(s, 'touching|=gap<=eps;', 'if(gap<=eps)continue;')
    elif name == 'raw_angle':
        s = once(s, '    const bool old_heading=', '''    auto raw_angle=[](Vec u,Vec v){
        float ux=u.x,uy=u.y,vx=v.x,vy=v.y;
        const double lengths=std::sqrt(ux*ux+uy*uy)*std::sqrt(vx*vx+vy*vy);
        return std::acos(lengths==0?0.0f:float((ux*vx+uy*vy)/lengths));
    };
    const bool old_heading=''')
        start = s.index('        // The two angular penalties')
        stop = s.index('        const Vec ray', start)
        s = s[:start] + s[stop:]
        s = once(s, '''            const double lower=direction_cost+std::abs(fraction-1);
            if(lower>=best-eps)continue;
''', '')
        s = once(s, '            const Vec velocity=ray*speed;', '''            const Vec velocity=ray*speed;
            const double lower=raw_angle(velocity,adjusted)+raw_angle(velocity,a.v)+std::abs(fraction-1);
            if(!std::isfinite(lower) || lower>=best-eps)continue;''')
    elif name == 'raw_disc':
        s = once(s, 'struct DiscNeighbor {Vec relative,velocity;double gap;};', '''struct DiscNeighbor {Vec relative,velocity;double gap;};
float author_disc_time(Vec d,double gap,Vec v,Vec other){
    float vx=float(v.x)-float(other.x),vy=float(v.y)-float(other.y);
    float a=vx*vx+vy*vy,b=-2*(float(d.x)*vx+float(d.y)*vy),c=float(gap);
    if(c<=0)return 0;
    float disc=b*b-4*a*c;
    if(disc<0)return std::numeric_limits<float>::max();
    float t1=std::numeric_limits<float>::max(),t2=t1;
    if(disc==0)t1=-b/2*a;
    else{
        float mid=-b/(2*a),off=std::sqrt(disc)/(2*a);
        t1=mid+off;t2=mid-off;
    }
    if(t1<0)t1=std::numeric_limits<float>::max();
    if(t2<0)t2=std::numeric_limits<float>::max();
    return std::min(t1,t2);
}''')
        s = once(s, '''Vec d=agents[j].p-a.p;
        double gap=norm2(d)-diameter*diameter;touching|=gap<=eps;''',
                 '''float dx=float(agents[j].p.x)-float(a.p.x),dy=float(agents[j].p.y)-float(a.p.y);
        Vec d{dx,dy};float gap=dx*dx+dy*dy-float(diameter*diameter);touching|=gap<=0;''')
        s = once(s, 'disk_time(b.relative,b.gap,rel,norm2(rel))','author_disc_time(b.relative,b.gap,velocity,b.velocity)')
    elif name == 'stream_fov':
        s = once(s, '''if(n.agents.empty() || norm2(preferred)<eps*eps)return preferred;
    const Agent& a=agents[i];const Vec d=heading(a);''', '''if(norm2(preferred)<eps*eps)return preferred;
    const Agent& a=agents[i];const Vec d=norm2(a.v)>eps*eps?a.v:heading(a);''')
        s = once(s, '''    for(int j:n.agents){
        Vec displacement=agents[j].p-a.p;''', '''    NeighborSearch query{agents,i,a.p,d,{},0,{}};
    if(!people.nodes.empty())query.visit(0);
    for(int index=0;index<query.size;++index){
        int j=query.top[index].second;
        Vec displacement=agents[j].p-a.p;''')
    elif name != 'control':
        raise ValueError(name)
    return s, ''.join(difflib.unified_diff(base.splitlines(True), s.splitlines(True), 'frozen_abs/local.cpp', name+'/local.cpp'))


def execute(cmd):
    subprocess.run(list(map(str, cmd)), check=True)
    return list(map(str, cmd))


def build():
    receipt = json.loads(Path('freeze/blind.json').read_text())['files']
    for p in [EXP / f for f in ('sim.cpp','planning.cpp','local.cpp','model.hpp')]:
        assert sha(p)==receipt[p.as_posix()]
    BUILD.mkdir(exist_ok=True)
    commands = []
    flags = ['g++','-std=c++17','-O3','-DNDEBUG','-Iexperiment/vendor','-Iexperiment']
    objects = []
    for stem in ('sim','planning'):
        obj=BUILD / (stem+'.o')
        commands.append(execute([*flags, '-c',EXP/(stem+'.cpp'),'-o',obj]))
        objects.append(obj)
    def compile_one(name):
        path=BUILD/name
        path.mkdir(exist_ok=True)
        src,diff=transform(name)
        (path/'local.cpp').write_text(src,encoding='utf-8')
        (path/'against_abs.diff').write_text(diff,encoding='utf-8')
        return execute([*flags,path/'local.cpp',*objects,'-o',path/'sim.exe'])
    with ThreadPoolExecutor(3) as pool:
        commands.extend(pool.map(compile_one, ALL))
    (F/'build.json').write_text(json.dumps(dict(commands=commands,compiler=subprocess.check_output(['g++','--version'],text=True).splitlines()[0]),indent=2))


def run(job):
    name,scene,arm,ticks=job
    dest=RAW/str(ticks)/name/scene/arm
    cmd=[BUILD/name/'sim.exe', EXP/'scenes'/(scene+'.scene'),arm,dest,str(ticks)]
    if not (dest/'run.json').exists():
        execute(cmd)
        (dest/'run.json').write_text(json.dumps(dict(command=list(map(str,cmd)),binary=sha(cmd[0]),scene=sha(cmd[1]),seed=20201203),indent=2))
    return '/'.join(map(str,job))


def summarize():
    results=[]
    for path in sorted(RAW.glob('*/*/*/*/run.json')):
        ticks,name,scene,arm=path.relative_to(RAW).parts[:4]
        rows=list(csv.DictReader((path.parent/'individuals.csv').open()))
        arrived=[r for r in rows if r['arrived']=='1' and r['support']=='0']
        eligible=[r for r in arrived if float(r['added'])>50 and float(r['end'])<int(ticks)/10]
        mean=lambda xs: statistics.mean(xs) if xs else math.nan
        results.append(dict(ticks=ticks,name=name,scene=scene,arm=arm,arrivals=len(arrived),eligible=len(eligible),
                            time=mean([float(r['end'])-float(r['added']) for r in eligible]),
                            distance=mean([float(r['dist']) for r in eligible]), slow=mean([float(r['slow']) for r in eligible]),
                            speed=mean([float(r['dist'])/(float(r['end'])-float(r['added'])) for r in eligible])))
    with (F/'results.csv').open('w',newline='') as fd:
        w=csv.DictWriter(fd,fieldnames=results[0]);w.writeheader();w.writerows(results)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--build',action='store_true')
    parser.add_argument('--names',nargs='+',default=ALL,choices=ALL)
    parser.add_argument('--arms',nargs='+',default=ARMS)
    parser.add_argument('--scenes',nargs='+',default=['ut_one'])
    parser.add_argument('--ticks',type=int,default=1800)
    parser.add_argument('--jobs',type=int,default=5)
    args=parser.parse_args()
    if args.build: build()
    with ThreadPoolExecutor(args.jobs) as pool:
        pending=[pool.submit(run,(n,s,a,args.ticks)) for n in args.names for s in args.scenes for a in args.arms]
        for done in as_completed(pending): print(done.result(),flush=True)
    summarize()
