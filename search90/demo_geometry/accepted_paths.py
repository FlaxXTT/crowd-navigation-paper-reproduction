"""Log accepted Std+2.0 plans without changing choices and verify uninstrumented replay."""
from pathlib import Path
import subprocess
import json
import numpy as np
import pandas as pd
from recover import HERE,ROOT
from run import crossing_xy,sha

if __name__=="__main__":
    folder=HERE/"route_audit";folder.mkdir(exist_ok=True)
    base=ROOT/"search90/friction_range/build/k60000"
    text=(base/"sim.cpp").read_text()
    old="    std::vector<Agent> agents;"
    assert text.count(old)==1
    text=text.replace(old,'''    std::ofstream accepted(std::getenv("DEMO_ACCEPTED_FILE"));
    accepted<<std::setprecision(14)<<"time,vertex,x,y,static_constraints,moving_constraints\\n";
    std::vector<Agent> agents;''')
    old="            a.route=std::move(candidate);a.last_plan=t;"
    assert text.count(old)==1
    text=text.replace(old,'''            if(a.id==0) {
                int ns=0,na=0;
                for(size_t k=0;k<s.size();++k)if(s[k]){if(k<world.rings.size())++ns;else ++na;}
                for(size_t k=0;k<candidate.points.size();++k)
                    accepted<<t<<','<<k<<','<<candidate.points[k].x<<','<<candidate.points[k].y<<','<<ns<<','<<na<<'\\n';
            }
            a.route=std::move(candidate);a.last_plan=t;''')
    (folder/"sim.cpp").write_text(text)
    exe=folder/"sim.exe"
    cmd=["g++","-std=c++17","-O3","-DNDEBUG","-I.","-Iexperiment","-Iexperiment/vendor",
         "-I"+str(base.relative_to(ROOT)),"-Isearch90/historical_kernel/build",str((folder/"sim.cpp").relative_to(ROOT)),
         "experiment/planning.cpp","search90/deep/feb13-k5000-cost-radius/local.cpp","-o",str(exe.relative_to(ROOT))]
    subprocess.run(cmd,cwd=ROOT,check=True)
    import os
    out=folder/"run"
    if not (out/"individuals.csv").is_file():
        env=dict(os.environ,DEMO_ACCEPTED_FILE=str((folder/"points.csv").relative_to(ROOT)))
        subprocess.run([str(exe),"search90/demo_geometry/inputs/snapped_video/scenes/demo.scene","std20",str(out.relative_to(ROOT))],cwd=ROOT,check=True,env=env)
    reference=HERE/"runs/snapped_video/selected/std20"
    for name in ("trace.csv","individuals.csv","frames.csv","events.csv"):
        assert sha(out/name)==sha(reference/name),name
    pts=pd.read_csv(folder/"points.csv")
    rows=[]
    for t,group in pts.groupby("time"):
        curve=group[["x","y"]].to_numpy()
        x=crossing_xy(curve,1,6.5)
        y=crossing_xy(curve,0,11.5)
        rows.append(dict(time=t,vertices=len(curve),first_cross_at_y6_5=x,first_cross_at_x11_5=y,
            through_purple=6.<=x<=7.,static_constraints=group.static_constraints.iloc[0],
            crowd_constraints=group.moving_constraints.iloc[0]))
    pd.DataFrame(rows).to_csv(folder/"accepted.csv",index=False)
