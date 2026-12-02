"""Instrument a selected candidate using the three exact translation units from its build manifest."""
from pathlib import Path
import hashlib
import json
import subprocess

P=Path(__file__).resolve().parent
ROOT=P.parents[1]
CANDIDATES=('h60a','n60a','hcap','v60a','doors_friction')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def one(s,a,b):
    if s.count(a)!=1:raise ValueError(a)
    return s.replace(a,b)
def build(candidate='h60a',source_only=False):
    if candidate not in CANDIDATES:raise ValueError(candidate)
    D=P/candidate/'build'
    D.mkdir(exist_ok=True,parents=True)
    source_dir=ROOT/'search90/deep'/candidate
    base=json.loads((source_dir/'manifest.json').read_text())
    assert sha(source_dir/'sim.exe')==base['binary']
    if candidate=='doors_friction':
        base['command']=list(base['cmd'])
        original_cpp={Path(arg).name:Path(arg) for arg in base['command'] if arg.endswith('.cpp')}
        contact_header=original_cpp['sim.cpp'].with_name('tangent.hpp')
        contact_manifest=json.loads((ROOT/contact_header.with_name('build.json')).read_text())
        base['inputs']={original_cpp[n].as_posix():base[k] for n,k in
                        [('planning.cpp','source'),('sim.cpp','sim'),('local.cpp','local')]}
        base['inputs']['search90/door_graph.inc']=base['helper']
        base['inputs'][contact_header.as_posix()]=contact_manifest['files'][contact_header.as_posix()]
        base['command'].insert(1,'-I'+str(original_cpp['sim.cpp'].parent))
    for f,h in base['inputs'].items():assert sha(ROOT/f)==h
    files={Path(a).name:ROOT/a for a in base['command'] if a.endswith('.cpp')}
    sim=files['sim.cpp'].read_text()
    planning=files['planning.cpp'].read_text()
    local=files['local.cpp'].read_text()
    model=(ROOT/'experiment/model.hpp').read_text()
    model+='''
int locate_frame_agent(Vec p);
Route plan_located(const World&,Vec,Vec,const Strategy&,const Strategy&,int);
void resize_visibility(const World&,int);
void compute_visibility(const World&,const std::vector<Agent>&,int);
'''
    planning=one(planning,'Entry enter(const World& w,Vec p) {\n    int cell=locate(p);',
                 'Entry enter(const World& w,Vec p,int cell_hint=-2) {\n    int cell=cell_hint==-2?locate(p):cell_hint;')
    signature='Route plan(const World& w,Vec p,Vec goal,const Strategy& guide,const Strategy& target)'
    planning=one(planning,signature+' {','''int locate_frame_agent(Vec p){return locate(p);}
'''+signature+''' {return plan_located(w,p,goal,guide,target,-2);}
Route plan_located(const World& w,Vec p,Vec goal,const Strategy& guide,const Strategy& target,int cell_hint) {''')
    planning=one(planning,'Entry a=enter(w,p),b=enter(w,goal);','Entry a=enter(w,p,cell_hint),b=enter(w,goal);')
    local=one(local,'thread_local Walls walls;', 'thread_local Walls walls;\n'+(P.parent/'performance/visibility.inc').read_text())
    local=one(local,'!walls.visible(p,q))continue;', '!point_visible(me,p,q))continue;')
    local=one(local,'&& walls.visible(p,q))++count;', '&& point_visible(i,p,q))++count;')
    local=one(local,'!walls.visible(a.p,agents[j].p)', '!point_visible(i,a.p,agents[j].p)')
    local+='''
void resize_visibility(const World& w,int n){region_world=&w;frame_regions.resize(n);}
void compute_visibility(const World& w,const std::vector<Agent>& agents,int i){
    walls.prepare(w);frame_regions[i].build(w,agents[i].p);
}
'''
    sim=one(sim,'#include "model.hpp"','#include "model.hpp"\n#include <omp.h>\n#include <cstdlib>')
    sim=one(sim,'    Strategy sf,sa;', '    Strategy sf,sa;int cell=-2;const char* event=nullptr;double move_distance=0;')
    sim=one(sim,'    int final_tick=0;', '''    int final_tick=0;
    omp_set_dynamic(0);
    const char* thread_spec=std::getenv("PERF_WORKERS");
    omp_set_num_threads(thread_spec?std::stoi(thread_spec):4);
    int team_size=0;
    #pragma omp parallel
    {
        #pragma omp single
        team_size=omp_get_num_threads();
    }
    std::ofstream per_frame(out.folder/"performance_frames.csv");
    per_frame<<"tick,n,team,wall_us,stages_us\\n"<<std::setprecision(12);''')
    sim=one(sim,'    Output(const fs::path& folder):individuals', '    fs::path folder;\n    Output(const fs::path& folder):folder(folder),individuals')
    sim=one(sim,'        const double t=tick*dt, end=(tick+1)*dt;',
            '        const auto frame_start=Clock::now();double stage_sum=0;\n        const double t=tick*dt, end=(tick+1)*dt;')
    sim=one(sim,'if(timed) totals.times[stage-1]+=std::chrono::duration<double,std::micro>(Clock::now()-before).count()/n;',
        'if(timed){double us=std::chrono::duration<double,std::micro>(Clock::now()-before).count();totals.times[stage-1]+=us/n;stage_sum+=us;}')
    sim=one(sim,'''            out.events<<t<<','<<a.id<<','<<a.p.x<<','<<a.p.y<<','<<kind<<','<<layer<<'\\n';
        };''','''            step[&a-agents.data()].event=layer;
        };
        auto flush_events=[&]{
            for(int i=0;i<n;++i)if(step[i].event){
                const auto& a=agents[i];
                out.events<<t<<','<<a.id<<','<<a.p.x<<','<<a.p.y<<",path_change,"<<step[i].event<<'\\n';
                step[i].event=nullptr;
            }
        };''')
    sim=one(sim,'Route candidate=plan(world,a.p,a.goal,scene.guide,s);','Route candidate=plan_located(world,a.p,a.goal,scene.guide,s,step[&a-agents.data()].cell);')
    sim=one(sim,'a.route=plan(world,a.p,a.goal,scene.guide,{});a.last_plan=t;',
            'a.route=plan_located(world,a.p,a.goal,scene.guide,{},step[i].cell);a.last_plan=t;')
    sim=one(sim,'        measure(4,','''        measure(2,[&]{for(int i=0;i<n;++i)step[i].cell=locate_frame_agent(agents[i].p);});
        measure(3,[&]{resize_visibility(world,n);
            _Pragma("omp parallel for schedule(static)")
            for(int i=0;i<n;++i)compute_visibility(world,agents,i);
        });
        measure(4,''')
    for stage in (2,4,5,6,7,8,9,10,11):
        marker=f'measure({stage},[&]{{for(int i=0;i<n;++i)'
        sim=one(sim,marker,f'measure({stage},[&]{{\n            _Pragma("omp parallel for schedule(static)")\n            for(int i=0;i<n;++i)')
    for num in (5,8,10):
        start=sim.index('measure('+str(num)+',')
        stop=sim.index('}});',start)
        sim=sim[:stop]+'}flush_events();});'+sim[stop+4:]
    sim=one(sim,'} else ++totals.path_fail;','} else {\n                        _Pragma("omp atomic update")\n                        ++totals.path_fail;\n                    }')
    sim=one(sim,'if(!constrained.found) ++totals.strict_empty;',
        'if(!constrained.found){\n                    _Pragma("omp atomic update")\n                    ++totals.strict_empty;\n                }')
    sim=one(sim,'a.v={};++totals.wall_guard;','a.v={};\n                _Pragma("omp atomic update")\n                ++totals.wall_guard;')
    sim=one(sim,'totals.dist+=distance;a.dist+=distance;', 'step[i].move_distance=distance;a.dist+=distance;')
    # The predictor and final position updates are agent-local. The friction link
    # assembly and coupled solve retain the serial candidate's reduction order.
    sim=one(sim,'std::vector<Vec> prediction(n);\n          for','std::vector<Vec> prediction(n);\n          _Pragma("omp parallel for schedule(static)")\n          for')
    sim=one(sim,'          for(int i=0;i<n;++i) {\n            auto& a=agents[i];auto& z=step[i];\n            if(a.fixed) continue;\n            a.v=prediction[i];',
        '          _Pragma("omp parallel for schedule(static)")\n          for(int i=0;i<n;++i) {\n            auto& a=agents[i];auto& z=step[i];\n            if(a.fixed) continue;\n            a.v=prediction[i];')
    sim=one(sim,'        }});\n        bool demo_done=false;', '        }for(const auto& item:step)totals.dist+=item.move_distance;});\n        bool demo_done=false;')
    sim=one(sim,'        final_tick=tick+1;','''        if(timed)per_frame<<tick<<','<<n<<','<<team_size<<','<<std::chrono::duration<double,std::micro>(Clock::now()-frame_start).count()<<','<<stage_sum<<'\\n';
        final_tick=tick+1;''')
    sim=one(sim,'if(totals.timed_frames>0 && stage!=2 && stage!=3)', 'if(totals.timed_frames>0)')
    for name,source in [('sim.cpp',sim),('planning.cpp',planning),('local.cpp',local),('model.hpp',model)]:
        (D/name).write_text(source,encoding='utf8')
    prefix=[a for a in base['command'][:base['command'].index('-o')] if not a.endswith('.cpp')]
    cmd=[prefix[0],'-I'+str(D.relative_to(ROOT)),*prefix[1:],'-fopenmp',*[str((D/s).relative_to(ROOT)) for s in ('sim.cpp','planning.cpp','local.cpp')],'-o',str((D/'sim.exe').relative_to(ROOT))]
    inputs={'candidate':candidate,'parent_binary':base['binary'],'command':cmd,'sources':{f.name:sha(f) for f in D.glob('*') if f.suffix in ('.cpp','.hpp')}}
    stamp=D/'manifest.json';binary=D/'sim.exe'
    if source_only:
        (D/'source_check.json').write_text(json.dumps(inputs,indent=2))
        return None
    if not stamp.exists() or json.loads(stamp.read_text())['inputs']!=inputs:
        subprocess.run(cmd,check=True,cwd=ROOT)
        stamp.write_text(json.dumps(dict(inputs=inputs,binary=sha(binary)),indent=2))
    return binary

if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument('--candidate',choices=CANDIDATES,default='h60a')
    parser.add_argument('--source-only',action='store_true')
    args=parser.parse_args()
    build(args.candidate,args.source_only)
