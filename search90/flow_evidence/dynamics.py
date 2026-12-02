"""Crossing detections, temporal bend occupancy, and grayscale map registration."""
import csv
import json
from collections import Counter

import cv2
import numpy as np
import pandas as pd
from scipy.spatial.distance import cdist

from check import HERE,ROOT,MOVIE,PANELS,CLIPS,metrics,paper_images,save,W,H

def arm_lane(y):
    # Main pillar rows in the two lanes are at 1/8 and 11/40 of total height.
    level=y if y<.5 else 1-y
    if level>.4: return None,None
    return ('top' if y<.5 else 'bottom'),('outer' if level<.125 else 'middle' if level<.275 else 'inner')

def local_events():
    temporal=[];cross=[]
    for source in ['frozen','raw_video_aligned']:
        h=24 if source=='frozen' else 20
        for scene,v in PANELS:
            data=pd.read_csv(HERE/'replay'/source/(scene+'__'+v)/'temporal.csv')
            data['x']/=40;data['y']=1-data['y']/h
            for sec,f in data.groupby('t'):
                disks=np.zeros((2,80,80),np.uint8)
                for r in f[(f.x>.79)&(f.x<.91)&(f.y>.38)&(f.y<.62)].itertuples():
                    xy=round((r.x-.8)*800*16),round((r.y-.4)*400*16)
                    rad=round(.25/40*800*16),round(.25/h*400*16)
                    cv2.ellipse(disks[r.dir],xy,rad,0,0,360,1,-1,cv2.LINE_8,4)
                total=disks.sum(axis=0)
                fraction=disks/np.maximum(total,1)
                temporal.append(dict(source=source,scene=scene,variant=v,t=sec,
                    throat_fill=np.minimum(total,1).mean(),orange=fraction[0].mean(),purple=fraction[1].mean()))
            for agent,track in data.groupby('id'):
                xy=track[['t','x','y','dir']].to_numpy()
                for i in np.flatnonzero(np.diff(xy[:,1]>.5)):
                    prev,nxt=xy[i],xy[i+1]
                    alpha=(.5-prev[1])/(nxt[1]-prev[1])
                    y=prev[2]+alpha*(nxt[2]-prev[2])
                    arm,lane=arm_lane(y)
                    if arm is None:continue
                    expected=1 if (prev[3]==0)==(arm=='top') else -1
                    if (nxt[1]-prev[1])*expected<=0:continue
                    cross.append(dict(source=source,scene=scene,variant=v,time=prev[0]+alpha,arm=arm,
                               color='orange' if prev[3]==0 else 'purple',lane=lane,y=y))
    save('temporal.csv',temporal)
    return cross

def centers(crop,lo,hi):
    hsv=cv2.cvtColor(crop,cv2.COLOR_BGR2HSV)
    hue,s,v=cv2.split(hsv)
    mask=((hue>=lo)&(hue<=hi)&(s>65)&(v>65)).astype(np.uint8)
    _,_,st,c=cv2.connectedComponentsWithStats(mask)
    sel=(st[:,4]>=12)&(st[:,4]<=100)&(st[:,2]<=15)&(st[:,3]<=15)
    return c[sel]

def movie_events():
    cap=cv2.VideoCapture(str(MOVIE));events=[];walls=[]
    for i,((scene,v),(begin,end)) in enumerate(zip(PANELS,CLIPS)):
        l,t,w,h=(6,152,603,301) if i==5 else (83,75,797,398)
        cap.set(cv2.CAP_PROP_POS_FRAMES,round(begin*25))
        mid=round(w*.5)
        last={};visited={}
        for n in range(round(begin*25),round(end*25)+1):
            ok,img=cap.read();assert ok
            crop=img[t:t+h,l:l+w]
            if n==round(begin*25):
                g=cv2.cvtColor(crop,cv2.COLOR_BGR2HSV);s0,g0=g[:,:,1],g[:,:,2]
                g=((s0<28)&(g0>165)&(g0<216)).astype(np.uint8)
                _,_,st,c=cv2.connectedComponentsWithStats(g)
                for box,center in zip(st,c):
                    if .017*w<box[2]<.034*w and .035*h<box[3]<.12*h and box[4]>.8*box[2]*box[3]:
                        walls.append(dict(scene=scene,variant=v,x=center[0]/w,y=center[1]/h,w=box[2]/w,h=box[3]/h))
            for color,(lo,hi) in [('orange',(12,37)),('purple',(133,174))]:
                if color=='purple' and scene=='ut_one': continue
                cur=centers(crop[:,mid-32:mid+33],lo,hi)
                prev=last.get(color,[]);last[color]=cur
                if not len(prev) or not len(cur): continue
                ds=cdist(prev,cur);k=ds.argmin(axis=1);back=ds.argmin(axis=0)
                for j,a in enumerate(prev):
                    b=cur[k[j]]
                    if back[k[j]]!=j or ds[j,k[j]]>8 or (a[0]>32)==(b[0]>32):continue
                    z=(32-a[0])/(b[0]-a[0]);y=(a[1]+z*(b[1]-a[1]))/h
                    arm,lane=arm_lane(y)
                    if not arm:continue
                    expected=1 if (color=='orange')==(arm=='top') else -1
                    if (b[0]-a[0])*expected<=0:continue
                    key=color,arm
                    if any(n-old<4 and abs(y-pos)*h<7 for old,pos in visited.get(key,[])):continue
                    visited.setdefault(key,[]).append((n,y))
                    events.append(dict(source='movie',scene=scene,variant=v,time=(n-1+z)/25,arm=arm,color=color,lane=lane,y=y))
    cap.release();save('walls.csv',walls)
    return events

def main():
    records=local_events()+movie_events()
    save('crossings.csv',records)
    df=pd.DataFrame(records)
    df.groupby(['source','scene','variant','arm','color','lane']).size().rename('detected_crossings').to_csv(HERE/'crossing_summary.csv')
    data=pd.read_csv(HERE/'temporal.csv')
    video=pd.read_csv(HERE/'video.csv').rename(columns={'time':'t'})
    cases=[]
    for name,frames,step,n in [('movie',video,.4,3),('simulation',data,1,3)]:
        for (source,scene,v),f in frames.groupby(['source','scene','variant']):
            if scene!='ut_two':continue
            for lim in [.15,.25,.35]:
                good=(f.throat_fill>=lim).to_numpy()
                runs=np.convolve(good.astype(int),np.ones(n,dtype=int),'valid')
                valid=np.flatnonzero(runs==n)
                cases.append(dict(source=source,scene=scene,variant=v,threshold=lim,
                                  sample_step=step,required_samples=n,first_observed_at=float(f.t.iloc[valid[0]]) if len(valid) else None,
                                  already_at_first_sample=bool(len(valid) and valid[0]==0)))
    save('onset_sensitivity.csv',cases)

if __name__=='__main__':main()
