"""Verify the 2019 angle transplant against the original header on live candidates."""
import csv
import io
import json
import math
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from run import BUILD, EXP, F, RAW, once, sha, transform

D = F/'angle_audit'
D.mkdir(exist_ok=True)
LEGACY = Path('route_audit/open_local/build/upstream/include')
REFERENCE = Path('route_audit/open_local/build/score2019.exe')
ARMS = ('std','std20','streams','streams20')

def compile_probe():
    source,_=transform('raw_angle')
    source=once(source,'#include "model.hpp"','''#include "model.hpp"
#include <tools/vector2D.h>
#include <iostream>
namespace {
struct Counts {
    long long person_frames=0, central_half=0, central_full=0, central_both=0;
    long long central_pref=0, central_old=0, candidates=0, nonfinite=0, mismatch=0, skipped_with_contact=0;
    ~Counts(){
        std::cout<<"frames,central_half_invalid,central_full_invalid,both_invalid,full_pref_invalid,full_old_invalid,all_candidates,invalid_candidates,author_angle_mismatches,both_invalid_with_contact\\n";
        std::cout<<person_frames<<','<<central_half<<','<<central_full<<','<<central_both<<','<<central_pref<<','<<central_old<<','<<candidates<<','<<nonfinite<<','<<mismatch<<','<<skipped_with_contact<<'\\n';
    }
} audit;
}''')
    source=once(source,'    const auto& samples=angles();','''    const auto& samples=angles();
    bool half_bad=false;
    if(!target)++audit.person_frames;''')
    source=once(source,'            if(!std::isfinite(lower)', '''            if(!target){
                const Vector2D q(velocity.x,velocity.y),preferred(adjusted.x,adjusted.y),old(a.v.x,a.v.y);
                float p=angle(q,preferred),v=angle(q,old),pa=raw_angle(velocity,adjusted),va=raw_angle(velocity,a.v);
                auto equal=[](float x,float y){return x==y || (std::isnan(x)&&std::isnan(y));};
                audit.mismatch+=!(equal(p,pa)&&equal(v,va));
                bool bad=!std::isfinite(lower);
                ++audit.candidates;audit.nonfinite+=bad;
                if(j==0){
                    if(fraction==.5){half_bad=bad;audit.central_half+=bad;}
                    else {
                        audit.central_full+=bad;audit.central_both+=bad&&half_bad;
                        audit.central_pref+=!std::isfinite(p);audit.central_old+=!std::isfinite(v);
                        audit.skipped_with_contact+=bad&&half_bad&&touching;
                    }
                }
            }
            if(!std::isfinite(lower)''')
    (D/'probe.cpp').write_text(source,encoding='utf-8')
    prefix=['g++','-std=c++17','-O3','-DNDEBUG','-Iexperiment','-I'+str(LEGACY)]
    common=[BUILD/'sim.o',BUILD/'planning.o']
    cmd=[*prefix,D/'probe.cpp',*common,'-o',D/'probe.exe']
    subprocess.run(list(map(str,cmd)),check=True)
    original,_=transform('raw_angle')
    guard=once(original,'return std::acos(lengths==0?0.0f:float((ux*vx+uy*vy)/lengths));',
        'return std::acos(std::clamp(lengths==0?0.0f:float((ux*vx+uy*vy)/lengths),-1.0f,1.0f));')
    (D/'guard.cpp').write_text(guard,encoding='utf-8')
    cmd2=[*prefix,D/'guard.cpp',*common,'-o',D/'guard.exe']
    subprocess.run(list(map(str,cmd2)),check=True)
    return [list(map(str,cmd)),list(map(str,cmd2))]

def execute(arg):
    which,arm=arg
    dest=D/which/arm
    cmd=[D/(which+'.exe'),EXP/'scenes/ut_one.scene',arm,dest,'3000']
    metadata=dest/'audit.json'
    if metadata.exists():
        return json.loads(metadata.read_text())
    p=subprocess.run(list(map(str,cmd)),check=True,text=True,capture_output=True)
    result=dict(arm=arm,mode=which,command=list(map(str,cmd)),binary_sha256=sha(cmd[0]))
    if which=='probe':
        fields=next(csv.DictReader(io.StringIO(p.stdout)))
        result.update({k:int(v) for k,v in fields.items()})
        assert result['author_angle_mismatches']==0 and result['all_candidates']==30*result['frames']
        baseline=RAW/'3000/raw_angle/ut_one'/arm
        for f in ('individuals.csv','trace.csv','frames.csv','events.csv'):
            assert sha(dest/f)==sha(baseline/f),(arm,f)
    with (dest/'individuals.csv').open() as fd:
        eligible=[float(r['end'])-float(r['added']) for r in csv.DictReader(fd) if r['arrived']=='1' and float(r['added'])>50 and float(r['end'])<300 and r['support']=='0']
    result['eligible']=len(eligible)
    result['time']=sum(eligible)/len(eligible)
    metadata.write_text(json.dumps(result,indent=2))
    return result

def native(name,reference,old,candidates,neighbors=None):
    neighbors=neighbors or []
    lines=[[0,0,*old,*reference,.25,1e6],[len(neighbors)],*neighbors,[0],[len(candidates)]]
    lines.extend([i,*v] for i,v in enumerate(candidates))
    data='\n'.join(' '.join(map(str,row)) for row in lines)+'\n'
    proc=subprocess.run([str(REFERENCE)],text=True,input=data,capture_output=True,check=True)
    return [dict(case=name,vx=candidates[i][0],vy=candidates[i][1],**row) for i,row in enumerate(csv.DictReader(io.StringIO(proc.stdout)))]

def fixtures():
    records=[]
    for degree in (0, 5, 10, 15, 20, 30, 45, 60, 75, 89):
        t=math.radians(degree)
        vect=(math.cos(t),math.sin(t))
        candidates=[(r*math.cos(t+a),r*math.sin(t+a)) for a in (0,math.pi/14,-math.pi/14) for r in (.5,1)]
        for name,old in [('aligned',vect),('rest',(0,0))]:
            records.extend(native(f'empty_{degree}deg_{name}',vect,old,candidates))
    for label,n in [('touching',[[1,.5,0,1,0,.25]]),('separated_equal_speed',[[1,2,0,1,0,.25]]),
                    ('separated_stationary',[[1,2,0,0,0,.25]])]:
        records.extend(native(label,(1,0),(1,0),[(.5,0),(1,0),(0,1)],n))
    with (D/'native_fixtures.csv').open('w',newline='') as fd:
        w=csv.DictWriter(fd,fieldnames=records[0]);w.writeheader();w.writerows(records)
    return records

if __name__=='__main__':
    commands=compile_probe()
    fixtures()
    with ThreadPoolExecutor(4) as pool:
        results=list(pool.map(execute,[(w,a) for w in ('probe','guard') for a in ARMS]))
    (D/'summary.json').write_text(json.dumps(dict(build=commands,legacy_header_sha256=sha(LEGACY/'tools/vector2D.h'),
        native_getcost_sha256=sha(REFERENCE),results=results),indent=2))
