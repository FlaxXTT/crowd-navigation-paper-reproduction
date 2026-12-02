"""Evaluate Circle spatial behavior and Demo events directly from a supplied raw run."""
import argparse
import json
from pathlib import Path
import numpy as np
import pandas as pd

HERE=Path(__file__).resolve().parent
REF=json.loads((HERE/"reference.json").read_text())


def intersects(path,rect):
    p,q=path[:-1],path[1:]
    if not len(p):return False
    lo=np.zeros(len(p));hi=np.ones(len(p));valid=np.ones(len(p),dtype=bool)
    for i,(a,b) in enumerate(rect):
        # Strict interior, retaining numeric guard only for roundoff at tangency.
        a+=1e-9;b-=1e-9
        if a>=b:return False
        v=q[:,i]-p[:,i];parallel=np.abs(v)<1e-14
        valid&=~parallel|((p[:,i]>=a)&(p[:,i]<=b))
        divisor=np.where(parallel,1.,v)
        s=(a-p[:,i])/divisor;t=(b-p[:,i])/divisor
        lo=np.maximum(lo,np.where(parallel,-np.inf,np.minimum(s,t)))
        hi=np.minimum(hi,np.where(parallel,np.inf,np.maximum(s,t)))
    return bool(np.any(valid&(lo<=hi)))


def geometry(scene):
    blocks=[np.array(r,float) for r in scene["rings"][1:]]
    if len(blocks)!=4:raise ValueError("Circle requires four axis-aligned blocks")
    centers=np.array([(r.min(axis=0)+r.max(axis=0))/2 for r in blocks])
    origin=centers.mean(axis=0)
    lower=np.array([r.min(axis=0) for r in blocks])
    upper=np.array([r.max(axis=0) for r in blocks])
    gaps=[(max(upper[centers[:,j]<origin[j],j]),min(lower[centers[:,j]>origin[j],j])) for j in range(2)]
    full=[(lower[:,j].min(),upper[:,j].max()) for j in range(2)]
    return origin,centers,[(gaps[0],full[1]),(full[0],gaps[1])]


def classify_guided(raw,scene_dir):
    folder=raw/"circle_guide__std"
    inp=scene_dir/"circle_guide.json"
    if not all(p.is_file() for p in [inp,folder/"trace.csv",folder/"individuals.csv"]):
        return dict(status="unknown",reason="missing guided inputs or trajectories"),[]
    scene=json.loads(inp.read_text())
    if set(scene.get("guide",[]))!={1,2,3,4}:
        return dict(status="unknown",reason="missing four guidance constraints"),[]
    origin,centers,cross=geometry(scene)
    trace=pd.read_csv(folder/"trace.csv").sort_values(["id","t"])
    people=pd.read_csv(folder/"individuals.csv").set_index("id")
    if not people.index.is_unique:
        return dict(status="unknown",reason="duplicated individual summary"),[]
    decay=2*REF["figure9"]["square_m"]/REF["figure9"]["square_px"]
    core=[[(a+decay,b-decay) for a,b in rect] for rect in cross]
    rows=[]
    for idx,g in trace.groupby("id"):
        if idx not in people.index:continue
        rec=people.loc[idx]
        g=g[g.t<=rec.end+1e-7]
        xy=g[["x","y"]].to_numpy()
        if len(xy)<2:continue
        complete=bool(abs(g.t.iloc[0]-rec.added)<1e-6 and abs(g.t.iloc[-1]-rec.end)<1e-6
            and np.all(np.diff(g.t)<=.100001) and np.isfinite(xy).all())
        turns=[]
        for c in np.vstack((origin,centers)):
            a=xy[:-1]-c;b=xy[1:]-c
            turns.append(float(np.sum(np.arctan2(a[:,0]*b[:,1]-a[:,1]*b[:,0],np.sum(a*b,axis=1)))))
        turn=np.array(turns)*REF["movie"]["rotation_sign"]
        rows.append(dict(id=int(idx),arrived=bool(rec.arrived),continuous=complete,
            center_turn_deg=float(np.degrees(turn[0])),pillar_turn_deg=np.degrees(turn[1:]).tolist(),
            right_all=bool(np.all((turn>0)&(turn<2*np.pi))),
            has_wrong_sign=bool(np.any(turn<=0)),extra_revolution=bool(np.any(turn>=2*np.pi)),
            hit_cross=any(intersects(xy,r) for r in cross),hit_core=any(intersects(xy,r) for r in core)))
    full=len(rows)==len(people)==80 and all(r["continuous"] for r in rows)
    bad_turn=sum(r["continuous"] and r["arrived"] and not r["right_all"] for r in rows)
    # Gaps in an export cannot count as observed physical crossings.
    core_hits=sum(r["hit_core"] and r["continuous"] for r in rows)
    hits=sum(r["hit_cross"] and r["continuous"] for r in rows)
    complete=sum(r["arrived"] and r["continuous"] for r in rows)
    status="fail" if core_hits or bad_turn else "pass" if full and complete==80 and not hits else "unknown"
    wrong=sum(r["continuous"] and r["arrived"] and r["has_wrong_sign"] for r in rows)
    extra=sum(r["continuous"] and r["arrived"] and r["extra_revolution"] for r in rows)
    return dict(status=status,continuous_arrivals=complete,expected=80,nonconforming_angular_paths=bad_turn,
                complete_wrong_direction=wrong,complete_extra_revolution=extra,
                right_arrived=sum(r["right_all"] and r["continuous"] and r["arrived"] for r in rows),
                nominal_crossers=hits,core_crossers=core_hits,points=2 if status=="pass" else 0),rows


def baseline(raw,scene_dir):
    inp=scene_dir/"circle.json"
    if not inp.is_file():return dict(status="unknown",reason="missing geometry")
    c,_,_=geometry(json.loads(inp.read_text()))
    out={}
    for v in ("ca","std"):
        folder=raw/("circle__"+v)
        if not all((folder/f).is_file() for f in ("trace.csv","individuals.csv")):
            return dict(status="unknown",reason="missing baseline trajectories")
        a=pd.read_csv(folder/"individuals.csv");t=pd.read_csv(folder/"trace.csv")
        if len(a)!=80 or not a.id.is_unique or not a.arrived.any():return dict(status="unknown",reason="no usable comparison frame")
        last=a.loc[a.arrived==1,"end"].max();pending=a.loc[a.arrived==0,"id"]
        for label,when in (("last",last),("end",a.end.max())):
            b=t[t.id.isin(pending)&(np.abs(t.t-when)<1e-6)].drop_duplicates("id")
            if len(b)!=len(pending):return dict(status="unknown",reason="censored person missing at comparison frame")
            out[v+"_"+label]=int((np.abs(b[["x","y"]].to_numpy()-c)<4.).all(axis=1).sum())
        out[v+"_last_arrival_s"]=float(last);out[v+"_censored"]=int(len(pending))
    out.update(ca_central=out["ca_last"]>0,standard_more=out["std_last"]>out["ca_last"])
    out["status"]="pass" if out["ca_central"] and out["standard_more"] else "fail"
    return out


def demo(raw,scene_dir):
    f=raw/"demo__std20/events.csv";inp=scene_dir/"demo.json"
    if not f.is_file() or not inp.is_file():return dict(status="unknown"),[]
    r=np.array(json.loads(inp.read_text())["rings"][0],float);lo=r.min(axis=0);span=r.max(axis=0)-lo
    events=pd.read_csv(f);events=events[(events.id==0)&(events.kind=="path_change")].sort_values("t",kind="stable")
    rows=[]
    for i,(u,v) in enumerate(REF["figure6"]["normalized_bottom_left"]):
        target=lo+span*[u,v]
        if i<len(events):
            e=events.iloc[i];xy=np.array([e.x,e.y]);err=float(np.linalg.norm(xy-target)/span[0])
            rows.append(dict(i=i+1,target_x=target[0],target_y=target[1],x=xy[0],y=xy[1],t=float(e.t),error_widths=err,hit=err<=.05))
        else:rows.append(dict(i=i+1,target_x=target[0],target_y=target[1],x=None,y=None,t=None,error_widths=None,hit=False))
    return dict(status="measured",event_count=len(events),count_is_four=len(events)==4,
                ordered_hits=sum(x["hit"] for x in rows),tolerance_m=float(span[0]*.05)),rows


def evaluate(raw,scene_dir):
    raw,scene_dir=Path(raw),Path(scene_dir)
    guided,agents=classify_guided(raw,scene_dir);d,events=demo(raw,scene_dir)
    return dict(guided=guided,baseline=baseline(raw,scene_dir),demo=d,guided_by_agent=agents,demo_events=events)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("raw",type=Path);p.add_argument("scene_dir",type=Path)
    p.add_argument("--detail",type=Path)
    args=p.parse_args();res=evaluate(args.raw,args.scene_dir)
    if args.detail:args.detail.write_text(json.dumps(res,indent=2),encoding="utf8")
    print(json.dumps({k:res[k] for k in ("guided","baseline","demo")},indent=2))
