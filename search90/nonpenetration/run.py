import argparse
import csv
import hashlib
import json
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
CONTACT=ROOT/'search90/contact_search'
ARMS=['std','std20']
SCENES=['ut_one','ut_two']

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def rep(s,a,b):
    assert s.count(a)==1,a
    return s.replace(a,b)

def build(refined=False):
    b=HERE/('build_refined' if refined else 'build');b.mkdir(exist_ok=True)
    header=HERE/'project.hpp'
    if refined:
        updated=rep(header.read_text(),'iteration<128','iteration<4096')
        header=b/'project.hpp';header.write_text(updated,encoding='ascii')
    pinned=json.loads((CONTACT/'history/build.json').read_text())[0]
    local=CONTACT/'build/feb13/local.cpp'
    assert sha(local)==pinned['source_sha'] and sha(CONTACT/'history/feb13_vector2D.h')==pinned['header_sha']
    src=(ROOT/'experiment/sim.cpp').read_text()
    src=rep(src,'struct Variant {','#include "project.hpp"\nstd::ofstream physics;\nstruct Variant {')
    a=src.index('        measure(12,[&]{')
    bstop=src.index('        bool demo_done=',a)
    block=src[a:bstop]
    block=rep(block,'measure(12,[&]{for(int i=0;i<n;++i) {','''measure(12,[&]{
          std::vector<Vec> qtrial(n), vtrial(n);
          for(int i=0;i<n;++i){
            auto& a=agents[i]; auto& z=step[i];qtrial[i]=a.p;
            if(a.fixed) continue;
            Vec v=a.v+((z.next-a.v)/0.25+z.force/80.0)*dt;
            Vec q=a.p+v*dt;
            if(!ENABLE_HARD && std::any_of(z.nearby.edges.begin(),z.nearby.edges.end(),[&](const Edge& edge){return crosses(a.p,q,edge);})) {
                q=a.p;v={};++totals.wall_guard;
            }
            qtrial[i]=q;vtrial[i]=v;
          }
          std::vector<Vec> corrected=qtrial;
          auto phys=hard::project(agents,world,corrected,ENABLE_HARD);
          physics<<end<<','<<phys.speed<<','<<phys.pair_depth<<','<<phys.wall_depth<<','<<phys.wall_cross<<','<<phys.corrections<<','<<phys.sweeps<<'\\n';
          if(!std::isfinite(phys.speed)||phys.speed>8 || (ENABLE_HARD&&(phys.pair_depth>2e-5 || phys.wall_depth>2e-5 || phys.wall_cross))){
            physics.flush();throw std::runtime_error("swept contact or speed limit");
          }
          for(int i=0;i<n;++i){''')
    a0=block.index('            a.v=a.v+')
    b0=block.index('            a.dir=',a0)
    block=block[:a0]+'''            Vec q=corrected[i];a.v=vtrial[i];
            if(q.x!=qtrial[i].x || q.y!=qtrial[i].y) a.v=a.v+(q-qtrial[i])/dt;
'''+block[b0:]
    src=src[:a]+block+src[bstop:]
    src=rep(src,'Output out(folder);','Output out(folder); physics.open(folder/"physics.csv"); physics<<std::setprecision(12)<<"t,max_speed,pair_depth,wall_depth,wall_cross,corrections,sweeps\\n";')
    p=b/'sim.cpp';p.write_text(src,encoding='ascii')
    def compile_one(k):
        exe=b/(k+'.exe')
        flags=['g++','-std=c++17','-O3','-DNDEBUG','-I.','-Iexperiment','-Iexperiment/vendor','-Isearch90/nonpenetration']
        args=[*flags,'-DENABLE_HARD='+('1' if k=='projected' else '0'),str(p.relative_to(ROOT)),str(local.relative_to(ROOT)),str((CONTACT/'build/planning.o').relative_to(ROOT)),'-o',str(exe.relative_to(ROOT))]
        hashes={str(f.relative_to(ROOT)):sha(f) for f in [p,header,local,CONTACT/'history/feb13_vector2D.h',CONTACT/'build/planning.o',ROOT/'experiment/model.hpp']}
        meta=b/(k+'.json');expected=dict(inputs=hashes,command=args)
        if not (meta.exists() and exe.exists() and json.loads(meta.read_text())==dict(**expected,binary=sha(exe))):
            subprocess.run(args,cwd=ROOT,check=True)
            meta.write_text(json.dumps(dict(**expected,binary=sha(exe)),indent=2))
    fixture=b/'fixture.exe'
    fixture_src=HERE/'fixture.cpp'
    if refined:
        f=fixture_src.read_text()
        f=rep(f,'    std::cout<<"6 fixtures passed','''    std::vector<Agent> crowd;std::vector<Vec> q,expected;
    for(int i=0;i<20;++i){
        double x=-.3-.5*i;crowd.push_back(agent(x,0));q.push_back({x+.15,0});expected.push_back({x+.05,0});
    }
    check(crowd,q,expected,wall);
    std::cout<<"7 fixtures passed''')
        fixture_src=b/'fixture.cpp';fixture_src.write_text(f)
    subprocess.run(['g++','-O2','-std=c++17','-Iexperiment',str(fixture_src.relative_to(ROOT)),'-o',str(fixture.relative_to(ROOT))],cwd=ROOT,check=True)
    (b/'fixture.txt').write_text(subprocess.check_output([str(fixture)],text=True))
    with ThreadPoolExecutor(2) as pool:list(pool.map(compile_one,['projected'] if refined else ['control','projected']))

def one(item):
    name,scene,arm,sec=item
    exe=HERE/('build_refined' if name=='projected_refined' else 'build')/(('projected' if name=='projected_refined' else name)+'.exe')
    s=CONTACT/'inputs/20201203/scenes'/(scene+'.scene')
    dest=HERE/'raw'/str(sec)/name/(scene+'__'+arm)
    original=CONTACT/'raw/20201203/3000/feb13'/scene/arm
    cmd=[str(exe.relative_to(ROOT)),str(s.relative_to(ROOT)),arm,str(dest.relative_to(ROOT)),str(sec*10)]
    expected=dict(binary=sha(exe),scene=sha(s),cmd=cmd)
    if (dest/'run.json').exists():
        m=json.loads((dest/'run.json').read_text())
        assert all(m[k]==v for k,v in expected.items()) and all(sha(dest/f)==h for f,h in m['outputs'].items());return
    r=subprocess.run(cmd,cwd=ROOT,text=True,capture_output=True)
    if name=='control' and not r.returncode:
        for file in ('frames.csv','trace.csv','events.csv'):
            assert (original/file).read_bytes().startswith((dest/file).read_bytes()),(scene,arm,file)
    meta=dict(**expected,exit=r.returncode,stderr=r.stderr,outputs={f.name:sha(f) for f in dest.glob('*.csv')})
    (dest/'run.json').write_text(json.dumps(meta,indent=2))
    print(name,scene,arm,sec,r.returncode,r.stderr,flush=True)

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('seconds',type=int,choices=[180,300]);parser.add_argument('--refined',action='store_true');args=parser.parse_args()
    build(args.refined)
    names=['control','projected_refined'] if args.refined else ['control','projected']
    with ThreadPoolExecutor(4) as pool:list(pool.map(one,[(name,s,a,args.seconds) for name in names for s in SCENES for a in ARMS]))
