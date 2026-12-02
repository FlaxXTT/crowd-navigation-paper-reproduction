"""Add the three periodic support streams measured in the 2020 supplementary movie."""
import argparse
import copy
from pathlib import Path
import runpy

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]


def scene_data(repeat=True):
    mod=runpy.run_path(str(ROOT/"experiment"/"scenes.py"))
    rings,guide,requests,ticks=mod["demo"]()
    if repeat:
        # Boundary-most original member of each line. Keep the frozen spawn, goal,
        # speed and support settings; only change the number and times of releases.
        sources=[requests[16],requests[25],requests[26]]
        assert all(r["support"] and not r["fixed"] for r in sources)
        assert sources[0]["start"][0]>sources[0]["goal"][0] and sources[1]["start"][0]>sources[1]["goal"][0]
        assert sources[2]["start"][0]<sources[2]["goal"][0]
        for t in range(15,ticks,15):
            for r in sources:
                req=copy.deepcopy(r)
                req["tick"]=t
                requests.append(req)
    return rings,guide,requests,ticks


def write(folder,repeat=True):
    folder=Path(folder)
    folder.mkdir(parents=True,exist_ok=True)
    f=runpy.run_path(str(ROOT/"experiment"/"scenes.py"))["write_scene"]
    f.__globals__["HERE"]=folder
    f("demo",scene_data(repeat))
    return folder/"scenes/demo.scene"


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder",type=Path)
    print(write(p.parse_args().folder))
