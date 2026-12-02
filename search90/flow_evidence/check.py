"""Measure normalized visible orange/purple occupancy in paper, film and simulation."""
import argparse
import csv
import hashlib
import json
from pathlib import Path

import cv2
import fitz
import numpy as np

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
PAPER=ROOT/'paper.pdf'
MOVIE=ROOT/'search90/inputs/mmc1.mp4'
W,H=400,200
PANELS=[('ut_one','ca'),('ut_one','std'),('ut_one','std20'),
        ('ut_two','std'),('ut_two','std20'),('ut_guide','std')]
CLIPS=[(159.5,167.5),(169,177),(178,186),(192,200.2),(201,208.5),(274,280.5)]

def save(name,rows):
    if not rows: return
    with (HERE/name).open('w',newline='',encoding='utf-8') as f:
        writer=csv.DictWriter(f,fieldnames=rows[0])
        writer.writeheader()
        writer.writerows(rows)

def segment(img):
    hsv=cv2.cvtColor(img,cv2.COLOR_BGR2HSV)
    hue,sat,val=cv2.split(hsv)
    masks=[(sat>=70)&(val>=65)&(hue>=lo)&(hue<=hi) for lo,hi in [(12,37),(133,174)]]
    return np.array([cv2.resize(m.astype('float32'),(W,H),interpolation=cv2.INTER_AREA) for m in masks])

def metrics(mask,cut=.75):
    occ=mask.sum(axis=0)
    def frac(a,b):
        return float(a/b) if b>0 else None
    x=int(round(W*cut))
    bend=mask[:,int(.4*H):int(.6*H),int(.8*W):int(.9*W)]
    result=dict(left_inlet=frac(occ[:int(.4*H),:int(.32*W)].sum(),occ.sum()),
        right=frac(occ[:,x:].sum(),occ.sum()),right_orange=frac(mask[0,:,x:].sum(),mask[0].sum()),
        right_purple=frac(mask[1,:,x:].sum(),mask[1].sum()),throat_fill=float(bend.sum(0).mean()),
        throat_orange=float(bend[0].mean()),throat_purple=float(bend[1].mean()))
    widths=[];gaps=[];overlap=[]
    for arm in [mask[:,:int(.4*H),:][:,::-1,:],mask[:,int(.6*H):,:]]:
        hist=arm[:,:,int(.2*W):int(.75*W)].sum(axis=2)
        depth=(np.arange(hist.shape[1])+.5)/hist.shape[1]
        total=hist.sum(axis=0)
        if total.sum():
            cdf=np.cumsum(total)/total.sum()
            widths.append(float(np.interp(.9,cdf,depth)-np.interp(.1,cdf,depth)))
        if np.all(hist.sum(axis=1)>0):
            hist=hist/hist.sum(axis=1)[:,None]
            gaps.append(float((hist[1]-hist[0])@depth))
            d=hist.reshape((2,8,-1)).sum(axis=2)
            overlap.append(float(d.min(axis=0).sum()))
    result.update(width=np.mean(widths) if len(widths)==2 else None,
        purple_minus_orange_depth=np.mean(gaps) if len(gaps)==2 else None,
        arm_overlap=np.mean(overlap) if len(overlap)==2 else None)
    grid=mask.reshape(2,4,H//4,8,W//8).sum(axis=(2,4))
    result['map_overlap']=float((grid/grid.sum(axis=(1,2))[:,None,None]).min(axis=0).sum()) if np.all(grid.sum(axis=(1,2))) else None
    return result

def paper_images():
    pdf=fitz.open(PAPER)
    out=[]
    for num,ref in [(7,152),(8,154)]:
        image=pdf.extract_image(ref)['image']
        src=cv2.imdecode(np.frombuffer(image,np.uint8),cv2.IMREAD_COLOR)
        for left in [2,693,1384]:
            out.append(src[2:335,left:left+664])
    return out

def traced(raw,inputs,scene,variant):
    rings=json.loads((inputs/(scene+'.json')).read_text())['rings']
    extent=np.max(rings[0],axis=0)
    factor=2
    circles=np.zeros((2,H*factor,W*factor),'uint8')
    with (raw/(scene+'__'+variant)/'trace.csv').open(newline='') as f:
        people=[r for r in csv.DictReader(f) if float(r['t'])==120 and not int(r['arrived'])]
    for r in people:
        x,y=float(r['x'])/extent[0],1-float(r['y'])/extent[1]
        center=(round(x*W*factor*16),round(y*H*factor*16))
        rad=(round(.25/extent[0]*W*factor*16),round(.25/extent[1]*H*factor*16))
        cv2.ellipse(circles[int(r['direction'])],center,rad,0,0,360,255,-1,cv2.LINE_8,4)
    areas=circles.astype('float32')/255
    areas/=np.maximum(areas.sum(axis=0),1)
    return np.array([cv2.resize(m,(W,H),interpolation=cv2.INTER_AREA) for m in areas]),len(people)

def record(source,scene,var,t,mask,n=None):
    if scene=='ut_one':
        mask=mask.copy()
        mask[1]=0
    row=dict(source=source,scene=scene,variant=var,time=t,trace_n=n,**metrics(mask))
    row.update(right_070=metrics(mask,.70)['right'],right_080=metrics(mask,.80)['right'])
    return row

def checks(rows):
    by={(r['scene'],r['variant']):r for r in rows}
    ca,std,enh,base,plus,guided=[by[k] for k in PANELS]
    return dict(fig7_inlet=ca['left_inlet']>0.5,fig7_wider=bool(enh['width']>std['width']),
                fig8_bend=base['right']>plus['right'],guidance_lanes=bool(guided['purple_minus_orange_depth']>0 and guided['arm_overlap']<plus['arm_overlap']))

def image_signature(mask):
    pieces=[]
    for ch in mask:
        z=cv2.GaussianBlur(ch,(0,0),1.5)
        z=cv2.resize(z,(200,100),interpolation=cv2.INTER_AREA)
        z=z-np.mean(z)
        pieces.append(z.reshape(-1)/max(np.linalg.norm(z),1e-8))
    return np.stack(pieces)

def movie():
    if hashlib.sha256(MOVIE.read_bytes()).hexdigest()!='f169d4c38809261982b99a1d324e0f1bcd71b03dcba9301d675fd98688814b29':
        raise ValueError('Unknown movie')
    cap=cv2.VideoCapture(str(MOVIE)); images=paper_images()
    refs=np.array([image_signature(segment(im)) for im in images])
    def body_pattern(seg):
        seg=seg.copy()
        seg[:,:,int(.65*W):]=0
        return image_signature(seg)
    outer_refs=np.array([body_pattern(segment(im)) for im in images])
    rows=[];fits=[]
    for i,((scene,var),(start,end)) in enumerate(zip(PANELS,CLIPS)):
        l,t,w,h=(6,152,603,301) if i==5 else (83,75,797,398)
        cap.set(cv2.CAP_PROP_POS_FRAMES,round(start*25))
        for frame in range(round(start*25),round(end*25)+1):
            ok,im=cap.read()
            if not ok: raise EOFError(frame)
            if (frame-round(start*25))%2: continue
            seg=segment(im[t:t+h,l:l+w])
            if (frame-round(start*25))%10==0:
                rows.append(record('movie',scene,var,frame/25,seg))
            v=image_signature(seg)
            sim=(refs*v[None,:,:]).sum(axis=2)
            far=(outer_refs[i]*body_pattern(seg)).sum(axis=1)
            active=[0] if i<3 else [0,1]
            fits.append(dict(scene=scene,variant=var,frame=frame,movie_s=frame/25,
                       orange=float(sim[i,0]),purple=float(sim[i,1]) if i>=3 else None,
                       score=float(sim[i,active].mean()),far_orange=float(far[0]),far_purple=float(far[1]) if i>=3 else None,
                       other_best=max(float(sim[j,active].mean()) for j in range(6) if j!=i)))
    cap.release()
    save('video.csv',rows);save('alignment.csv',fits)
    return rows

def local(label,raw,scenes):
    out=[]
    for d in sorted(raw.glob('ut*__*')):
        if not (d/'trace.csv').is_file(): continue
        scene,var=d.name.split('__')
        seg,n=traced(raw,scenes,scene,var)
        out.append(record(label,scene,var,120,seg,n))
    return out

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--raw',type=Path);p.add_argument('--scenes',type=Path);p.add_argument('--label',default='candidate')
    args=p.parse_args()
    if args.raw:
        result=local(args.label,args.raw,args.scenes)
        save(args.label+'_spatial.csv',result)
        print(json.dumps(checks(result)));return
    paper=[record('paper',*k,120,segment(im)) for k,im in zip(PANELS,paper_images())]
    frozen=local('frozen',ROOT/'runs/blind/raw',ROOT/'experiment/scenes')
    d=ROOT/'search90/study/raw_video_aligned/20201203'
    aligned=local('raw_video_aligned',d/'raw',d/'inputs/scenes')
    save('snapshots.csv',paper+frozen+aligned)
    out={group[0]['source']:checks(group) for group in (paper,frozen,aligned)}
    (HERE/'checks.json').write_text(json.dumps(out,indent=2))
    movie()

if __name__=='__main__':
    main()
