"""Physical retention of already-arrived Circle agents as fixed 0.25 m discs."""
import concurrent.futures
import csv
import difflib
import hashlib
import json
import math
import subprocess
from pathlib import Path
from circle_inputs import HERE,generate
from execute_case import launch

ROOT=HERE.parents[1]
BUILD=HERE/"retain_build"
LOCAL=ROOT/"search90/local_motion/build/raw_angle/local.cpp"


def build(radius=.5,physical=True,bundle=BUILD):
    bundle.mkdir(exist_ok=True)
    src=(ROOT/"experiment/sim.cpp").read_text()
    before=src
    def sub(a,b):
        nonlocal src
        assert src.count(a)==1
        src=src.replace(a,b)
    sub('    std::vector<Agent> agents;', '''    const bool circle = scene_name=="circle" || scene_name=="circle_guide";
    std::vector<bool> settled(scene.requests.size());
    std::vector<Agent> agents;''')
    sub('norm2(a.p-a.goal)<=0.25;',f'norm2(a.p-a.goal)<=(circle?{radius*radius:.10f}:0.25);')
    sub('            bool arrived=finished(a);', '''            if (settled[a.id]) continue;
            bool arrived=finished(a);''')
    sub('if(a.id==0) demo_done=true;}', '''if(a.id==0) demo_done=true;
                if (circle) {
                    settled[a.id]=true;
                    a.fixed=true;
                    a.v={};
                }
            }''')
    sub('        agents.erase(', '        if (!circle) agents.erase(')
    sub(' && agents.empty())', ' && (agents.empty() || (circle && totals.arrived==int(admitted))))')
    sub('for(const auto& a:agents) log_agent(', 'for(const auto& a:agents) if(!settled[a.id]) log_agent(')
    if not physical:
        sub("if (circle) {","if (false) {")
        sub("if (!circle) agents.erase(","agents.erase(")
    (bundle/"sim.cpp").write_text(src)
    (bundle/"retention.diff").write_text("".join(difflib.unified_diff(before.splitlines(True),src.splitlines(True),
                                        "original/sim.cpp","retention/sim.cpp")))
    cmd=["g++","-std=c++17","-O3","-DNDEBUG","-Iexperiment/vendor","-Iexperiment",str((bundle/"sim.cpp").relative_to(ROOT)),
         str(LOCAL.relative_to(ROOT)),"experiment/planning.cpp","-o",str((bundle/"sim.exe").relative_to(ROOT))]
    subprocess.run(cmd,cwd=ROOT,check=True,capture_output=True)
    (bundle/"manifest.json").write_text(json.dumps(dict(command=cmd,files={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest()
        for p in (LOCAL,ROOT/"experiment/model.hpp",ROOT/"experiment/planning.cpp",bundle/"sim.cpp",bundle/"sim.exe")}),indent=2))


def run(case):
    m,scene,v=case
    src=HERE/"71001"/m/"scenes"/(scene+".scene")
    out=HERE/"71001"/"retain"/m/(scene+"__"+v)
    stage=HERE/"71001"/"raw_angle"/m/(scene+"__"+v)
    launch(BUILD/"sim.exe",src,v,out,ROOT)
    rows=[]
    for mode,folder in (("retain_disc",out),("draw_marker_only",stage)):
        with (folder/"individuals.csv").open() as f:
            agents=list(csv.DictReader(f))
        assert len(agents)==80 and len({int(r["id"]) for r in agents})==80
        arrived=[r for r in agents if r["arrived"]=="1"]
        ids={int(r["id"]) for r in arrived}
        t=max(float(r["end"]) for r in arrived)
        unresolved=set(range(80))-ids
        at={}
        count=0
        with (folder/"trace.csv").open() as f:
            for r in csv.DictReader(f):
                i=int(r["id"])
                if r["arrived"]=="1":count+=1
                if float(r["t"])<=t+1e-8: at[i]=math.hypot(float(r["x"]),float(r["y"]))
        assert len(at)==80 and count==len(arrived)
        rows.append([m,scene,v,mode,len(arrived),t,sum(at[i]<4 for i in unresolved),
                     len(unresolved),max(float(a["end"]) for a in agents)])
    return rows


if __name__=="__main__":
    build()
    cases=[]
    for model in ("aligned","pixels"):
        generate(model,HERE/"71001"/model)
        cases.extend((model,"circle",v) for v in ("ca","std","std05","std20","std01s","streams20","streams05","streams01s","complete"))
        cases.append((model,"circle_guide","std"))
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        blocks=list(pool.map(run,cases))
    with (HERE/"circle_retention.csv").open("w",newline="") as f:
        w=csv.writer(f)
        w.writerow(["model","scene","variant","mode","arrived","last_recorded_arrival_s",
                    "censored_within_4m_at_last_arrival","total_censored","observed_end_s"])
        for block in blocks:w.writerows(block)
