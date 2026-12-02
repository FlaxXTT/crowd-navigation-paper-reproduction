"""Measure outcome frames separately from the Circle input generator."""
import csv
import cv2
import numpy as np
from scipy.optimize import linear_sum_assignment
from scipy.spatial.distance import cdist
from video_measure import HERE,frame,points


def arrows(im,box,threshold):
    x,y,w,h=box
    m=(im[y:y+h,x:x+w].max(axis=2)<threshold).astype("uint8")
    _,_,stats,c=cv2.connectedComponentsWithStats(m)
    keep=(stats[:,4]>=2)&(stats[:,4]<28)&(stats[:,2]<8)&(stats[:,3]<8)
    return c[keep]+[x,y]


def hue(im,p):
    x,y=np.round(p).astype(int)
    win=im[y-3:y+4,x-3:x+4]
    hsv=cv2.cvtColor(win,cv2.COLOR_BGR2HSV)
    mask=(hsv[:,:,1]>120)&(hsv[:,:,2]>130)
    values=hsv[:,:,0][mask]*1.
    if len(values)<3:return np.nan
    return np.angle(np.mean(np.exp(1j*values*np.pi/90)))*90/np.pi%180


if __name__=="__main__":
    im=frame(240.)
    with (HERE/"circle_center_counts.csv").open("w",newline="") as f:
        w=csv.writer(f)
        w.writerow(["movie_s","mode","panel_status","max_rgb_threshold","central_120px_square_markers"])
        for threshold in (105,115,125):
            for center,panel,status in [(154,"ca","paused"),(481,"std","paused"),(809,"std05","still playing")]:
                w.writerow([240.,panel,status,threshold,len(arrows(im,(center-60,214,120,120),threshold))])
    a,b=frame(271),frame(279.5)
    box=(658,151,300,304)
    start=points(a,box)
    center=start.mean(axis=0)
    target=2*center-start
    end=arrows(b,box,115)
    d=cdist(target,end)
    start_h=np.array([hue(a,p) for p in start])
    end_h=np.array([hue(b,p) for p in end])
    hd=np.abs((start_h[:,None]-end_h+90)%180-90)
    valid=(d<10)&(hd<=9)
    # Match each arrow at most once, allow a missing match if title obscures it.
    cost=np.hstack([np.where(valid,d,9999.),np.full((len(start),len(start)),100.)])
    ii,jj=linear_sum_assignment(cost)
    with (HERE/"circle_end_slots.csv").open("w",newline="") as f:
        w=csv.writer(f)
        w.writerow(["start_x","start_y","start_hue","ring","antipodal_slot_x","antipodal_slot_y",
                    "matched_glyph_x","matched_glyph_y","pixel_error","hue_error_opencv"])
        for i,j in zip(ii,jj):
            ring="in" if np.linalg.norm(start[i]-center)<120 else "out"
            vals=[*end[j],d[i,j],hd[i,j]] if j<len(end) else [""]*4
            w.writerow([*start[i],start_h[i],ring,*target[i],*vals])
