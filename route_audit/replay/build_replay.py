"""Generate instrumented translation units from verified frozen sources, then build them."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import zipfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
SRC = ROOT / 'experiment'
BUILD = HERE / 'build'

def read(name):
    return (HERE / name).read_text(encoding='utf-8')

def change(s, old, new):
    if s.count(old) != 1:
        raise RuntimeError(f'expected one injection site for {old!r}')
    return s.replace(old, new)

def cpp(name):
    return '#include "audit.hpp"\n' + (SRC / name).read_text(encoding='utf-8')

def main():
    BUILD.mkdir(exist_ok=True)
    frozen = json.loads((ROOT / 'runs/blind/raw/ut_one__std20/run.json').read_text())['inputs']
    with zipfile.ZipFile(ROOT/'freeze/blind.zip') as z:
        for name, digest in {**frozen['sources_sha256'],'experiment/scenes/ut_one.scene':frozen['input_sha256']}.items():
            raw=(ROOT/name).read_bytes()
            assert raw==z.read(name) and hashlib.sha256(raw).hexdigest()==digest,name
    p = cpp('planning.cpp')
    p = change(p, 'if (val(g,left)>0 || val(g,right)<0 || val(t,left)>0 || val(t,right)<0) return false;',
        '''if (val(g,left)>0 || val(g,right)<0 || val(t,left)>0 || val(t,right)<0) {
            if(obs::capture)++obs::rejected[{obs::graph_branch,k}];
            return false;
        }''')
    p = change(p, 'if (!direct.empty() && direct_cuts.empty()) line={a.p,b.p};',
        'if (!direct.empty() && direct_cuts.empty()) {line={a.p,b.p}; if(obs::capture){obs::graph_branch="direct";obs::output_branch="direct";}}')
    p = change(p, 'Corridor c=search', 'if(obs::capture)obs::graph_branch="medial";\n        Corridor c=search')
    p = change(p, 'if (c.cells.empty()) c=search(a,b,guide,target,true);',
        'if (c.cells.empty()) {if(obs::capture)obs::graph_branch="fallback";c=search(a,b,guide,target,true);}')
    p = change(p, 'if (line.empty() || path_cuts(line)!=c.cuts) line=std::move(c.spine);',
        read('corridor_probe.inc') + '''
        if (line.empty() || path_cuts(line)!=c.cuts) {if(obs::capture)obs::output_branch="spine";line=std::move(c.spine);}
        else if(obs::capture)obs::output_branch="funnel";''')
    (BUILD / 'planning.cpp').write_text(p + read('planning_probe.inc'), encoding='utf-8')
    (BUILD / 'local.cpp').write_text(cpp('local.cpp') + read('local_probe.inc'), encoding='utf-8')
    s = cpp('sim.cpp')
    s = change(s, 'Output out(folder);','obs::open(folder);\n        Output out(folder);')
    s = change(s, 'const auto& world=scene.world;', '''const auto& world=scene.world;
    {std::ofstream catalog(obs::folder/"cuts.json");catalog<<obs::cut_catalog();}''')
    s = change(s,'std::vector<Step> step(n);', '''std::vector<Step> step(n);
        obs::f=obs::Frame{};
        for(const auto& a:agents)if(a.id==obs::selected){
            auto& f=obs::f;f.p0=a.p;f.v0=a.v;f.dir0=a.dir;f.d0=a.dist;f.last0=a.last_plan;f.key0=obs::version(a.route);
        }\n'''+read('state_probe.inc'))
    s = change(s,'record(a,"path_change","follow");z.att', '''if(a.id==obs::selected)obs::f.accept5=true;
                        record(a,"path_change","follow");z.att''')
    s = change(s,'z.tau=horizon(a,z.nearby,z.pref,z.att);','''z.tau=horizon(a,z.nearby,z.pref,z.att);
            if(a.id==obs::selected){
                auto& f=obs::f;f.ref5=a.route.ref;f.station5=a.route.att;f.key5=obs::version(a.route);
                f.oldseq=obs::ints(obs::cut_seq(obs::remain(a.p,z.att,a.route)));
            }''')
    s = change(s,'if(t-a.last_plan+1e-9<config.cooldown*dt) return false;', '''const bool chosen=a.id==obs::selected;
            if(t-a.last_plan+1e-9<config.cooldown*dt){if(chosen)obs::f.status="cooldown";return false;}
            if(chosen){obs::capture=true;obs::reset_query();}''')
    s = change(s,'if(candidate.points.empty()) return false;','''if(chosen){
                obs::capture=false;obs::f.branch=obs::graph_branch;obs::f.shape=obs::output_branch;
                obs::f.status="no_path";obs::f.newseq=obs::ints(obs::cut_seq(candidate.points));
            }
            if(candidate.points.empty()) return false;
            if(chosen && tick==obs::reject_tick){obs::f.status="intervention_reject";return false;}
            if(chosen){obs::f.status="accepted";obs::f.accept10=true;}''')
    s = change(s,'if(config.check_c && !consistent(sc,z.sa)', '''if(a.id==obs::selected){
                obs::f.conflicts=obs::disagreements(world,agents,z.sa,sc);
                if(!consistent(sc,z.sa))obs::f.status=config.check_c?"eligible":"check_disabled";
            }
            ''' + read('event_probe.inc') + '''
            if(config.check_c && !consistent(sc,z.sa)''')
    s = change(s,'if(norm2(a.v)<0.25) a.slow+=dt;', 'if(norm2(a.v)<0.25) a.slow+=dt;\n'+read('frame_probe.inc'))
    (BUILD / 'sim.cpp').write_text(s, encoding='utf-8')
    compiler=os.environ.get('CXX','g++')
    command=[compiler, '-std=c++17','-O3','-DNDEBUG','-Iexperiment/vendor','-Iexperiment',
             '-Iroute_audit/replay',*[f'route_audit/replay/build/{s}.cpp' for s in ('sim','planning','local')],
             '-o','route_audit/replay/build/replay.exe']
    subprocess.run(command,cwd=ROOT,check=True)
    (BUILD / 'build.json').write_text(json.dumps({'command':command,'compiler':subprocess.check_output([compiler,'--version'],text=True).splitlines()[0],
           'input_sha256':frozen['input_sha256']},indent=2))

if __name__=='__main__':main()
