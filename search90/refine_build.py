"""Cross geometry correction, a single contact law and a single local kernel, shared by all cases."""
import argparse
import os
from trial import ROOT,HERE,save,sha
import subprocess


def create(label,contact,local,keep):
    dir=HERE/'deep'/label;dir.mkdir(parents=True,exist_ok=True)
    source=HERE/'friction_range/build'/contact
    sim=(source/'sim.cpp').read_text(encoding='utf8')
    if local=='historical_kernel':lp=HERE/'historical_kernel/build/local.cpp'
    elif local=='feb13':lp=HERE/'contact_search/build/feb13/local.cpp'
    else:lp=HERE/'deep'/local/'local.cpp'
    plan=(HERE/'deep/doors_friction/planning.cpp').read_text(encoding='utf8')
    if keep!='none':
        helper=(HERE/'deep/k60000_historical_kernel_keep/planning.cpp').read_text(encoding='utf8').split('bool same_remaining_channel(')[1]
        plan+='\n'+ 'bool same_remaining_channel('+helper
        sim='bool same_remaining_channel(struct Vec,struct Vec,const struct Route&,const struct Route&);\n'+sim
        sim=sim.replace('auto alternate=[&](Agent& a,const Strategy& s,const char* layer)', 'auto alternate=[&](Agent& a,Vec att,const Strategy& s,const char* layer)')
        sim=sim.replace('alternate(a,z.sa,"A")','alternate(a,z.att,z.sa,"A")').replace('alternate(a,sc,"C")','alternate(a,z.att,sc,"C")')
        anchor='a.route=std::move(candidate);a.last_plan=t;'
        assert sim.count(anchor)==1
        sim=sim.replace(anchor,'if(same_remaining_channel(a.p,att,a.route,candidate)) return '+('true' if keep=='accept' else 'false')+';\n            '+anchor)
    sp=dir/'sim.cpp';pp=dir/'planning.cpp'
    for p,s in [(sp,sim),(pp,plan)]:
        if p.exists() and p.read_text(encoding='utf8')!=s:raise ValueError(f'Change label: {p}')
        p.write_text(s,encoding='utf8')
    exe=dir/'sim.exe'
    cmd=['g++','-std=c++17','-O3','-DNDEBUG','-fno-fast-math','-ffp-contract=off','-I.','-Iexperiment',
         '-Iexperiment/vendor','-I'+os.path.relpath(source,ROOT),'-I'+os.path.relpath(HERE/'historical_kernel',ROOT),
         os.path.relpath(sp,ROOT),os.path.relpath(pp,ROOT),os.path.relpath(lp,ROOT),'-o',os.path.relpath(exe,ROOT)]
    subprocess.run(cmd,cwd=ROOT,check=True)
    save(dir/'manifest.json',dict(command=cmd,inputs={p.relative_to(ROOT).as_posix():sha(p) for p in
         [sp,pp,lp,source/'tangent.hpp',HERE/'door_graph.inc']},binary=sha(exe),contact=contact,local=local,keep=keep))


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('label');p.add_argument('contact');p.add_argument('local')
    p.add_argument('keep',choices=['accept','reject','none']);a=p.parse_args();create(a.label,a.contact,a.local,a.keep)
