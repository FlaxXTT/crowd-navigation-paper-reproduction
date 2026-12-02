"""Measure initial rings and early ingress in the 2020 Elsevier supplementary movie."""
import csv
import hashlib
from pathlib import Path

import cv2
import numpy as np

HERE = Path(__file__).resolve().parent
MOVIE = HERE / "mmc1.mp4"
assert hashlib.sha256(MOVIE.read_bytes()).hexdigest() == "f169d4c38809261982b99a1d324e0f1bcd71b03dcba9301d675fd98688814b29"
cap = cv2.VideoCapture(str(MOVIE))


def frame(t):
    cap.set(cv2.CAP_PROP_POS_FRAMES, round(25*t))
    ok, im = cap.read()
    assert ok
    return im


def points(im, box, hue=None, area=(13,90)):
    x,y,w,h = box
    hsv = cv2.cvtColor(im[y:y+h,x:x+w],cv2.COLOR_BGR2HSV)
    mask = hsv[:,:,1] > 90
    if hue:
        mask &= (hsv[:,:,0] >= hue[0]) & (hsv[:,:,0] <= hue[1])
    _,_,stats,centers = cv2.connectedComponentsWithStats(mask.astype("uint8"))
    return centers[(stats[:,4] >= area[0]) & (stats[:,4] <= area[1])] + [x,y]


def save(name, fields, rows):
    with (HERE/name).open("w", encoding="ascii", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(fields)
        writer.writerows(rows)


def circle():
    stats = []
    positions = []
    for label,t,box in [("ca",218,(3,122,302,304)), ("std",218,(331,122,301,304)),
                         ("std05",218,(658,122,300,304)), ("guided",271,(658,151,300,304))]:
        p = points(frame(t),box)
        assert len(p)==80
        origin = p.mean(axis=0)
        d = p-origin
        r = np.linalg.norm(d,axis=1)
        angle = np.degrees(np.arctan2(-d[:,1],d[:,0])) % 360
        scale = np.mean(r[r<120])/7.5
        order = np.lexsort((r>120,np.rint(angle/9).astype(int)%40))
        for ring,sel in (("in",r<120),("out",r>=120)):
            delta=(angle[sel]+4.5)%9-4.5
            stats.append([label,t,*origin,ring,sum(sel),r[sel].mean(),r[sel].std(),
                          np.max(np.abs(delta)),r[sel].mean()/scale])
        if label == "guided":
            for i in order:
                positions.append([int(round(angle[i]/9))%40,"outer" if r[i]>120 else "inner",
                                  *p[i],d[i,0]/scale,-d[i,1]/scale])
    save("circle_ring_fits.csv",["panel","movie_s","cx_px","cy_px","ring","n","radius_px",
                                 "radius_sd_px","max_error_from_9deg","radius_m_inner_anchored"],stats)
    save("circle_pixels.csv",["ray","ring","x_px","y_px","x_m","y_m"],positions)


def entrants():
    samples = []
    for clip,t0,t1,box,lo,hi,scale in [
            ("ca_top",159,165,(83,75,215,159),15,35,797/40),
            ("guided_top",270,278,(6,152,150,121),15,35,604/40),
            ("guided_bottom",270,278,(6,333,150,121),125,175,604/40)]:
        previous = None
        frame(t0-0.04)
        for n in range(t0*25,t1*25):
            ok,im = cap.read()
            assert ok
            p = points(im,box,(lo,hi),(12,100))
            if previous is not None:
                for x,y in p:
                    closest = min((np.hypot(x-px,y-py) for px,py in previous), default=999)
                    # A new component away from previous centers, inside left 6 metres.
                    if closest>8 and x<box[0]+6*scale:
                        samples.append([clip,n,n/25,x,y,(x-box[0])/scale,(y-box[1])/scale,closest])
            previous = p
    save("uturn_first_detections.csv",["clip","frame","movie_s","x_px","y_px","x_from_left_m",
                                       "y_from_arm_top_m","nearest_previous_px"], samples)


if __name__ == "__main__":
    circle()
    entrants()
