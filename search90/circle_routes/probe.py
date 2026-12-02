"""Probe initial planned routes and order/goal/facing perturbations using discovery inputs."""
import argparse
import concurrent.futures
import csv
import hashlib
import json
import math
import os
from pathlib import Path
import runpy
import subprocess
import sys

import numpy as np
import pandas as pd

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
FROZEN=ROOT/"experiment"
INPUTS=ROOT/"search90/inputs"
PROFILES=("paired","ring_order","radial_heading","opposite_ring","positive_shift")
VARIANTS=("ca","std","std05")


def put(name,rows):
    d=pd.DataFrame(rows)
    d.to_csv(HERE/name,index=False)


def build():
    folder=HERE/"build"
    folder.mkdir(exist_ok=True)
    src=(FROZEN/"sim.cpp").read_text()
    def replace(a,b):
        nonlocal src
        assert src.count(a)==1
        src=src.replace(a,b)
    replace('#include <chrono>','#include <chrono>\n#include <cstdlib>')
    replace('std::ofstream individuals,frames,trace,events,timing;', 'std::ofstream individuals,frames,trace,events,timing,initial;')
    replace('timing(folder/"timing.csv") {','''timing(folder/"timing.csv"),initial(folder/"initial.csv") {
        initial<<"id,vertex,x,y,global\\n"<<std::setprecision(16);''')
    replace('            if(!corridor) log_trace(out,scene,a,t,false);','''            if (std::getenv("CIRCLE_ROUTE_RADIAL_HEADING")) a.dir=unit(a.goal-a.p);
            const auto path=config.direct?std::vector<Vec>{a.p,a.goal}:a.route.points;
            for(size_t k=0;k<path.size();++k) out.initial<<a.id<<','<<k<<','<<path[k].x<<','<<path[k].y<<','<<(!config.direct)<<'\\n';
            if(!corridor) log_trace(out,scene,a,t,false);''')
    (folder/"sim.cpp").write_text(src)
    sources=[folder/"sim.cpp",ROOT/"search90/local_motion/build/raw_angle/local.cpp",FROZEN/"planning.cpp"]
    cmd=["g++","-std=c++17","-O3","-DNDEBUG","-Iexperiment","-Iexperiment/vendor",
         *[str(p.relative_to(ROOT)) for p in sources],"-o",str((folder/"sim.exe").relative_to(ROOT))]
    subprocess.run(cmd,check=True,cwd=ROOT)
    (folder/"manifest.json").write_text(json.dumps(dict(args=cmd,sha256={
        str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in sources+[FROZEN/"model.hpp",folder/"sim.exe"]}),indent=2))


def make_scene(geometry,profile):
    reader=runpy.run_path(str(FROZEN/"scenes.py"))
    folder=HERE/"inputs"/geometry/profile
    folder.mkdir(parents=True,exist_ok=True)
    rings,guide,_,ticks=reader["circle"](False)
    if geometry=="aligned":
        points=[(r*math.cos(math.tau*k/40),r*math.sin(math.tau*k/40)) for k in range(40) for r in (7.5,8.4)]
    else:
        with (INPUTS/"circle_pixels.csv").open() as f:
            points=[(float(v["x_m"]),float(v["y_m"])) for v in csv.DictReader(f)]
    offset=10 if profile=="positive_shift" else 0
    if offset: rings=[[(x+offset,y+offset) for x,y in r] for r in rings]
    reqs=[]
    ids=list(range(80)) if profile!="ring_order" else [*range(0,80,2),*range(1,80,2)]
    for k in ids:
        x,y=points[k]
        gx,gy=points[k^1] if profile=="opposite_ring" else (x,y)
        reqs.append(reader["request"](0,(x+offset,y+offset),(-gx+offset,-gy+offset)))
    reader["write_scene"].__globals__["HERE"]=folder
    reader["write_scene"]("circle",(rings,guide,reqs,ticks))
    return folder/"scenes/circle.scene"


def hits(polyline,box):
    # Liang-Barsky clipping of every segment, including all endpoints and edges.
    for first,last in zip(polyline,polyline[1:]):
        lo,hi=0.,1.
        for i in range(2):
            dv=last[i]-first[i]
            if abs(dv)<1e-12:
                if abs(first[i])>box: lo=2;break
            else:
                a,b=sorted(((-box-first[i])/dv,(box-first[i])/dv))
                lo=max(lo,a)
                hi=min(hi,b)
        if lo<=hi+1e-12:return True
    return False


def run(case):
    geometry,profile,v,src=case
    folder=HERE/"runs"/geometry/profile/v
    env=dict(os.environ)
    env.pop("CIRCLE_ROUTE_RADIAL_HEADING",None)
    if profile=="radial_heading":env["CIRCLE_ROUTE_RADIAL_HEADING"]="1"
    if not (folder/"trace.csv").exists():
        subprocess.run([str(HERE/"build/sim.exe"),str(src.relative_to(ROOT)),v,str(folder.relative_to(ROOT))],
                       cwd=ROOT,env=env,check=True,capture_output=True)
    paths=pd.read_csv(folder/"initial.csv")
    trace=pd.read_csv(folder/"trace.csv")
    people=pd.read_csv(folder/"individuals.csv")
    offset=10 if profile=="positive_shift" else 0
    trace[["x","y"]]-=offset
    paths[["x","y"]]-=offset
    pids=[]
    for i,g in paths.groupby("id"):
        poly=g[["x","y"]].to_numpy()
        pids.append(dict(geometry=geometry,profile=profile,variant=v,id=i,global_plan=v!="ca",vertices=len(poly),
                         enters_intersection=hits(poly,.5),enters_pillar_box=hits(poly,2.5-1e-6),
                         enters_dead_center=hits(poly,.05)))
    assert len(pids)==80 and len(people)==80
    end=people.loc[people.arrived==1,"end"].max()
    central=trace[["x","y"]].abs().max(axis=1)<4.
    nexus=trace[["x","y"]].abs().max(axis=1)<=.5
    occ=trace.loc[central].groupby("t").id.size()
    still=people.loc[people.arrived==0,"id"]
    key=dict(geometry=geometry,profile=profile,variant=v)
    summary=dict(**key,initial_center=sum(p["enters_intersection"] for p in pids),
                 initial_pillar_box=sum(p["enters_pillar_box"] for p in pids),
                 initial_axis_core=sum(p["enters_dead_center"] for p in pids),
                 actual_crossed_center=trace.loc[nexus,"id"].nunique(),
                 peak_in_center4=int(occ.max()) if len(occ) else 0,
                 central_censored_at_last=int((central & (trace.t==end)&trace.id.isin(still)).sum()),
                 central_censored_at_180=int((central & (trace.t==180)&trace.id.isin(still)).sum()),
                 total_arrived=people.arrived.sum(),last_arrival=end)
    return summary,pids


if __name__=="__main__":
    build()
    cases=[]
    for geo in ("aligned","pixels"):
        for p in PROFILES:
            scene=make_scene(geo,p)
            cases.extend((geo,p,v,scene) for v in VARIANTS)
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        res=list(pool.map(run,cases))
    put("summary.csv",[r[0] for r in res])
    put("individual_paths.csv",[p for _,pp in res for p in pp])
