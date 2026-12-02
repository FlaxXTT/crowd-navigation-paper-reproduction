"""Run all seven Circle enhancements and the three other panels with raw angles."""
import concurrent.futures
import csv
import hashlib
from execute_case import launch
from pathlib import Path

from circle_inputs import HERE, generate

ROOT=HERE.parents[1]
EXE=ROOT/"search90/local_motion/build/raw_angle/sim.exe"
BINARY_HASH=hashlib.sha256(EXE.read_bytes()).hexdigest()
VARIANTS=["ca","std","std05","std20","std01s","streams20","streams05","streams01s","complete"]


def run(case):
    model,scene,variant=case
    path=HERE/"71001"/model/"scenes"/(scene+".scene")
    out=HERE/"71001"/"raw_angle"/model/(scene+"__"+variant)
    out.parent.mkdir(exist_ok=True,parents=True)
    launch(EXE,path,variant,out,ROOT)
    with (out/"individuals.csv").open() as stream:
        rows=list(csv.DictReader(stream))
    arrived=[float(r["end"]) for r in rows if r["arrived"]=="1"]
    return [model,scene,variant,len(rows),len(arrived),max(arrived,default=None),
            max(float(r["end"]) for r in rows),BINARY_HASH,hashlib.sha256(path.read_bytes()).hexdigest()]


if __name__=="__main__":
    cases=[]
    for m in ("aligned","pixels"):
        generate(m,HERE/"71001"/m)
        cases.extend((m,"circle",v) for v in VARIANTS)
        cases.append((m,"circle_guide","std"))
    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
        rows=list(pool.map(run,cases))
    with (HERE/"raw_angle_circle.csv").open("w",newline="") as stream:
        w=csv.writer(stream)
        w.writerow(["model","scene","variant","admitted","arrived","last_arrival_s",
                    "observed_end_s","exe_sha256","scene_sha256"])
        w.writerows(rows)
