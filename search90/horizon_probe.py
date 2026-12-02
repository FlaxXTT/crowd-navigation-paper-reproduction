import os
import subprocess
from trial import ROOT,HERE,sha,save


def build(mode):
    simdir=HERE/'friction_range/build/k60000'
    hist=HERE/'historical_kernel'
    local=(hist/'build/local.cpp').read_text(encoding='utf8')
    sim=(simdir/'sim.cpp').read_text(encoding='utf8')
    original='auto inspect=[&](const Edge& e){tau=std::min(tau,Capsule(a.p,e).hit(preferred,speed2));};'
    assert local.count(original)==1
    if mode in ('wall','point'):
        radius='.25f' if mode=='wall' else '0.f'
        repl='''native13::VanToll geom;
    auto inspect=[&](const Edge& e){
        float t=geom.ComputeTimeToCollision_LineSegment(Vector2D(a.p.x,a.p.y),Vector2D(preferred.x,preferred.y),RADIUS,
                    LineSegment2D(Vector2D(e.a.x,e.a.y),Vector2D(e.b.x,e.b.y)));
        if(t>=0 && t<tau)tau=t;
    };'''.replace('RADIUS',radius)
        local=local.replace(original,repl)
    elif mode=='attract':local=local.replace(original,'return tau;\n    '+original)
    elif mode=='scope':
        anchor='z.sa=velocity_strategy(world,agents,i,z.nearby,z.adj,z.tau,true);'
        assert sim.count(anchor)==2
        sim=sim.replace(anchor,'z.sa=velocity_strategy(world,agents,i,z.nearby,z.adj,z.tau,config.flow);')
    else:raise ValueError(mode)
    dest=HERE/'deep'/('horizon_'+mode);dest.mkdir(exist_ok=True,parents=True)
    lp,sp=dest/'local.cpp',dest/'sim.cpp'
    lp.write_text(local,encoding='utf8');sp.write_text(sim,encoding='utf8')
    cmd=['g++','-std=c++17','-O3','-DNDEBUG','-fno-fast-math','-ffp-contract=off',
         '-I.','-Iexperiment','-Iexperiment/vendor','-I'+os.path.relpath(hist,ROOT),'-I'+os.path.relpath(simdir,ROOT),
         os.path.relpath(sp,ROOT),'experiment/planning.cpp',os.path.relpath(lp,ROOT),'-o',os.path.relpath(dest/'sim.exe',ROOT)]
    subprocess.run(cmd,cwd=ROOT,check=True)
    save(dest/'manifest.json',dict(sim=sha(sp),local=sha(lp),exe=sha(dest/'sim.exe'),command=cmd))


if __name__=='__main__':
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(2) as pool:list(pool.map(build,['wall','point','attract','scope']))
