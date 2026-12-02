"""Recompute the independent fixtures, fixed-corridor paths and trajectories."""
import hashlib
import json
from math import dist, sqrt
from pathlib import Path
import platform
import subprocess
import sys

from geometry import Polygon, crossings, line, measure, split_merge
from corridor_check import length_bounds, ordered_feasibility, upstream
import scipy
import shapely
from fetch_source import BLOBS, COMMIT, ROOT as VENDOR, check

ROOT = Path(__file__).resolve().parent
REPLAY = ROOT.parent / "replay"


def save(name, data):
    (ROOT / name).write_text(json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False) + "\n",
                             encoding="utf-8")


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def build():
    if not all(check((VENDOR / f).read_bytes(), h) for f, h in BLOBS.items()):
        raise ValueError("unexpected upstream source content")
    args = ["g++", "-std=c++17", "-O2", "-I", "corridormap/include", "funnel_driver.cpp",
            "corridormap/source/shortest_path.cpp", "-o", "funnel_driver.exe"]
    subprocess.run(args, cwd=ROOT, check=True)
    return {"corridormap_commit": COMMIT, "upstream_git_blobs": BLOBS,
            "compiler": subprocess.check_output(["g++", "--version"], text=True).splitlines()[0],
            "build": args, "python": platform.python_version(), "scipy": scipy.__version__,
            "shapely": shapely.__version__, "geos": shapely.geos_version_string}


def check_corridor(c):
    pts = upstream(c)
    feasible = ordered_feasibility(c, pts)
    bounds = length_bounds(c, pts)
    length = line(pts).length
    # Float coordinates in the upstream implementation versus double inputs.
    assert feasible["feasible"], feasible
    assert bounds["gap_m"] <= 1.1e-6, bounds["gap_m"]
    assert bounds["lower_m"] - 5e-5 <= length <= bounds["upper_m"] + 5e-5
    return {"waypoints": pts, "length_m": length, "feasibility": feasible, "bounds": bounds}


def rect(x0,y0,x1,y1):
    return [[x0,y0],[x1,y0],[x1,y1],[x0,y1]]


def fixtures():
    straight = {"start":[0.5,1], "goal":[5.5,1],
                "doors":[{"left":[2,2],"right":[2,0]}, {"left":[4,2],"right":[4,0]}],
                "cells":[rect(0,0,2,2),rect(2,0,4,2),rect(4,0,6,2)]}
    corner = {"start":[0.5,1], "goal":[3,5],
              "doors":[{"left":[2,2],"right":[2,0]}, {"left":[2,2],"right":[4,2]}],
              "cells":[rect(0,0,2,2),rect(2,0,4,2),rect(2,2,4,6)]}
    result = {}
    for name,c,expected in [("straight",straight,5.), ("corner",corner,sqrt(3.25) + sqrt(10))]:
        checked = check_corridor(c)
        assert abs(checked["length_m"] - expected) < 1e-7
        if name == "corner":
            assert [2., 2.] in checked["waypoints"]
        result[name] = {"input":c,"expected_m":expected,"calculation":checked}
    cut = [{"id":1, "a":[1,-1], "b":[1,1]}]
    cases = {"cross_and_reverse":([[0,0],[2,0],[0,0]],[-1,1],[]),
             "vertex_cross":([[2,0],[1,0],[0,0]],[1],[1]),
             "touch_and_return":([[2,0],[1,0],[2,1]],[],[]),
             "outside_ends":([[2,2],[0,2]],[],[]),
             "along_then_cross":([[0,0],[1,0],[1,0.5],[2,0.5]],[-1],[-1])}
    for name,(points,raw,reduced) in cases.items():
        hit = crossings(points,cut)
        assert [h["signed"] for h in hit["hits"]] == raw and hit["sequence"] == reduced, hit
        result[name] = {"points":points, "cuts":cut, "expected_raw":raw, "expected_reduced":reduced,
                        "observed":hit}
    walls = Polygon(rect(0,0,6,2))
    stats = measure([[0.5,1],[5.5,1]],walls,[],.25)
    assert stats["center_to_wall_min_m"] == .5 and stats["body_to_wall_min_m"] == .25
    result["straight_wall_clearance"] = stats
    return result


def event(tick):
    path = REPLAY / f"event_{tick}.json"
    data = json.loads(path.read_bytes())
    world = Polygon(data["world"][0], holes=data["world"][1:])
    assert world.is_valid
    plans = {k: measure(pts, world, data["cuts"], data["radius"])
             for k,pts in [("old",data["old_remaining"]),("new",data["new_remaining"]),
                           ("relaxed",data["relaxed"]["points"])]}
    assert plans["old"]["start"] == plans["new"]["start"] and plans["old"]["goal"] == plans["new"]["goal"]
    for key,expected in [("old",data["old_cuts"]),("new",data["new_cuts"]),("relaxed",data["relaxed"]["cuts"])]:
        assert plans[key]["crossings"]["sequence"] == expected
    checks = {}
    for name in ["relaxed","constrained"]:
        c = data[name]["corridor"]
        result = check_corridor(c)
        result["metrics"] = measure(result["waypoints"], world, data["cuts"], data["radius"])
        result["input_n_cells"] = len(c["cell_ids"])
        result["input_n_unique_cells"] = len(set(c["cell_ids"]))
        result["vs_frozen_funnel_m"] = result["length_m"] - line(c["funnel"]).length
        assert result["metrics"]["crossings"]["sequence"] == data[name]["cuts"]
        checks[name] = result
    return {"tick":tick,"id":data["id"],"input_file":path.name,"input_sha256":sha(path),
            "plans":plans,"old_new_common":split_merge(data["old_remaining"],data["new_remaining"]),
            "corridors":checks}


def actual_tracks():
    ref = json.loads((REPLAY / "event_232.json").read_bytes())
    world = Polygon(ref["world"][0], holes=ref["world"][1:])
    result = {}
    for name in ["std","std20","reject"]:
        p = REPLAY / name / "frames_id.jsonl"
        frames = [json.loads(s) for s in p.read_bytes().splitlines()]
        assert all(f["id"] == ref["id"] for f in frames)
        assert all(a["tick"] + 1 == b["tick"] and a["p1"] == b["p0"] for a,b in zip(frames,frames[1:]))
        points = [frames[0]["p0"], *[f["p1"] for f in frames]]
        m = measure(points, world, ref["cuts"], ref["radius"])
        assert abs(m["length_m"] - frames[-1]["dist1"]) <= 1e-7
        for hit in m["crossings"]["hits"]:
            f = next(f for f in frames if f["dist1"] + 1e-10 >= hit["station"])
            hit["tick"] = f["tick"]
        result[name] = {"input_sha256":sha(p),"first_tick":frames[0]["tick"],
                        "last_tick":frames[-1]["tick"], "metrics":m}
    return result


if __name__ == "__main__":
    versions = build()
    save("versions.json", versions)
    save("fixtures.json", fixtures())
    for tick in [54,232]:
        save(f"checked_{tick}.json", event(tick))
    save("checked_tracks.json", actual_tracks())
    print("Verified two analytic corridors, directed-cut fixtures, two replay frames and three full tracks.")
