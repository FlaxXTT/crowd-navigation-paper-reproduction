"""Compare the periodic-support and frozen-initial Demo using the raw-angle model."""
import concurrent.futures
import csv
import hashlib
from execute_case import launch
from demo_inputs import HERE,ROOT,write

EXE=ROOT/"search90/local_motion/build/raw_angle/sim.exe"


def run(case):
    mode,path,variant=case
    out=HERE/"71001"/"raw_angle_demo"/mode/variant
    launch(EXE,path,variant,out,ROOT)
    with (out/"individuals.csv").open() as stream:
        agents=list(csv.DictReader(stream))
    with (out/"events.csv").open() as stream:
        events=[r for r in csv.DictReader(stream) if r["id"]=="0" and r["kind"]=="path_change"]
    lead=next(r for r in agents if r["id"]=="0")
    return [mode,variant,len(agents),lead["arrived"],lead["end"],len(events),
            "|".join(r["layer"]+"@"+r["t"] for r in events),
            hashlib.sha256(path.read_bytes()).hexdigest(),hashlib.sha256(EXE.read_bytes()).hexdigest()]


if __name__=="__main__":
    cases=[]
    for mode in ("single","repeat"):
        path=write(HERE/"71001"/"raw_angle_demo"/mode,mode=="repeat")
        cases.extend((mode,path,v) for v in ("ca","std","std20"))
    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
        rows=list(pool.map(run,cases))
    with (HERE/"raw_angle_demo.csv").open("w",newline="") as stream:
        w=csv.writer(stream)
        w.writerow(["mode","variant","admitted","hero_arrived","hero_end_s","path_changes",
                    "layers_and_seconds","scene_sha256","exe_sha256"])
        w.writerows(rows)
