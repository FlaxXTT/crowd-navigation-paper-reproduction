"""Compare the registered 3 Circle inputs in all printed conditions."""
import concurrent.futures
import csv
import hashlib
import json
from execute_case import launch
from pathlib import Path

from circle_inputs import HERE, MODELS, generate

ROOT = HERE.parents[1]
EXE = ROOT/"optimization_review"/"ablation"/"build"/"combined"/"sim.exe"
RUN = HERE/"71001"
CONDITIONS = (("circle","ca"),("circle","std"),("circle","std05"),("circle_guide","std"))


def run(case):
    model, (scene, variant) = case
    path = RUN/model/"scenes"/(scene+".scene")
    out = RUN/model/(scene+"__"+variant)
    launch(EXE,path,variant,out,ROOT)
    with (out/"individuals.csv").open() as stream:
        rows = list(csv.DictReader(stream))
    arrived = [float(r["end"]) for r in rows if r["arrived"]=="1"]
    return [model,scene,variant,len(rows),len(arrived),max(arrived,default=None),
            max(float(r["end"]) for r in rows),hashlib.sha256(path.read_bytes()).hexdigest()]


if __name__ == "__main__":
    for model in MODELS:
        generate(model,RUN/model)
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        rows = list(pool.map(run,[(m,c) for m in MODELS for c in CONDITIONS]))
    with (HERE/"discovery_circle.csv").open("w",newline="") as stream:
        writer=csv.writer(stream)
        writer.writerow(["model","scene","variant","admitted","arrived","last_arrival_s",
                         "observed_end_s","scene_sha256"])
        writer.writerows(rows)
    (HERE/"circle_run.json").write_text(json.dumps(dict(discovery_label=71001,
        seed_use="Circle has deterministic geometry and no random input.",
        binary=str(EXE.relative_to(ROOT)),binary_sha256=hashlib.sha256(EXE.read_bytes()).hexdigest(),
        common_params="dt=0.1s, pref=1.2m/s, stop=180s, antipodal goal, simultaneous release",
        selected_before_results="aligned"),indent=2))
