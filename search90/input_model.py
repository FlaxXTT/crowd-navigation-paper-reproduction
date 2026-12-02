"""Use the same sampled uniforms for competing physical interpretations of the UTurn input."""
from pathlib import Path
import runpy

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent


def scene_data(seed,scene,geometry='G0',spawn='S0'):
    mod=runpy.run_path(str(ROOT/'experiment/scenes.py'))
    if scene=='demo':return mod['demo']()
    if scene.startswith('circle'):return mod['circle'](scene.endswith('guide'))
    mod['uturn'].__globals__['SEED']=seed
    rings,guide,requests,ticks=mod['uturn'](scene!='ut_one',scene=='ut_guide')
    if geometry=='G0' and spawn=='S0':return rings,guide,requests,ticks
    iso=(40/663)/(24/332)
    if geometry!='G0':
        rings=[[(x,y*iso) for x,y in r] for r in rings]
    if geometry=='G2':
        snapped=[[(round(2*x)/2,round(2*y)/2) for x,y in rings[0]]]
        for ring in rings[1:]:
            xs,ys=zip(*ring)
            cx=round(min(xs)+max(xs))/2; cy=round(min(ys)+max(ys))/2
            w=round(2*(max(xs)-min(xs)))/2; h=round(2*(max(ys)-min(ys)))/2
            snapped.append([(cx+(-w if x<cx else w)/2,cy+(-h if y<cy else h)/2) for x,y in ring])
        rings=snapped
    def remap(p):
        x,y=p;upper=y>12
        bottom,top=((334-135)*24/332,24) if upper else (0,(334-201)*24/332)
        uy=(y-bottom-.6)/(top-bottom-1.2); ux=x-.6
        low,high=(rings[0][6][1],rings[0][0][1]) if upper else (0,rings[0][4][1])
        if spawn=='S1': x=1.
        elif spawn=='S2':x=.6+2.8*ux
        if spawn=='S3':y=(low+high)/2+2*(uy-.5)
        elif geometry=='G1':y*=iso
        elif geometry=='G2':y=low+.6+uy*(high-low-1.2)
        return x,y
    for r in requests:
        r['start']=remap(r['start']);r['goal']=remap(r['goal'])
        r['alternatives']=[remap(p) for p in r['alternatives']]
    return rings,guide,requests,ticks


def write(seed,scene,folder,geometry='G0',spawn='S0'):
    folder.mkdir(exist_ok=True,parents=True)
    f=runpy.run_path(str(ROOT/'experiment/scenes.py'))['write_scene']
    f.__globals__['HERE']=folder
    f(scene,scene_data(seed,scene,geometry,spawn))
    return folder/'scenes'/(scene+'.scene')
