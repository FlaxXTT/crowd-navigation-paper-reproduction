"""Compare actual avoid() sampling to direct original library calls and analytic disk/capsule geometry."""
import csv
import io
import json
import math
from pathlib import Path
import runpy
import subprocess
from run import F,ROOT,BUILD,UP,build,sha,save,csv_out

geo=runpy.run_path('route_audit/open_local/geometry.py')
D=F/'audit'
def probe_build():
    D.mkdir(exist_ok=True)
    shim=(F/'kernel.hpp').read_text()
    shim=shim.replace('struct Filter : VanToll {','inline std::vector<std::array<float,3>> captured;\nstruct Filter : VanToll {')
    shim=shim.replace('float score=VanToll::GetCost(v,a,w);','float score=VanToll::GetCost(v,a,w); captured.push_back({v.x(),v.y(),score});')
    (D/'trace_kernel.hpp').write_text(shim)
    (D/'local.cpp').write_text((BUILD/'local.cpp').read_text().replace('#include "kernel.hpp"','#include "trace_kernel.hpp"'))
    commands=[]
    for mode in ['direct','integration']:
        command=['g++','-std=c++17','-O3','-DNDEBUG','-fno-fast-math','-ffp-contract=off','-Iexperiment','-I'+str(F),str(F/'probe.cpp'),'-o',str(D/(mode+'.exe'))]
        if mode=='integration':command.insert(1,'-DINTEGRATION')
        subprocess.run(command,check=True);commands.append(command)
    return commands

def score(mode,e,fixed):
    a=e['agent']; neighbors=e['nearby_agents'];walls=e['nearby_edges']
    lines=[[*a['p'],*a['v'],*e['adjusted'],a['preferred_speed'],len(neighbors),len(walls),len(fixed)]]
    lines.extend([*n['p'],*n['v']] for n in neighbors)
    lines.extend([*n['a'],*n['b']] for n in walls)
    lines+=fixed
    data='\n'.join(' '.join(map(str,r)) for r in lines)+'\n'
    p=subprocess.run([str(D/(mode+'.exe'))],text=True,capture_output=True,input=data,check=True)
    return list(csv.DictReader(io.StringIO(p.stdout)))

def synthetic(p,v,neighbors=None,walls=None,adjusted=(1,0),nominal=1):
    return dict(agent=dict(p=p,v=v,radius=.25,preferred_speed=nominal),adjusted=adjusted,
        nearby_agents=[dict(id=i,p=q,v=u,radius=.25) for i,(q,u) in enumerate(neighbors or [])],
        nearby_edges=[dict(obj=i,a=a,b=b) for i,(a,b) in enumerate(walls or [])])

def main():
    build();cmds=probe_build(); detail=[];summaries=[]
    fixtures={
        'aligned_empty':(synthetic((0,0),(1,0)),[(1,0),(.5,0)]),
        'separated_comoving':(synthetic((0,0),(1,0),[((2,0),(1,0))]),[(1,0)]),
        'tangent_double_root':(synthetic((0,0),(2,0),[((2,.5),(0,0))],adjusted=(2,0),nominal=2),[(2,0)]),
        'wall_interior_normal':(synthetic((0,2),(0,-1),walls=[((-1,0),(1,0))],adjusted=(0,-1)),[(0,-1)]),
        'wall_centerline_misses':(synthetic((-.5,.45),(1,-.2),walls=[((0,0),(1,0))]),[(1,-.2)]),
        'wall_shifted_hit_outside':(synthetic((-2,.45),(1,-.2),walls=[((0,0),(1,0))]),[(1,-.2)]),
        'adjusted_speed_half_nominal':(synthetic((0,0),(1,0),adjusted=(.5,0),nominal=1),[]),
    }
    for tick in [54,84,104,232]:
        e=json.loads(Path(f'route_audit/replay/event_{tick}.json').read_text())
        fixtures['replay_'+str(tick)]=(e,[])
    for key,(e,fixed) in fixtures.items():
        direct=score('direct',e,fixed)
        actual=score('integration',e,fixed) if not fixed else None
        if actual is not None:assert actual==direct,key
        max_diff=0.
        for r in direct:
            vx,vy=float(r['vx']),float(r['vy'])
            ttc=float(r['ttc'])
            frozen=geo['contacts'](e,complex(vx,vy))
            exact=min(frozen.values(),default=math.inf)
            cap=min(5.,exact*math.hypot(vx,vy))
            max_diff=max(max_diff,abs(cap-float(r['distance'])))
            nominal=e['agent']['preferred_speed']
            detail.append(dict(case=key,**r,analytic_ttc=exact,analytic_distance=cap,
                error_distance=float(r['distance'])-cap,nominal_speed_penalty=abs(math.hypot(vx,vy)-nominal)/nominal))
        summaries.append(dict(case=key,n=len(direct),integration_verified=actual is not None,nonfinite=sum(not math.isfinite(float(r['cost'])) for r in direct),
            winner=[int(r['index']) for r in direct if int(r['selected'])],max_clipped_distance_delta=max_diff))
    csv_out(F/'candidate_checks.csv',detail)
    save(F/'checks.json',dict(commands=cmds,tests=summaries,inputs={str(t):sha(Path(f'route_audit/replay/event_{t}.json')) for t in [54,84,104,232]}))

if __name__=='__main__':main()
