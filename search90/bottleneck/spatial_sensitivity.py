"""Test how segmentation and the straight-arm boundary affect the published downstream-color measure."""
from pathlib import Path
import runpy
import sys
import cv2
import numpy as np
DIR=Path(__file__).resolve().parent
sys.path.insert(0,str(DIR.parent))
from trial import HERE,csv_out


def main():
    check=runpy.run_path(str(HERE/'flow_evidence/check.py'))
    imgs=check['paper_images']();out=[]
    for v,num in [('std',3),('std20',4)]:
        hsv=cv2.cvtColor(imgs[num],cv2.COLOR_BGR2HSV);h,s,b=cv2.split(hsv)
        for saturation in (55,70,90,110):
            for value in (45,65,85):
                masks=np.array([cv2.resize(((h>=lo)&(h<=hi)&(s>=saturation)&(b>=value)).astype('float32'),(400,200),interpolation=cv2.INTER_AREA)
                    for lo,hi in ((12,37),(133,174))])
                for edge in (.79,.8,.81):
                    for height in (.39,.4):
                        nx,ny=round(400*edge),round(200*height)
                        top=masks[:,:ny,:nx].sum(axis=(1,2));bottom=masks[:,-ny:,:nx].sum(axis=(1,2))
                        out.append(dict(variant=v,saturation=saturation,value=value,arm_end=edge,arm_height=height,
                            downstream=float((top[1]+bottom[0])/(top.sum()+bottom.sum()))))
    csv_out(DIR/'paper_arm_sensitivity.csv',out)
    for v in ('std','std20'):
        values=[r['downstream'] for r in out if r['variant']==v]
        print(v,len(values),min(values),max(values))


if __name__=='__main__':main()
