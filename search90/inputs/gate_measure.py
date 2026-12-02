"""Measure direction-specific entry/exit events in continuous movie shots."""
import csv
from pathlib import Path
import cv2
import numpy as np
from video_measure import HERE,cap


def components(im,box,hue,amin,amax):
    x,y,w,h=box
    hsv=cv2.cvtColor(im[y:y+h,x:x+w],cv2.COLOR_BGR2HSV)
    mask=((hsv[:,:,1]>42)&(hsv[:,:,0]>=hue[0])&(hsv[:,:,0]<=hue[1])).astype('uint8')
    mask=cv2.morphologyEx(mask,cv2.MORPH_CLOSE,np.ones((3,3),'uint8'))
    _,_,st,c=cv2.connectedComponentsWithStats(mask)
    return c[(st[:,4]>=amin)&(st[:,4]<=amax)]+[x,y]


def distance(a,p):
    return np.linalg.norm(a-p,axis=1) if len(a) else np.array([999.])


def measure(clip,t0,t1,boxes):
    cap.set(cv2.CAP_PROP_POS_FRAMES,round(t0*25))
    series={k:[] for k in boxes}
    for n in range(round(t0*25),round(t1*25)):
        ok,im=cap.read()
        assert ok
        for k,(box,hue,area) in boxes.items():
            series[k].append(components(im,box,hue,*area))
    rows=[]
    for k,data in series.items():
        for i in range(2,len(data)-2):
            for point in data[i]:
                if sum(distance(data[i],point)<9)>1:
                    continue
                for step,event in ((1,"appear"),(-1,"disappear")):
                    near,near2=data[i+step],data[i+step*2]
                    prev=data[i-step]
                    if min(distance(prev,point))>8 and min(distance(data[i-step*2],point))>7 and len(near) and len(near2):
                        match=near[np.argmin(distance(near,point))]
                        follow=near2[np.argmin(distance(near2,match))]
                        if np.linalg.norm(match-point)<8 and np.linalg.norm(follow-match)<8:
                            rows.append([clip,k,event,round(t0*25)+i,(round(t0*25)+i)/25,
                                         *point,*((follow-point)*step/2)])
    return rows


if __name__=="__main__":
    rows=[]
    # Beginning after the final cross-fade excludes existing agents materializing at the cut.
    for clip,t0,t1 in [("guided",273,281)]:
        rows += measure(clip,t0,t1,{
            f"{arm}_{color}":((7,y,150,120),hue,(15,100) if color=="orange" else (15,53))
            for arm,y in (("top",152),("bottom",333))
            for color,hue in (("orange",(12,38)),("purple",(128,174)))})
    for clip,t0,t1 in [("demo_ca",126.8,132.5),("demo_std",133.4,139.4),
                        ("demo_strategy",140.5,152.0)]:
        rows += measure(clip,t0,t1,{
            "cyan1":((156,341,652,39),(80,102),(38,200)),
            "cyan2":((156,381,652,44),(80,102),(38,200)),
            "yellow":((156,432,652,37),(12,38),(38,200))})
    with (HERE/"gate_events.csv").open("w",newline="") as stream:
        w=csv.writer(stream)
        w.writerow(["clip","type","event","frame","movie_s","x_px","y_px","dx_px_per_frame","dy_px_per_frame"])
        w.writerows(rows)
