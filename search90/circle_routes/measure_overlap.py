"""Inspect body overlap in the source-sized central square and compare two contact stiffnesses."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import subprocess
import numpy as np
import pandas as pd
from scipy.spatial.distance import pdist

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]


def inspect(case,override=None):
    geo,v,k=case
    raw=HERE/"runs"/geo/"paired"/v if k==2000 else HERE/"contact"/geo/v
    if override is not None:
        raw=override
    if k==5000 and not (raw/"trace.csv").is_file():
        binary=ROOT/"search90/contact_search/build/k5000/sim.exe"
        src=HERE/"inputs"/geo/"paired/scenes/circle.scene"
        subprocess.run([str(binary),str(src.relative_to(ROOT)),v,str(raw.relative_to(ROOT))],cwd=ROOT,check=True,capture_output=True)
    trace=pd.read_csv(raw/"trace.csv")
    inds=pd.read_csv(raw/"individuals.csv")
    region=trace.loc[trace[["x","y"]].abs().max(axis=1)<4]
    wall_ids=set()
    peer_ids=set()
    deep_wall=0
    deep_peer=0
    max_wall=0.
    max_peer=0.
    n_center=0
    for t,g in region.groupby("t"):
        ids=g.id.to_numpy()
        pts=g[["x","y"]].to_numpy()
        n_center=max(n_center,len(pts))
        # Four symmetric squares centered at (+/-1.5,+/-1.5), half-side 1 m.
        d=np.abs(np.abs(pts)-1.5)-1.
        signed=np.linalg.norm(np.maximum(d,0),axis=1) + np.minimum(d.max(axis=1),0)
        depth=.25-signed
        wall_ids.update(ids[depth>.05])
        max_wall=max(max_wall,max(depth))
        deep_wall+=sum(depth>.05)
        if len(pts)<2:continue
        i,j=np.triu_indices(len(pts),1)
        over=.5-pdist(pts)
        hh=over>.05
        peer_ids.update(ids[i[hh]])
        peer_ids.update(ids[j[hh]])
        max_peer=max(max_peer,max(over))
        deep_peer+=sum(hh)
    final=inds.loc[inds.arrived==1,"end"].max()
    return dict(geometry=geo,variant=v,stiffness_N_m=k,arrived=inds.arrived.sum(),last_arrival_s=final,
        max_center_square_population=n_center,central_at_last_arrival=((region.t==final)&region.id.isin(inds.loc[inds.arrived==0,"id"])).sum(),
        agents_overlapping_peers_by_5cm=len(peer_ids),max_pair_overlap_m=max_peer,pair_frames_over5cm=deep_peer,
        agents_overlapping_pillars_by_5cm=len(wall_ids),max_wall_overlap_m=max_wall,wall_agent_frames_over5cm=deep_wall)


if __name__=="__main__":
    cases=[(g,v,k) for g in ("aligned","pixels") for v in ("ca","std","std05") for k in (2000,5000)]
    with ThreadPoolExecutor(4) as pool:
        pd.DataFrame(list(pool.map(inspect,cases))).to_csv(HERE/"compression.csv",index=False)
