"""Contact-only transforms can be applied to any source with frozen local motion landmarks."""
import argparse
import csv
import difflib
import hashlib
import json
import math
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import runpy
import statistics
import subprocess

P=Path(__file__).resolve().parent
ROOT=P.parents[1]
HOME_DIR=P.relative_to(ROOT)
B=HOME_DIR/'build'
RAW=HOME_DIR/'raw'
NAMES=['control','k5000','slip','separating','snapshot']
SCENES=['ut_one','ut_two']
ARMS=['std','std20','streams','streams20']

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def once(s,old,new):
    if s.count(old)!=1: raise ValueError(old)
    return s.replace(old,new)

def transform(s,model):
    if model=='k5000':
        return once(s,'constexpr double stiffness=2000;','constexpr double stiffness=5000;')
    if model=='slip':
        s=once(s,'force=force+normal*(stiffness*(diameter-dist));','''const Vec t{-normal.y,normal.x};
        const double slip=dot(agents[j].v-a.v,t);
        force=force+(normal*stiffness+t*(240000.0*slip))*(diameter-dist);''')
        s=once(s,'for(auto c:current)force=force+c.normal*(stiffness*c.penetration);',
               '''for(auto c:current){
        const Vec t{-c.normal.y,c.normal.x};
        force=force+(c.normal*stiffness-t*(240000.0*dot(a.v,t)))*c.penetration;
    }''')
        return s
    if model=='separating':
        s=once(s,'double gap=norm2(d)-diameter*diameter;touching|=gap<=eps;',
                 'double gap=norm2(d)-diameter*diameter;')
        return once(s,'Vec rel=velocity-b.velocity;',
                    '''Vec rel=velocity-b.velocity;
                    if(b.gap<=eps && dot(b.relative,rel)<0)continue;''')
    if model=='snapshot':
        return once(s,'Vec rel=velocity-b.velocity;','Vec rel=velocity;')
    if model!='control':raise ValueError(model)
    return s

def write_csv(file,rows):
    with file.open('w',newline='',encoding='utf8') as out:
        w=csv.DictWriter(out,fieldnames=list(rows[0]))
        w.writeheader();w.writerows(rows)

def build():
    base=(Path('search90/local_motion/build/raw_angle/local.cpp')).read_text()
    assert sha(Path('search90/local_motion/build/raw_angle/local.cpp'))==json.loads(Path('search90/local_motion/verification.json').read_text())['primary_source_hash']
    B.mkdir(parents=True,exist_ok=True)
    code=Path('experiment/sim.cpp').read_text()
    code=once(code,'            Vec q=a.p+a.v*dt;', '''            if(norm2(a.v)>64 || !std::isfinite(norm2(a.v))){
                std::cerr<<"speed_audit tick="<<tick<<" id="<<a.id<<" v="<<norm(a.v)<<std::endl;
                throw std::runtime_error("8 m/s contact integration bound");
            }
            Vec q=a.p+a.v*dt;''')
    if (B/'commands.json').exists() and all((B/n/'sim.exe').exists() for n in NAMES):
        if (B/'sim.cpp').read_text()!=code or any((B/n/'local.cpp').read_text()!=transform(base,n) for n in NAMES):
            raise RuntimeError('Source definition changed since archived build. Use a new output directory.')
        return
    (B/'sim.cpp').write_text(code,encoding='utf8')
    flags=['g++','-std=c++17','-O3','-DNDEBUG','-Iexperiment','-Iexperiment/vendor']
    objs=[]
    commands=[]
    for p in [B/'sim.cpp',Path('experiment/planning.cpp')]:
        obj=B/(p.stem+'.o')
        cmd=[*flags,'-c',str(p),'-o',str(obj)]
        subprocess.run(cmd,check=True)
        objs.append(str(obj));commands.append(cmd)
    def one(n):
        d=B/n;d.mkdir(exist_ok=True)
        s=transform(base,n)
        path=d/'local.cpp';path.write_text(s,encoding='utf8')
        (d/'against_control.diff').write_text(''.join(difflib.unified_diff(base.splitlines(True),s.splitlines(True),'control/local.cpp',n+'/local.cpp')),encoding='utf8')
        cmd=[*flags,str(path),*objs,'-o',str(d/'sim.exe')]
        subprocess.run(cmd,check=True)
        return cmd
    with ThreadPoolExecutor(3) as pool: commands.extend(pool.map(one,NAMES))
    (B/'commands.json').write_text(json.dumps(commands,indent=2))

def read(path):
    with path.open() as fd: return list(csv.DictReader(fd))

def execute(spec):
    name,scene,arm,ticks,seed=spec
    dest=RAW/str(seed)/str(ticks)/name/scene/arm
    scenario=HOME_DIR/'inputs'/str(seed)/'scenes'/(scene+'.scene')
    binary=B/name/'sim.exe'
    cmd=[str(binary),str(scenario),arm,str(dest),str(ticks)]
    rec=dest/'run.json'
    if rec.exists():
        previous=json.loads(rec.read_text())
        assert previous['scene_sha']==sha(scenario) and previous['binary_sha']==sha(binary)
        assert previous['source_sha']==sha(B/name/'local.cpp')
        return
    res=subprocess.run(cmd,text=True,capture_output=True)
    receipt=dict(seed=seed,ticks=ticks,model=name,scene=scene,arm=arm,source_sha=sha(B/name/'local.cpp'),scene_sha=sha(scenario),
        binary_sha=sha(binary),command=cmd,exit=res.returncode,stderr=res.stderr)
    if res.returncode and ('speed_audit' not in res.stderr or name!='slip'):raise RuntimeError(receipt)
    rec.write_text(json.dumps(receipt,indent=2))

def aggregate():
    rows=[]
    for f in sorted(RAW.glob('*/*/*/*/*/run.json')):
        rec=json.loads(f.read_text())
        if rec['exit']:
            rows.append(dict(seed=rec['seed'],ticks=rec['ticks'],model=rec['model'],scene=rec['scene'],arm=rec['arm'],exit=rec['exit'],
                N='',time='',slow='',last60='',last30='',last60_speed='',remaining='',arrived=''))
            continue
        rows0=read(f.parent/'individuals.csv')
        total_t=rec['ticks']/10
        done=[r for r in rows0 if r['support']=='0' and r['arrived']=='1']
        elig=[r for r in done if float(r['added'])>50 and float(r['end'])<total_t]
        frames=read(f.parent/'frames.csv')
        left=next(r for r in frames if abs(float(r['t'])-(total_t-60))<1e-5)
        tail=[r for r in frames if float(r['t'])>total_t-60]
        newly_arrived=int(tail[-1]['arrived'])-int(left['arrived'])
        person_frames=sum(int(r['n']) for r in tail)+newly_arrived
        avg_velocity=(float(tail[-1]['total_dist'])-float(left['total_dist']))/(person_frames*.1)
        avg=lambda v:statistics.mean(v) if v else math.nan
        rows.append(dict(seed=rec['seed'],ticks=rec['ticks'],model=rec['model'],scene=rec['scene'],arm=rec['arm'],exit=0,
            N=len(elig),time=avg([float(r['end'])-float(r['added']) for r in elig]),slow=avg([float(r['slow']) for r in elig]),
            last60=sum(float(r['end'])>total_t-60 for r in done),last30=sum(float(r['end'])>total_t-30 for r in done),
            last60_speed=avg_velocity,remaining=int(frames[-1]['n']),arrived=len(done)))
    write_csv(HOME_DIR/'results.csv',rows)
    return rows

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--build',action='store_true')
    p.add_argument('--names',choices=NAMES,nargs='+',default=NAMES)
    p.add_argument('--ticks',type=int,default=1800)
    p.add_argument('--jobs',type=int,default=5)
    p.add_argument('--seed',type=int,choices=[20201203,71001],default=20201203)
    a=p.parse_args()
    if a.build: build()
    for scene in SCENES:
        mod=runpy.run_path('search90/inputs/uturn_inputs.py')
        path=mod['write'](a.seed,scene,HOME_DIR/'inputs'/str(a.seed))
    specs=[(m,s,k,a.ticks,a.seed) for m in a.names for s in SCENES for k in ARMS]
    with ThreadPoolExecutor(a.jobs) as pool:list(pool.map(execute,specs))
    aggregate()
