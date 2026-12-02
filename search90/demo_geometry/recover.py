"""Fit the Demo static walls before inspecting any run results."""
import argparse
import copy
import csv
import hashlib
import json
from pathlib import Path
import runpy
import cv2
import numpy as np

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
EXP=ROOT/"experiment/scenes.py"
MOVIE=ROOT/"search90/inputs/mmc1.mp4"
LAYOUTS=("legacy","continuous","snapped_paper","snapped_video")


def save_csv(name,columns,rows):
    with (HERE/name).open("w",newline="") as f:
        w=csv.writer(f);w.writerow(columns);w.writerows(rows)


def fit(design,observed):
    a=np.array(design)
    b=np.array(observed)
    return np.linalg.lstsq(a,b,rcond=None)[0],a,b


def measure():
    mod=runpy.run_path(str(EXP))
    rings,_,_,_=mod["demo"]()
    # Reverse the exact frozen input transform to recover the printed vertices.
    paper=[np.array([(round(2+x*26),round(400-y*26)) for x,y in r]) for r in rings]
    nominal=[np.round((r-[2,400])/[663/25,-398/15]*2)/2 for r in paper]
    design=[];pixels=[];paper_raw=[]
    for i,(pix,r) in enumerate(zip(paper,nominal)):
        for j,((x,y),(u,v)) in enumerate(zip(pix,r)):
            design.extend([[u,1,0],[-v,0,1]])
            pixels.extend([x,y])
            paper_raw.append([i,j,x,y,u,v])
    param,a,b=fit(design,pixels)
    ps,px,py=param
    save_csv("figure6_vertices.csv",["ring","vertex","x_px","y_px","x_nominal_m","y_nominal_m"],paper_raw)
    cap=cv2.VideoCapture(str(MOVIE));cap.set(cv2.CAP_PROP_POS_FRAMES,3050);ok,im=cap.read()
    assert ok and im.shape[:2]==(520,958)
    (HERE/"frame122.png").write_bytes(cv2.imencode(".png",im)[1].tobytes())
    gray=cv2.cvtColor(im,cv2.COLOR_BGR2GRAY).astype(float)
    edges=[]
    for idx,r in enumerate(nominal):
        for j,(p0,p1) in enumerate(zip(r,np.roll(r,-1,axis=0))):
            axis=0 if p0[0]==p1[0] else 1
            for frac in (.33,.50,.67):
                mid=p0+frac*(p1-p0)
                # Camera calibration seed only defines a +/- 4 pixel edge search.
                approx=np.rint([155.5+26.08*mid[0],469.5-26.08*mid[1]]).astype(int)
                x,y=approx
                if axis==0:
                    gradients=[np.median(abs(gray[y-2:y+3,e+1]-gray[y-2:y+3,e])) for e in range(x-3,x+4)]
                else:
                    gradients=[np.median(abs(gray[e+1,x-2:x+3]-gray[e,x-2:x+3])) for e in range(y-3,y+4)]
                winner=int(np.argmax(gradients))
                edge=float(approx[axis]-3+winner+.5)
                edges.append([idx,j,axis,mid[axis],edge,gradients[winner]])
    good=[r for r in edges if r[-1]>=20]
    dv=[[r[3],1,0] if r[2]==0 else [-r[3],0,1] for r in good]
    vp,c,d=fit(dv,[r[4] for r in good])
    vs,vx,vy=vp
    save_csv("video_edges.csv",["ring","edge","axis","metric_axis_m","observed_boundary_px","contrast"],edges)
    h=cv2.cvtColor(im,cv2.COLOR_BGR2HSV)
    mask=(h[:,:,1]>65).astype("uint8");mask[:80]=0;mask[470:]=0;mask[:,:156]=0;mask[:,809:]=0
    n,l,s,cents=cv2.connectedComponentsWithStats(mask)
    p=cents[(s[:,4]>36)&(s[:,4]<400)]
    assert len(p)==36 # Hero, goal, seven fixed and 27 moving.
    groups={"hero":p[(p[:,1]<150)&(p[:,0]<300)],"goal":p[(p[:,1]<150)&(p[:,0]>700)],
            "purple":p[(p[:,1]>250)&(p[:,1]<310)],"green":p[(p[:,1]>180)&(p[:,1]<230)],
            "cyan_top":p[(p[:,1]>340)&(p[:,1]<380)],"cyan_bottom":p[(p[:,1]>380)&(p[:,1]<430)],
            "yellow":p[p[:,1]>430]}
    assert [len(g) for g in groups.values()]==[1,1,2,5,9,9,9]
    marker_rows=[]
    for label,points in groups.items():
        # Preserve the existing IDs. Fixed groups use top-to-bottom from Figure 6(a).
        order=np.argsort(points[:,1] if label in ("purple","green") else points[:,0])
        for j,(x,y) in enumerate(points[order]):
            marker_rows.append([label,j,x,y,(x-vx)/vs,(vy-y)/vs])
    save_csv("video_markers.csv",["group","index","x_px","y_px","x_m","y_m"],marker_rows)
    data=dict(figure=dict(scale=ps,origin_x=px,origin_y=py,rms_px=np.mean((a@param-b)**2)**.5,
               max_px=max(abs(a@param-b))),video=dict(scale=vs,origin_x=vx,origin_y=vy,edge_samples=len(good),
               total_samples=len(edges),rms_px=np.mean((c@vp-d)**2)**.5,max_px=max(abs(c@vp-d))),
               video_frame_index=3050,movie_sha256=hashlib.sha256(MOVIE.read_bytes()).hexdigest())
    (HERE/"calibration.json").write_text(json.dumps(data,indent=2))
    return data


def scene_data(layout):
    if layout not in LAYOUTS:raise ValueError(layout)
    mod=runpy.run_path(str(EXP))
    rings,guide,agents,ticks=mod["demo"]()
    if layout!="legacy":
        fit=json.loads((HERE/"calibration.json").read_text())["figure"]
        s,ox,oy=fit["scale"],fit["origin_x"],fit["origin_y"]
        def world(p):return ((2+p[0]*26-ox)/s,(oy-400+p[1]*26)/s)
        rings=[[world(p) for p in r] for r in rings]
        if layout.startswith("snapped"):
            rings=[[(round(x*2)/2,round(y*2)/2) for x,y in r] for r in rings]
        for r in agents:
            r["start"]=world(r["start"]);r["goal"]=world(r["goal"])
        if layout=="snapped_video":
            with (HERE/"video_markers.csv").open() as f:
                marks=list(csv.DictReader(f))
            points={key:[(float(r["x_m"]),float(r["y_m"])) for r in marks if r["group"]==key]
                    for key in {r["group"] for r in marks}}
            agents[0]["start"]=points["hero"][0]
            agents[0]["goal"]=points["goal"][0]
            for r,p in zip(agents[1:8],points["purple"]+points["green"]):
                r["start"]=r["goal"]=p
            for r,p in zip(agents[8:],points["cyan_top"]+points["cyan_bottom"]+points["yellow"]):
                r["start"]=p;r["goal"]=(r["goal"][0],p[1])
    for t in range(15,ticks,15):
        for i in (16,25,26):
            dup=copy.deepcopy(agents[i]);dup["tick"]=t;agents.append(dup)
    return rings,guide,agents,ticks


def write(folder,layout="snapped_video"):
    folder=Path(folder);folder.mkdir(parents=True,exist_ok=True)
    f=runpy.run_path(str(EXP))["write_scene"];f.__globals__["HERE"]=folder
    f("demo",scene_data(layout));return folder/"scenes/demo.scene"


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output",type=Path)
    p.add_argument("--layout",choices=LAYOUTS,default="snapped_video")
    args=p.parse_args();print(json.dumps(measure(),indent=2))
    if args.output:print(write(args.output,args.layout))
