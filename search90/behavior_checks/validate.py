"""Check signs, strict interior, ordered missing events and translated/scaled Demo geometry."""
from pathlib import Path
import json
import tempfile
import numpy as np
import pandas as pd
from check import HERE,REF,intersects,classify_guided,demo


def write_synthetic(folder,clockwise=False,extra=False):
    raw=folder/"raw";scenes=folder/"scenes"
    p=raw/"circle_guide__std";p.mkdir(parents=True,exist_ok=True);scenes.mkdir(exist_ok=True)
    rect=lambda l,b,r,t:[[l,b],[r,b],[r,t],[l,t]]
    rings=[rect(-10,-10,10,10)]+[rect(x-1,y-1,x+1,y+1) for x in (-1.5,1.5) for y in (-1.5,1.5)]
    (scenes/"circle_guide.json").write_text(json.dumps(dict(rings=rings,guide=[1,2,3,4])))
    records=[]
    for i in range(80):
        a=np.pi*2*(i//2)/40;r=7.5+.9*(i%2)
        theta=a+np.linspace(0,-np.pi if clockwise else 3*np.pi if extra else np.pi,201)
        records.extend(dict(t=k/10,id=i,x=r*np.cos(v),y=r*np.sin(v)) for k,v in enumerate(theta))
    pd.DataFrame(records).to_csv(p/"trace.csv",index=False)
    pd.DataFrame([dict(id=i,added=0,end=20,arrived=1) for i in range(80)]).to_csv(p/"individuals.csv",index=False)
    return raw,scenes


if __name__=="__main__":
    rect=[(-.5,.5),(-2.5,2.5)]
    assert intersects(np.array([[-2.,0],[2.,0]]),rect)
    assert not intersects(np.array([[-2.,2.5],[2.,2.5]]),rect)
    with tempfile.TemporaryDirectory(dir=HERE) as temp:
        folder=Path(temp)
        raw,scenes=write_synthetic(folder)
        assert classify_guided(raw,scenes)[0]["status"]=="pass"
        write_synthetic(folder,True)
        assert classify_guided(raw,scenes)[0]["status"]=="fail"
        write_synthetic(folder,extra=True)
        extra=classify_guided(raw,scenes)[0]
        assert extra["status"]=="fail" and extra["complete_extra_revolution"]==80 and extra["complete_wrong_direction"]==0
        df=pd.read_csv(raw/"circle_guide__std/individuals.csv").iloc[:-1]
        write_synthetic(folder)
        df.to_csv(raw/"circle_guide__std/individuals.csv",index=False)
        assert classify_guided(raw,scenes)[0]["status"]=="unknown"
        d=raw/"demo__std20";d.mkdir()
        ring=[[10,30],[60,30],[60,40],[10,40]] # non-paper aspect, width=50m.
        (scenes/"demo.json").write_text(json.dumps(dict(rings=[ring])))
        target=np.array(REF["figure6"]["normalized_bottom_left"])*[50,10]+[10,30]
        records=[dict(id=0,t=i,x=x+(2.49 if i==1 else 2.51 if i==2 else 0),y=y,kind="path_change")
                 for i,(x,y) in enumerate(target[:3])]
        pd.DataFrame(records).to_csv(d/"events.csv",index=False)
        summary,events=demo(raw,scenes)
        assert summary["ordered_hits"]==2 and not summary["count_is_four"] and [r["hit"] for r in events]==[True,True,False,False]
    print("7 checks passed")
