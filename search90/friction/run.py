import argparse
import hashlib
import json
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
CONTACT=ROOT/'search90/contact_search'
VARS=('std','std20','streams','streams20')

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def once(s,x,y):
    assert s.count(x)==1,x
    return s.replace(x,y)

def build():
    b=HERE/'build';b.mkdir(exist_ok=True)
    pinned=json.loads((CONTACT/'history/build.json').read_text())[0]
    local=CONTACT/'build/feb13/local.cpp'
    assert sha(local)==pinned['source_sha'] and sha(CONTACT/'history/feb13_vector2D.h')==pinned['header_sha']
    s=(ROOT/'experiment/sim.cpp').read_text()
    s=once(s,'struct Variant {','#include "search90/friction/tangent.hpp"\nstd::ofstream damping_audit;\nstruct Variant {')
    s=once(s,'        measure(12,[&]{for(int i=0;i<n;++i) {','''        measure(12,[&]{
          std::vector<Vec> prediction(n);
          for(int i=0;i<n;++i)if(!agents[i].fixed){
            const auto& a=agents[i];const auto& z=step[i];
            prediction[i]=a.v+((z.next-a.v)/0.25+z.force/80.0)*dt;
          }
          const auto links=friction::collect(agents,step,dt);
          const auto audit=friction::solve(prediction,links);
          double vmax=0.;for(auto v:prediction)vmax=std::max(vmax,norm(v));
          damping_audit<<end<<','<<vmax<<','<<audit.contacts<<','<<audit.iterations<<','<<audit.residual<<','<<audit.before<<','<<audit.after<<'\\n';
          if(vmax>8)throw std::runtime_error("8 m/s velocity guard");
          for(int i=0;i<n;++i) {''')
    s=once(s,'            a.v=a.v+((z.next-a.v)/0.25+z.force/80.0)*dt;','            a.v=prediction[i];')
    s=once(s,'Output out(folder);','Output out(folder); damping_audit.open(folder/"damping.csv"); damping_audit<<std::setprecision(14)<<"t,max_speed,contacts,iterations,residual,energy_before,energy_after\\n";')
    source=HERE/'sim.cpp';source.write_text(s,encoding='ascii')
    fixture=b/'fixture.exe'
    subprocess.run(['g++','-std=c++17','-O2','-Iexperiment',str((HERE/'fixture.cpp').relative_to(ROOT)),'-o',str(fixture.relative_to(ROOT))],cwd=ROOT,check=True)
    (b/'fixture.txt').write_text(subprocess.check_output([str(fixture)],text=True))
    exe=b/'sim.exe';manifest=b/'build.json'
    files=[source,HERE/'tangent.hpp',ROOT/'experiment/model.hpp',CONTACT/'history/feb13_vector2D.h',local,CONTACT/'build/planning.o']
    command=['g++','-std=c++17','-O3','-DNDEBUG','-I.','-Iexperiment','-Iexperiment/vendor',
             str(source.relative_to(ROOT)),str(local.relative_to(ROOT)),str((CONTACT/'build/planning.o').relative_to(ROOT)),'-o',str(exe.relative_to(ROOT))]
    meta=dict(files={str(f.relative_to(ROOT)):sha(f) for f in files},command=command)
    if not (manifest.exists() and exe.exists() and json.loads(manifest.read_text())==dict(**meta,binary=sha(exe))):
        subprocess.run(command,check=True,cwd=ROOT)
        manifest.write_text(json.dumps(dict(**meta,binary=sha(exe)),indent=2))
    return exe

def run_one(job):
    sec,scene,variant,model,exe=job
    scene_dir=(CONTACT/'inputs/20201203/scenes') if scene.startswith('ut_') else (ROOT/'search90/study/k5000_video2_aligned/20201203/inputs/scenes')
    inp=scene_dir/(scene+'.scene');dest=HERE/'raw'/str(sec)/model/(scene+'__'+variant)
    args=[str(exe.relative_to(ROOT)),str(inp.relative_to(ROOT)),variant,str(dest.relative_to(ROOT)),str(10*sec)]
    expected=dict(binary=sha(exe),scene=sha(inp),command=args)
    if (dest/'run.json').exists():
        m=json.loads((dest/'run.json').read_text());assert all(m[k]==v for k,v in expected.items())
        assert all(sha(dest/n)==h for n,h in m['outputs'].items());return
    result=subprocess.run(args,cwd=ROOT,text=True,capture_output=True)
    rec=dict(**expected,exit=result.returncode,stderr=result.stderr,outputs={x.name:sha(x) for x in dest.glob('*.csv')})
    if not result.returncode and model=='control' and scene.startswith('ut_'):
        reference=CONTACT/'raw/20201203/3000/feb13'/scene/variant
        for name in ('frames','trace','events'):
            assert (reference/(name+'.csv')).read_bytes().startswith((dest/(name+'.csv')).read_bytes())
    (dest/'run.json').write_text(json.dumps(rec,indent=2))
    print(sec,scene,variant,model,rec['exit'],flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('seconds',type=int,choices=[180,300]);args=p.parse_args()
    exe=build();jobs=[]
    for m,e in [('implicit',exe),('control',CONTACT/'build/feb13/sim.exe')]:
        for scene in ('ut_one','ut_two'):
            for v in VARS:jobs.append((args.seconds,scene,v,m,e))
        if args.seconds==180:
            for v in ('ca','std','std05'):jobs.append((180,'circle',v,m,e))
    with ThreadPoolExecutor(5) as pool:list(pool.map(run_one,jobs))
