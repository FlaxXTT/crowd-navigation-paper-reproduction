"""Generate common Circle geometry independently of the reproduction outcomes."""
import argparse
import csv
import math
import runpy
from pathlib import Path

HERE = Path(__file__).resolve().parent
BASE = runpy.run_path(str(HERE.parents[1] / "experiment" / "scenes.py"))
MODELS = ("aligned", "pixels", "single")


def generate(model, destination):
    destination = Path(destination)
    destination.mkdir(exist_ok=True, parents=True)
    BASE["write_scene"].__globals__["HERE"] = destination
    if model == "pixels":
        with (HERE / "circle_pixels.csv").open(encoding="ascii") as stream:
            rows = list(csv.DictReader(stream))
        coords = [(float(r["x_m"]), float(r["y_m"])) for r in rows]
    elif model == "aligned":
        coords = [(r * math.cos(math.tau*k/40), r * math.sin(math.tau*k/40))
                  for k in range(40) for r in (7.5, 8.4)]
    elif model != "single":
        raise ValueError(model)
    for guided in (False, True):
        rings, guides, requests, ticks = BASE["circle"](guided)
        if model != "single":
            requests = [BASE["request"](0, (x,y), (-x,-y)) for x,y in coords]
        BASE["write_scene"]("circle_guide" if guided else "circle",
                            (rings, guides, requests, ticks))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", choices=MODELS)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    generate(args.model, args.destination)
