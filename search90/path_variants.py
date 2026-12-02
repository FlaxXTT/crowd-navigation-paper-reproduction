import argparse
import os
import subprocess
from trial import ROOT,HERE,sha,save

HELPER='''
bool same_remaining_channel(Vec p,Vec attraction,const Route& old,const Route& proposed){
    std::vector<Vec> suffix{p,attraction};double station=0;
    for(size_t i=1;i<old.points.size();++i){
        station+=norm(old.points[i]-old.points[i-1]);
        if(station>old.att+1e-11)suffix.push_back(old.points[i]);
    }
    return path_cuts(suffix)==path_cuts(proposed.points);
}
'''


def create(model,mode):
    d=HERE/'deep'/(model+'_'+mode);d.mkdir(exist_ok=True,parents=True)
    simdir=HERE/'friction_range/build/k60000' if model.startswith('k60000_') else ROOT/'experiment'
    local=HERE/'historical_kernel/build/local.cpp' if model.endswith('historical_kernel') else HERE/'deep/feb13-k5000-cost-radius/local.cpp'
    plan=(ROOT/'optimization_review/src/planning.cpp' if mode in ('joint','jointkeep','jointtimer') else ROOT/'experiment/planning.cpp').read_text(encoding='utf8')
    sim=(simdir/'sim.cpp').read_text(encoding='utf8')
    if mode!='joint':
        anchor='a.route=std::move(candidate);a.last_plan=t;'
        assert sim.count(anchor)==1
        sim='bool same_remaining_channel(struct Vec,struct Vec,const struct Route&,const struct Route&);\n'+sim
        # Reconstruct the attraction point at the stored station; z.att belongs to the current frame.
        sim=sim.replace('auto alternate=[&](Agent& a,const Strategy& s,const char* layer)', 'auto alternate=[&](Agent& a,Vec att,const Strategy& s,const char* layer)')
        sim=sim.replace('alternate(a,z.sa,"A")','alternate(a,z.att,z.sa,"A")').replace('alternate(a,sc,"C")','alternate(a,z.att,sc,"C")')
        if mode.endswith('keep'):
            repl='if(same_remaining_channel(a.p,att,a.route,candidate)) return false;\n            '+anchor
        else:
            repl='const bool changed=!same_remaining_channel(a.p,att,a.route,candidate);\n            a.route=std::move(candidate);if(changed)a.last_plan=t;'
        sim=sim.replace(anchor,repl);plan+=HELPER
    sp=d/'sim.cpp';pp=d/'planning.cpp'
    sp.write_text(sim,encoding='utf8');pp.write_text(plan,encoding='utf8')
    cmd=['g++','-std=c++17','-O3','-DNDEBUG','-I.','-Iexperiment','-Iexperiment/vendor','-fno-fast-math','-ffp-contract=off',
         '-I'+os.path.relpath(simdir,ROOT),'-I'+os.path.relpath(HERE/'historical_kernel',ROOT),
         os.path.relpath(sp,ROOT),os.path.relpath(pp,ROOT),os.path.relpath(local,ROOT),'-o',os.path.relpath(d/'sim.exe',ROOT)]
    subprocess.run(cmd,cwd=ROOT,check=True);save(d/'manifest.json',dict(command=cmd,sim=sha(sp),planner=sha(pp),local=sha(local),exe=sha(d/'sim.exe')))


if __name__=='__main__':
    from concurrent.futures import ThreadPoolExecutor
    p=argparse.ArgumentParser();p.add_argument('model');p.add_argument('modes',nargs='+');a=p.parse_args()
    with ThreadPoolExecutor(2) as pool:list(pool.map(lambda m:create(a.model,m),a.modes))
