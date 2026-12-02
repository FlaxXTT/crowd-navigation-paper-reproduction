"""Measure center spacing in two paused source panels and matching local occupancies."""
from pathlib import Path
import cv2
import numpy as np
import pandas as pd
from scipy.spatial.distance import cdist

HERE=Path(__file__).resolve().parent
SOURCE=HERE.parent/"inputs/circle_end.png"


def values(xy):
    ds=cdist(xy,xy)
    np.fill_diagonal(ds,np.inf)
    return np.percentile(ds.min(axis=1),[0,10,50,90,100])


if __name__=="__main__":
    im=cv2.imdecode(np.fromfile(SOURCE,dtype=np.uint8),cv2.IMREAD_COLOR)
    rows=[]
    for v,x,n in [("ca",154,26),("std",481,56)]:
        roi=im[214:334,x-60:x+60]
        mask=(roi.max(axis=2)<115).astype(np.uint8)
        _,_,s,c=cv2.connectedComponentsWithStats(mask)
        xy=c[(s[:,4]>=2)&(s[:,4]<28)&(s[:,2]<8)&(s[:,3]<8)]
        assert len(xy)==n
        rows.append(["video_paused",v,"movie",240.,n,*values(xy/15.15)])
        for geom in ("aligned","pixels"):
            tr=pd.read_csv(HERE/f"runs/{geom}/paired/{v}/trace.csv")
            tr=tr.loc[tr[["x","y"]].abs().max(axis=1)<4]
            count=tr.groupby("t").size()
            after=count[count.index>=count.idxmax()]
            nearest=(after-n).abs()
            # Include all postpeak frames with the closest available occupancy.
            for t in nearest[nearest==nearest.min()].index:
                pts=tr.loc[tr.t==t,["x","y"]].to_numpy()
                rows.append(["local_postpeak",v,geom,t,len(pts),*values(pts)])
    pd.DataFrame(rows,columns=["source","variant","geometry","seconds","population","min_m",
                               "p10_m","median_m","p90_m","max_m"]).to_csv(HERE/"matched_density.csv",index=False)
