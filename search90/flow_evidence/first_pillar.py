"""Track isolated orange centers for 0.8 simulated seconds in the top arm."""
import cv2
import numpy as np
import pandas as pd
from scipy.spatial.distance import cdist
from check import MOVIE,CLIPS,HERE,save
from dynamics import centers


def area(x,y):
    if y>=.4:return None
    if .07<=x<.17:return 'upstream'
    if .21<=x<.34:return 'first_pillar'
    return None

def movie():
    rows=[]
    for var,(begin,end) in zip(['std','std20'],CLIPS[1:3]):
        cap=cv2.VideoCapture(str(MOVIE))
        cap.set(cv2.CAP_PROP_POS_FRAMES,round(begin*25))
        l,t,w,h=83,75,797,398
        # Six consecutive frames cover 0.2 movie seconds, or 0.8 simulated
        # seconds by the printed x4 indicator. Sample non-overlapping windows.
        history=[]
        for n in range(round(begin*25),round(end*25)+1):
            ok,img=cap.read();assert ok
            p=centers(img[t:t+int(h*.4),l:l+int(w*.38)],12,37)
            history.append(p)
            if len(history)<6:continue
            start=history[0]
            tracks=np.arange(len(start))
            for a,b in zip(history,history[1:]):
                if not len(b) or not len(a): tracks[:]=-1;break
                ds=cdist(a,b);best=ds.argmin(axis=1);back=ds.argmin(axis=0)
                for j,idx in enumerate(tracks):
                    if idx<0:continue
                    k=best[idx]
                    if ds[idx,k]>7 or back[k]!=idx or np.count_nonzero(ds[idx,:]<7)>1 or np.count_nonzero(ds[:,k]<7)>1:tracks[j]=-1
                    else:tracks[j]=k
            for j,k in enumerate(tracks):
                if k<0:continue
                first,last=start[j],history[-1][k];pos=(first+last)*.5
                region=area(pos[0]/w,pos[1]/h)
                if region:
                    v=np.linalg.norm(last-first)/(w/40)/.8
                    rows.append(dict(source='movie',variant=var,region=region,t=(n-2.5)/25,speed=v))
            history=[]
        cap.release()
    return rows

def local():
    rows=[]
    for model,h in [('frozen',24),('raw_video_aligned',20)]:
        for var in ['std','std20']:
            obs=pd.read_csv(HERE/'replay'/model/('ut_one__'+var)/'temporal.csv')
            for _,g in obs.groupby('id'):
                xy=g[['x','y','t']].to_numpy()
                for first,last in zip(xy,xy[1:]):
                    pos=(first+last)*.5
                    region=area(pos[0]/40,1-pos[1]/h)
                    if region:
                        rows.append(dict(source=model,variant=var,region=region,t=pos[2],speed=np.linalg.norm(last[:2]-first[:2])))
    return rows

if __name__=='__main__':
    rows=movie()+local()
    save('pillar_samples.csv',rows)
    data=pd.DataFrame(rows)
    data.groupby(['source','variant','region']).speed.agg(samples='size',median='median',q10=lambda s:s.quantile(.1),slow_fraction=lambda s:(s<.5).mean()).to_csv(HERE/'pillar_speeds.csv')
