"""Export the exact selected 3.8 s physical state in both JSON and native scene format."""
import csv
import hashlib
import json
from pathlib import Path

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
SCENE=ROOT/"search90/demo_geometry/inputs/snapped_video/scenes/demo.scene"
if __name__=="__main__":
    with (HERE/"states.csv").open() as f:state=next(r for r in csv.DictReader(f) if r["t"]=="3.8")
    lines=SCENE.read_text().splitlines()
    n=int(lines[0].split()[1]);head=lines[0].split();head[3]="1"
    lead=lines[2+n].split();lead[1:3]=[state["x"],state["y"]]
    text="\n".join([" ".join(head),*lines[1:2+n]," ".join(lead)])+"\n"
    dst=HERE/"fixture";dst.mkdir(exist_ok=True)
    (dst/"first_rejected.scene").write_text(text,encoding="ascii")
    with (HERE/"first_rejected/manual.csv").open() as f:
        # The CSV is only a display with default precision; keep exact source values.
        p=[float(state["x"]),float(state["y"])];g=[float(lead[3]),float(lead[4])]
    way=[p,[3.5,7.6],[3.5,6.5],[3.5,5.4],[4.5,4.5],[10.6,2.5],[12.5,2.5],[19.5,4.45],[21.5,12.5],g]
    payload=dict(t=3.8,units="m",source_sha256=hashlib.sha256(SCENE.read_bytes()).hexdigest(),
        start=p,goal=g,required_clearance=.5,rings=json.loads(SCENE.with_suffix(".json").read_text())["rings"],
        guidance=[0]*n,static_target=[0,0,-1,0,0],symbol_encoding={"L":1,"X":0,"R":-1},
        state=state,accepted_witness=way,witness_cut_word=[1,-5,-11,-12,-13],baseline_returned_vertices=0,
        blocking_fallback_edge=dict(src=53,dest=54,cuts=[2],source_previous=51,previous_cuts=[-2]),
        expected_fixed="Nonempty permitted route, western slit x=3.5 at y=6.5, static clearance >= 0.49999 m.")
    (dst/"first_rejected.json").write_text(json.dumps(payload,indent=2))
