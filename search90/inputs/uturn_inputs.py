"""Video-informed UTurn input. Generate any requested seed without running simulations."""
import argparse
import runpy
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]


def scene_data(seed, scene):
    if scene not in ("ut_one", "ut_two", "ut_guide"):
        raise ValueError(scene)
    mod = runpy.run_path(str(ROOT/"experiment"/"scenes.py"))
    mod["uturn"].__globals__["SEED"] = seed
    rings,guide,requests,ticks = mod["uturn"](scene!="ut_one",scene=="ut_guide")
    # Figure and the movie show 8 m arms separated by a 4 m slit.
    # Snap inferred walls and pillar centers to half metres.
    iso = (40/663)/(24/332)
    def snap(x):
        return round(x*2)/2
    walls = [(snap(x),snap(y*iso)) for x,y in rings[0]]
    geom = [walls]
    for ring in rings[1:]:
        xs,ys = zip(*ring)
        cx = snap((max(xs)+min(xs))/2)
        cy = snap((max(ys)+min(ys))*iso/2)
        w,h = snap(max(xs)-min(xs)),snap((max(ys)-min(ys))*iso)
        geom.append([(cx+(-w if x<(max(xs)+min(xs))/2 else w)/2,
                      cy+(-h if y<(max(ys)+min(ys))/2 else h)/2) for x,y in ring])

    def gate(p):
        # Reuse the original random variates (including alternatives and speed).
        upper = p[1]>12
        lo,hi = ((334-135)*24/332,24) if upper else (0,(334-201)*24/332)
        u = (p[1]-lo-.6)/(hi-lo-1.2)
        return (2., (13. if upper else 1.)+6.*u)
    for req in requests:
        req["start"] = gate(req["start"])
        req["goal"] = gate(req["goal"])
        req["alternatives"] = [gate(p) for p in req["alternatives"]]
    return geom,guide,requests,ticks


def write(seed, scene, folder):
    folder = Path(folder)
    folder.mkdir(parents=True,exist_ok=True)
    f = runpy.run_path(str(ROOT/"experiment"/"scenes.py"))["write_scene"]
    f.__globals__["HERE"] = folder
    f(scene,scene_data(seed,scene))
    return folder/"scenes"/(scene+".scene")


if __name__=="__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("seed",type=int)
    p.add_argument("folder",type=Path)
    args = p.parse_args()
    for scene in ("ut_one","ut_two","ut_guide"):
        print(write(args.seed,scene,args.folder))
