"""Recover the reference measurements directly from the submitted PDF and movie."""
import csv
import hashlib
import json
from pathlib import Path
import cv2
import fitz
import numpy as np

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
MOVIE=ROOT/"search90/inputs/mmc1.mp4"


def image(pdf,x):
    return cv2.imdecode(np.frombuffer(pdf.extract_image(x)["image"],np.uint8),1)


def annotations(im,t,initial):
    # Ball centers on the opening shot. On the moving shot, use the dark body arrow
    # and a saturated color neighborhood to exclude translucent paths and titles.
    x,y,w,h=(658,151,300,304)
    region=im[y:y+h,x:x+w]
    hsv=cv2.cvtColor(region,cv2.COLOR_BGR2HSV)
    binary=(hsv[:,:,1]>90) if initial else (region.max(axis=2)<115)
    _,_,s,c=cv2.connectedComponentsWithStats(binary.astype("uint8"))
    if initial: keep=(s[:,4]>=13)&(s[:,4]<=90)
    else:keep=(s[:,4]>=2)&(s[:,4]<28)&(s[:,2]<8)&(s[:,3]<8)
    out=[]
    for u,v in c[keep]:
        a,b=round(u),round(v)
        if a<4 or b<4 or a+4>=w or b+4>=h:continue
        z=hsv[b-3:b+4,a-3:a+4]
        colors=z[:,:,0][(z[:,:,1]>125)&(z[:,:,2]>135)].astype(float)
        if len(colors)<5:continue
        col=(np.angle(np.mean(np.exp(1j*colors*np.pi/90)))*90/np.pi)%180
        out.append([x+u,y+v,col])
    return np.array(out)


def circle_video():
    cap=cv2.VideoCapture(str(MOVIE))
    def grab(t):
        cap.set(cv2.CAP_PROP_POS_FRAMES,round(25*t))
        ok,im=cap.read()
        assert ok
        return annotations(im,t,t==271)
    start,mid=grab(271),grab(275)
    assert len(start)==80
    center=start[:,:2].mean(axis=0)
    def polar(p):
        return np.degrees(np.arctan2(center[1]-p[:,1],p[:,0]-center[0]))%360
    phase=polar(start);rad=np.linalg.norm(start[:,:2]-center,axis=1);mphase=polar(mid)
    rows=[]
    for i,(x,y,h) in enumerate(mid):
        if np.linalg.norm([x-center[0],y-center[1]])>110:continue
        delta=np.abs((start[:,2]-h+90)%180-90)
        matches=np.flatnonzero(delta<=4.5) # One nominal hue step over the 40 sectors.
        if not len(matches):continue
        moves=(mphase[i]-phase[matches]+180)%360-180
        rings=set("inner" if rad[j]<120 else "outer" for j in matches)
        rows.append(dict(x=x,y=y,hue=h,n_initial_candidates=len(matches),rings="|".join(sorted(rings)),
                         min_signed_deg=moves.min(),max_signed_deg=moves.max()))
    with (HERE/"direction_video.csv").open("w",newline="") as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
    assert all(r["min_signed_deg"]>0 for r in rows)
    # Unwrap each visible color cohort independently across the movie. These
    # are color sectors; the two same-color people cannot be uniquely identified.
    cap.set(cv2.CAP_PROP_POS_FRAMES,round(271*25))
    ray_id=np.rint(phase/9).astype(int)%40
    last_phase={k:0. for k in range(40)}
    last_frame={k:round(271*25) for k in range(40)}
    temporal=[]
    for fidx in range(round(271*25),round(279.52*25)+1):
        ok,im=cap.read();assert ok
        if (fidx-round(271*25))%3:continue
        markers=annotations(im,fidx/25,False)
        grouped={k:[] for k in range(40)}
        for j,(x,y,h) in enumerate(markers):
            if y<189 or np.linalg.norm([x-center[0],y-center[1]])>133:continue
            candidates=np.flatnonzero(np.abs((start[:,2]-h+90)%180-90)<=3.)
            ang=np.degrees(np.arctan2(center[1]-y,x-center[0]))
            for k in np.unique(ray_id[candidates]):
                wrapped=(ang-9*k+180)%360-180
                grouped[k].append(last_phase[k]+((wrapped-last_phase[k]+180)%360-180))
        for k,angles in grouped.items():
            if not angles:continue
            mid_phase=float(np.median(angles))
            temporal.append(dict(movie_s=fidx/25,ray=k,t_since_previous=(fidx-last_frame[k])/25,
                phase_step=mid_phase-last_phase[k],low_deg=min(angles),median_deg=mid_phase,high_deg=max(angles)))
            last_phase[k]=mid_phase;last_frame[k]=fidx
    with (HERE/"direction_over_time.csv").open("w",newline="") as f:
        w=csv.DictWriter(f,fieldnames=list(temporal[0]));w.writeheader();w.writerows(temporal)
    return dict(initial_n=len(start),initial_inner=int((rad<120).sum()),initial_outer=int((rad>=120).sum()),
                middle_high_confidence_markers=len(rows),positive_all_possible_hue_matches=True,
                min_angle_deg=min(r["min_signed_deg"] for r in rows),max_angle_deg=max(r["max_signed_deg"] for r in rows),
                with_both_rings=sum(r["rings"]=="inner|outer" for r in rows),center_px=center.tolist(),rotation_sign=1,
                temporal_envelope_deg=[min(r["low_deg"] for r in temporal),max(r["high_deg"] for r in temporal)],
                temporal_peak_step=max(abs(r["phase_step"]) for r in temporal),
                temporal_max_gap_s=max(r["t_since_previous"] for r in temporal),
                last_visible_median_by_ray_range=[min(last_phase.values()),max(last_phase.values())])


def main():
    paper=ROOT/"paper.pdf";pdf=fitz.open(paper)
    pic=image(pdf,132);plate=image(pdf,165)
    assert pic.shape[:2]==(457,2050) and plate.shape[:2]==(554,2050)
    # Bounds from grayscale outer rules (horizontal rows 2/3,399/400, vertical columns 1384/85,2047).
    gray=cv2.cvtColor(pic,cv2.COLOR_BGR2GRAY)
    panels=[]
    for threshold in (45,60,75,90):
        _,_,st,_=cv2.connectedComponentsWithStats((gray[:410,1380:]<threshold).astype("uint8"))
        boxes=sorted((s[0]+1380,s[1],s[2],s[3]) for s in st if 23<=s[2]<=27 and 23<=s[3]<=27)
        assert len(boxes)==4
        panels.append(np.array([[x+(w-1)/2,y+(h-1)/2] for x,y,w,h in boxes]))
    xy=np.median(panels,axis=0)
    bx,by,tx,ty=1384.5,399.5,2047.,2.5
    normalized=(xy-[bx,by])/[tx-bx,ty-by]
    old=np.array([[(x-1033)/495,(299-y)/297] for x,y in [(1121,92),(1164,207),(1213,205),(1455,185)]])
    delta=np.linalg.norm((normalized-old)*[1.,15/25],axis=1)
    # Exact native image panel d. Ignore two pixels next to idealized marker boundaries.
    yy,xx=np.indices(plate.shape[:2])
    core=((xx>1788)&(xx<1812)&(yy>190)&(yy<311))|((yy>238)&(yy<262)&(xx>1740)&(xx<1861))
    chroma=np.ptp(plate.astype(int),axis=2)
    out=dict(paper_sha=hashlib.sha256(paper.read_bytes()).hexdigest(),video_sha=hashlib.sha256(MOVIE.read_bytes()).hexdigest(),
             figure6=dict(bounds_px=[bx,by,tx,ty],centers_px=xy.tolist(),normalized_bottom_left=normalized.tolist(),
                          max_threshold_center_shift_px=float(np.max(np.abs(np.array(panels)-xy))),
                          old_difference_in_25m_widths=delta.tolist()),
             figure9=dict(panel="d",native_px=[2050,554],cross_core_n=int(core.sum()),chroma_gt20=int((chroma[core]>20).sum()),
                          max_chroma=int(chroma[core].max()),square_px=49,square_m=2),movie=circle_video())
    (HERE/"reference.json").write_text(json.dumps(out,indent=2))


if __name__=="__main__":main()
