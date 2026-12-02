"""Review only named discovery seed directories. No other seed is enumerated or read."""
from pathlib import Path
import json
import pandas as pd
from check import HERE,evaluate

ROOT=HERE.parents[1]


if __name__=="__main__":
    rows=[];positions=[]
    for model in sorted((ROOT/"search90/study").iterdir()):
        for seed in (20201203,71001):
            d=model/str(seed)
            raw=d/"raw";geom=d/"inputs/scenes"
            if not (raw/"circle_guide__std/trace.csv").is_file():continue
            result=evaluate(raw,geom)
            g,base,dem=(result[k] for k in ("guided","baseline","demo"))
            rows.append(dict(model=model.name,seed=seed,guide=g["status"],right_arrived=g.get("right_arrived"),
                cross=g.get("nominal_crossers"),core_cross=g.get("core_crossers"),direction_fail=g.get("complete_wrong_direction"),
                extra_revolution=g.get("complete_extra_revolution"),
                ca_central=base.get("ca_last"),std_central=base.get("std_last"),baseline=base["status"],
                demo_n=dem.get("event_count"),demo_hits=dem.get("ordered_hits")))
            positions.extend(dict(model=model.name,seed=seed,**row) for row in result["demo_events"])
    pd.DataFrame(rows).to_csv(HERE/"discovery.csv",index=False)
    pd.DataFrame(positions).to_csv(HERE/"discovery_demo_events.csv",index=False)
