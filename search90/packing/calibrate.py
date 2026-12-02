"""Calibrate shared contact stiffness using equal-population central spacing."""
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import subprocess
import numpy as np
import pandas as pd
from scipy.spatial.distance import cdist

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
OTHER=ROOT/"search90"
BUILD=HERE/"build"
BASE=OTHER/"contact_search/build/feb13/local.cpp"
DRIVER=OTHER/"nonpenetration/build/sim.cpp"
PLAN=OTHER/"contact_search/build/planning.o"
CIRCLE=OTHER/"inputs/71001/aligned/scenes/circle.scene"
SOURCE=OTHER/"circle_routes/matched_density.csv"
KS=[2000,5000,8000,12000,16000]
FLAGS=["g++","-std=c++17","-O3","-DNDEBUG","-I.","-Iexperiment","-Iexperiment/vendor","-Isearch90/nonpenetration","-DENABLE_HARD=0"]


def rel(p):return str(p.relative_to(ROOT))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def save(path,data):path.write_text(json.dumps(data,indent=2))


def build(k):
    d=BUILD/str(k)
    d.mkdir(exist_ok=True,parents=True)
    driver=BUILD/"sim.o"
    if not driver.exists():
        subprocess.run([*FLAGS,"-c",rel(DRIVER),"-o",rel(driver)],cwd=ROOT,check=True)
    src=BASE.read_text()
    token="constexpr double stiffness=5000;"
    assert src.count(token)==1
    src=src.replace(token,f"constexpr double stiffness={k};")
    local=d/"local.cpp"
    local.write_text(src)
    exe=d/"sim.exe"
    if not exe.exists():
        cmd=[*FLAGS,rel(local),rel(driver),rel(PLAN),"-o",rel(exe)]
        subprocess.run(cmd,cwd=ROOT,check=True)
        save(d/"manifest.json",dict(k=k,command=cmd,sha={rel(p):sha(p) for p in [
            exe,driver,PLAN,local,DRIVER,BASE,OTHER/"contact_search/history/feb13_vector2D.h",OTHER/"nonpenetration/project.hpp"]}))
    else:
        meta=json.loads((d/"manifest.json").read_text())
        assert all(sha(ROOT/f)==h for f,h in meta["sha"].items())
    return exe


def run(k,scene,v):
    exe=BUILD/str(k)/"sim.exe"
    path=CIRCLE if scene=="circle" else OTHER/f"inputs/71001/video_uturn/scenes/{scene}.scene"
    d=HERE/"runs/71001"/str(k)/scene/v
    meta=d/"run.json"
    if not meta.is_file():
        cmd=[rel(exe),rel(path),v,rel(d),"1800"]
        res=subprocess.run(cmd,cwd=ROOT,text=True,capture_output=True)
        df=pd.read_csv(d/"physics.csv")
        ok=(res.returncode==0 and np.isfinite(df.max_speed).all() and df.max_speed.max()<=8 and df.wall_cross.sum()==0)
        save(meta,dict(k=k,seed=71001,scene=scene,v=v,cmd=cmd,exit=res.returncode,
             stderr=res.stderr,safe=bool(ok),max_speed=float(df.max_speed.max()),wall_cross=int(df.wall_cross.sum()),
             max_pair_depth=float(df.pair_depth.max()),max_wall_depth=float(df.wall_depth.max()),
             binary_sha256=sha(exe),scene_sha256=sha(path)))
    result=json.loads(meta.read_text())
    assert result["binary_sha256"]==sha(exe) and result["scene_sha256"]==sha(path)
    return d,result


def circle(k,v):
    d,meta=run(k,"circle",v)
    info={key:meta[key] for key in ("k","v","safe","max_speed","wall_cross","max_pair_depth","max_wall_depth")}
    info["wall_guard_proposals"]=pd.read_csv(d/"frames.csv").wall_guard.max()
    if not meta["safe"]:return info,[]
    tr=pd.read_csv(d/"trace.csv")
    inds=pd.read_csv(d/"individuals.csv")
    final=inds.loc[inds.arrived==1,"end"].max()
    central=tr[["x","y"]].abs().max(axis=1)<4
    region=tr.loc[central]
    pop=region.groupby("t").size()
    t_peak=pop.idxmax()
    info.update(arrived=inds.arrived.sum(),last_arrival_s=final,peak=pop.max(),t_peak=t_peak,
        censored_at_last=int(((region.t==final)&region.id.isin(inds.loc[inds.arrived==0,"id"])).sum()))
    interest=26 if v=="ca" else 56
    matched=[]
    tr=tr.sort_values(["id","t"])
    tr["speed"]=np.hypot(tr.groupby("id").x.diff(),tr.groupby("id").y.diff())/.1
    for phase,counts in (("rising",pop[pop.index<t_peak]),("falling",pop[pop.index>=t_peak])):
        if counts.empty:continue
        closest=(counts-interest).abs().min()
        for t in counts[(counts-interest).abs()==closest].index:
            pts=tr.loc[(tr.t==t)&(tr[["x","y"]].abs().max(axis=1)<4)]
            if len(pts)<2:continue
            ds=cdist(pts[["x","y"]],pts[["x","y"]]);np.fill_diagonal(ds,np.inf)
            a,b,c,e,f=np.percentile(ds.min(axis=1),[0,10,50,90,100])
            matched.append(dict(k=k,v=v,phase=phase,t=t,n=len(pts),target=interest,exact=closest==0,
                min_m=a,p10_m=b,median_m=c,p90_m=e,max_m=f,speed_median=pts.speed.median(),speed_max=pts.speed.max()))
    return info,matched


def uturn(spec):
    k,scene,v=spec
    d,meta=run(k,scene,v)
    r={key:meta[key] for key in ("k","scene","v","safe","max_speed","wall_cross","max_pair_depth","max_wall_depth")}
    if not meta["safe"]:return r
    a=pd.read_csv(d/"individuals.csv")
    f=pd.read_csv(d/"frames.csv")
    done=a.loc[a.arrived==1]
    q=done.loc[(done.added>50)&(done.end<180)]
    r.update(N=len(q),mean_time_s=(q.end-q.added).mean(),mean_dist_m=q.dist.mean(),mean_slow_s=q.slow.mean(),
             last60=int(((done.end>120)&(done.end<=180)).sum()),last30=int((done.end>150).sum()),
             total_arrived=len(done),in_scene_180=int(f.iloc[-1].n),wall_guard_proposals=int(f.wall_guard.max()))
    return r


if __name__=="__main__":
    summaries=[];matches=[];ranks=[]
    ref=pd.read_csv(SOURCE).query("source=='video_paused' and variant=='std'").iloc[0]
    cols=["p10_m","median_m","p90_m"]
    for k in KS:
        build(k)
        with ThreadPoolExecutor(3) as pool:
            batch=list(pool.map(lambda v:circle(k,v),("ca","std","std05")))
        summaries.extend(r for r,_ in batch)
        matches.extend(row for _,m in batch for row in m)
        pd.DataFrame(summaries).to_csv(HERE/"circle.csv",index=False)
        pd.DataFrame(matches).to_csv(HERE/"density_frames.csv",index=False)
        if not all(r["safe"] for r,_ in batch):break
        chosen=pd.DataFrame(batch[1][1])
        chosen=chosen.loc[(chosen.phase=="falling") & chosen.exact]
        if len(chosen):
            q=chosen[cols].median()
            ranks.append(dict(k=k,exact_frames=len(chosen),**q.to_dict(),
                mean_abs_error_m=float(np.mean(np.abs(q.to_numpy()-ref[cols].astype(float).to_numpy())))))
    ranking=pd.DataFrame(ranks)
    ranking.to_csv(HERE/"ranking.csv",index=False)
    if ranking.empty:raise RuntimeError("No physically valid exact 56-person comparison.")
    best=int(ranking.loc[ranking.mean_abs_error_m.idxmin(),"k"])
    least=ranking.mean_abs_error_m.min()
    adjacent=set(KS[max(0,KS.index(best)-1):KS.index(best)+2])-{best}
    eligible=ranking.loc[ranking.k.isin(adjacent)&(ranking.mean_abs_error_m<=least+.033)]
    finalists=[best]+([int(eligible.loc[eligible.mean_abs_error_m.idxmin(),"k"])] if len(eligible) else [])
    save(HERE/"selection.json",dict(reference={c:float(ref[c]) for c in cols},selected=finalists,criterion="postpeak exact 56, mean absolute error of nearest-neighbor P10/P50/P90"))
    specs=[(k,s,v) for k in finalists for s in ("ut_one","ut_two")
           for v in (("std","std20","streams","streams20") if s=="ut_one" else ("std","std20"))]
    with ThreadPoolExecutor(3) as pool:
        pd.DataFrame(list(pool.map(uturn,specs))).to_csv(HERE/"uturn180.csv",index=False)
