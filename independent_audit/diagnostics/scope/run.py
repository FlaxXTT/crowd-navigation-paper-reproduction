"""Replay frozen motion and vary only S_A's object set in the inactive adjustment layer."""
import argparse
import csv
import hashlib
import json
import os
from pathlib import Path
import statistics
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]


def replace_once(text, old, new):
    if text.count(old) != 1:
        raise ValueError(f'Frozen source anchor count changed: {old[:50]}')
    return text.replace(old,new)


def instrument(source):
    source = '#include <cstdlib>\n'+source
    source = replace_once(source,'    Totals totals;', '''    Totals totals;
    const bool obstacles_only = std::getenv("AUDIT_OBSTACLES_ONLY") != nullptr;
    long long conflicts[4]{}, accepted[4]{}, speeds[3]{};''')
    anchor='            z.sa=velocity_strategy(world,agents,i,z.nearby,z.adj,z.tau,true);'
    source=replace_once(source,anchor,anchor.replace('z.tau,true','z.tau,!obstacles_only || config.flow'))
    anchor='            if(config.check_c && !consistent(sc,z.sa)'
    source=replace_once(source,anchor,'''            int kind=0;
            for(size_t id=0;id<std::min(sc.size(),z.sa.size());++id)
                if(sc[id]*z.sa[id]<0) kind |= id<world.rings.size()?1:2;
            ++conflicts[kind];
            const double previous_plan_time=a.last_plan;
'''+anchor)
    anchor='                z.next=constrained.found?constrained.v:Vec{};\n            }'
    source=replace_once(source,anchor,anchor+'''
            if(a.last_plan!=previous_plan_time) ++accepted[kind];
            const double ratio=norm(z.next)/a.speed;
            ++speeds[std::abs(ratio-.5)<1e-8?0:std::abs(ratio-1)<1e-8?1:2];''')
    anchor='    for(const auto& a:agents) log_agent'
    source=replace_once(source,anchor,'''    for(long long n:conflicts)std::cout<<n<<' ';
    for(long long n:accepted)std::cout<<n<<' ';
    for(long long n:speeds)std::cout<<n<<' ';
    std::cout<<'\\n';
'''+anchor)
    return source


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def rows(path):
    with path.open(newline='') as file:
        return list(csv.DictReader(file))


def execute(dest):
    subprocess.run([sys.executable,'-B','tools/freeze.py','verify'],cwd=ROOT,check=True)
    dest.mkdir(parents=True,exist_ok=False)
    conditions=[('std','std',False),('std20','std20',False),('std20_obstacles','std20',True)]
    counts_names=['conflict_'+k for k in ('none','obstacles','agents','both')]
    counts_names+=['accepted_'+k for k in ('none','obstacles','agents','both')]
    counts_names+=['selected_half','selected_full','selected_other']
    summary=[]
    with tempfile.TemporaryDirectory(dir=HERE) as name:
        work=Path(name)
        file=work/'instrumented.cpp'
        file.write_text(instrument((ROOT/'experiment/sim.cpp').read_text(encoding='utf-8')),encoding='utf-8')
        exe=work/('replay.exe' if os.name=='nt' else 'replay')
        command=[os.environ.get('CXX','g++'),'-std=c++17','-O3','-DNDEBUG','-Iexperiment',
                 '-Iexperiment/vendor',os.path.relpath(file,ROOT),'experiment/planning.cpp',
                 'experiment/local.cpp','-o',os.path.relpath(exe,ROOT)]
        subprocess.run(command,cwd=ROOT,check=True)
        for key,variant,override in conditions:
            env=os.environ.copy()
            env.pop('AUDIT_OBSTACLES_ONLY',None)
            if override: env['AUDIT_OBSTACLES_ONLY']='1'
            output=dest/key
            proc=subprocess.run([str(exe),'experiment/scenes/ut_one.scene',variant,os.path.relpath(output,ROOT)],
                                cwd=ROOT,env=env,check=True,capture_output=True,text=True)
            counts=dict(zip(counts_names,map(int,proc.stdout.split()),strict=True))
            hashes={f:sha(output/f) for f in ('individuals.csv','events.csv','trace.csv','frames.csv')}
            if not override:
                sealed=ROOT/'runs/blind/raw'/('ut_one__'+variant)
                assert all(h==sha(sealed/f) for f,h in hashes.items()),'Motion replay differed'
            people=rows(output/'individuals.csv')
            eligible=[r for r in people if r['arrived']=='1' and float(r['added'])>50 and float(r['end'])<300]
            events=rows(output/'events.csv')
            assert sum(counts['accepted_'+k] for k in ('none','agents','obstacles','both'))==sum(
                r['kind']=='path_change' and r['layer']=='C' for r in events)
            frames=rows(output/'frames.csv')
            person_frames=sum(int(r['n']) for r in frames)+int(frames[-1]['arrived'])
            assert sum(counts[k] for k in counts_names[:4])==person_frames==sum(counts[k] for k in counts_names[-3:])
            summary.append(dict(condition=key,eligible=len(eligible),arrived=sum(int(r['arrived']) for r in people),
                                mean_time=statistics.mean(float(r['end'])-float(r['added']) for r in eligible),
                                mean_dist=statistics.mean(float(r['dist']) for r in eligible),
                                person_frames=person_frames,**counts,motion_sha256=hashes))
    (dest/'summary.json').write_text(json.dumps(summary,indent=2),encoding='utf-8')
    for r in summary:
        print({k:v for k,v in r.items() if k!='motion_sha256'})


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out',type=Path,default=HERE/'results')
    execute(parser.parse_args().out.resolve())
