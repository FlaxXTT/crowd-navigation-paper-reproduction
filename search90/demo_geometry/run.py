"""Run all three Demo conditions, record initial geometry and score change locations."""
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import subprocess
import numpy as np
import pandas as pd
from recover import HERE,ROOT,LAYOUTS,write

MODELS={"selected":ROOT/"search90/deep/k60000_feb13-k5000-cost-radius/sim.exe",
        "feb13_kernel":ROOT/"search90/historical_kernel/build/sim.exe",
        "k60000_original":ROOT/"search90/friction_range/build/k60000/sim.exe"}
MARKERS=np.array([[(x-1033)/495,(299-y)/297] for x,y in ((1121,92),(1164,207),(1213,205),(1455,185))])
def rel(path):return str(path.relative_to(ROOT))
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def crossing_xy(poly,axis,station):
    for p,q in zip(poly,poly[1:]):
        if abs(q[axis]-p[axis])<1e-10: continue
        t=(station-p[axis])/(q[axis]-p[axis])
        if 0<=t<=1:return float((p+(q-p)*t)[1-axis])
    return np.nan


def geometry(layout,path,exe):
    folder=path.parent
    with (folder/"initial.csv").open("w") as f:
        subprocess.run([str(exe),rel(path)],cwd=ROOT,stdout=f,check=True)
    poly=pd.read_csv(folder/"initial.csv")[["x","y"]].to_numpy()
    rings=json.loads((folder/"demo.json").read_text())["rings"]
    outer,rsmall,upper,lower=(np.array(rings[i]) for i in (0,2,3,4))
    lwall=outer[2,0]
    xmax=rsmall[:,0].max()
    p_y=np.mean([rsmall[:,1].max(),rsmall[:,1].min()])
    nx=crossing_xy(poly,1,p_y)
    ny=crossing_xy(poly,0,upper[:,0].mean())
    return dict(layout=layout,vertices=len(poly),purple_gap_width_m=lwall-xmax,first_x_at_purple_mid_y=nx,
        enters_purple_gap=bool(xmax<=nx<=lwall),lower_gates_x=upper[:,0].mean(),initial_first_lower_gate_y=ny,
        lower_top_width_m=outer[2,1]-upper[:,1].max(),
        lower_middle_width_m=upper[:,1].min()-lower[:,1].max(),lower_bottom_width_m=lower[:,1].min()-outer[:,1].min())


def run(case):
    layout,model,v=case
    src=HERE/"inputs"/layout/"scenes/demo.scene"
    out=HERE/"runs"/layout/model/v
    receipt=out/"run.json"
    exe=MODELS[model]
    if not receipt.exists():
        cmd=[rel(exe),rel(src),v,rel(out)]
        res=subprocess.run(cmd,cwd=ROOT,capture_output=True,text=True)
        receipt.write_text(json.dumps(dict(command=cmd,exit=res.returncode,stderr=res.stderr,
            binary=sha(exe),source=sha(src)),indent=2))
    meta=json.loads(receipt.read_text())
    assert meta["binary"]==sha(exe) and meta["source"]==sha(src)
    key=dict(layout=layout,model=model,v=v)
    if meta["exit"]:return dict(**key,failed=meta["stderr"]),[]
    tr=pd.read_csv(out/"trace.csv"); tr=tr.loc[tr.id==0].sort_values("t")
    xy=tr[["x","y"]].to_numpy()
    ind=pd.read_csv(out/"individuals.csv").query("id==0").iloc[0]
    events=pd.read_csv(out/"events.csv").query("id==0 and kind=='path_change'")
    r=json.loads((src.parent/"demo.json").read_text())["rings"]
    outer=np.array(r[0]);low=outer.min(axis=0);span=outer.max(axis=0)-low
    purples=np.array([list(map(float,s.split()[1:3])) for s in src.read_text().splitlines()[8:10]])
    # The header, five rings, guide-list and hero consume eight lines.
    assert purples.shape==(2,2)
    dist=np.linalg.norm(xy[:,None,:]-purples[None,:,:],axis=-1).min(axis=1)
    tail=tr.loc[tr.t>=float(ind.end)-5]
    spread=np.linalg.norm(tail[["x","y"]].to_numpy()-xy[-1],axis=1).max()
    rows=[]
    for i,e in enumerate(events.itertuples()):
        pt=np.array([e.x,e.y])
        target=low+span*MARKERS[i] if i<len(MARKERS) else np.full(2,np.nan)
        err=np.linalg.norm(pt-target)/span[0]
        rows.append(dict(**key,j=i+1,t=e.t,x=e.x,y=e.y,layer=e.layer,error_widths=err,hit=err<=.05))
    return dict(**key,failed="",arrived=ind.arrived,end=ind.end,final_x=xy[-1,0],final_y=xy[-1,1],
                closest_purple_m=dist.min(),terminal_purple_dist_m=dist[-1],last5s_excursion_m=spread,
                events=len(events),ordered_hits=sum(row["hit"] for row in rows)),rows


if __name__=="__main__":
    exe=HERE/"initial.exe"
    cmd=["g++","-std=c++17","-O3","-DNDEBUG","-Iexperiment","-Iexperiment/vendor",
         rel(HERE/"initial.cpp"),"experiment/local.cpp","experiment/planning.cpp","-o",rel(exe)]
    subprocess.run(cmd,cwd=ROOT,check=True)
    geometries=[]
    for name in LAYOUTS:
        path=write(HERE/"inputs"/name,name)
        geometries.append(geometry(name,path,exe))
    pd.DataFrame(geometries).to_csv(HERE/"routes.csv",index=False)
    cases=[(l,m,v) for l in LAYOUTS for m in MODELS for v in ("ca","std","std20")]
    with ThreadPoolExecutor(4) as pool: results=list(pool.map(run,cases))
    pd.DataFrame([r for r,_ in results]).to_csv(HERE/"results.csv",index=False)
    pd.DataFrame([r for _,rows in results for r in rows]).to_csv(HERE/"events.csv",index=False)
