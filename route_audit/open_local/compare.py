"""Recompute the pre-registered local events from exported inputs."""
import csv
import hashlib
import io
import json
import math
import subprocess
from pathlib import Path

from build_sources import build
from geometry import contacts, sides, unsigned_angle, wall_side, z
from prepare import ROOT

TICKS = [54, 84, 104, 232]


def write_csv(name, records):
    with (ROOT / name).open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, records[0].keys(), lineterminator="\n")
        writer.writeheader()
        writer.writerows(records)


def native(event, year, pref, observation_range=1e6):
    agent = event["agent"]
    rows = [[*agent["p"], *agent["v"], *pref, agent["radius"], observation_range],
            [len(event["nearby_agents"])]]
    rows += [[a["id"], *a["p"], *a["v"], a["radius"]] for a in event["nearby_agents"]]
    rows += [[len(event["nearby_edges"])]]
    rows += [[e["obj"], *e["a"], *e["b"]] for e in event["nearby_edges"]]
    rows += [[len(event["candidates"])]]
    rows += [[c["index"], *c["v"]] for c in event["candidates"]]
    data = "\n".join(" ".join(map(str, r)) for r in rows) + "\n"
    proc = subprocess.run([ROOT / f"build/score{year}.exe"], input=data, check=True, capture_output=True, text=True)
    result = []
    for row in csv.DictReader(io.StringIO(proc.stdout)):
        result.append({k: int(v) if k == "candidate" else v if k in ("first", "detail") else float(v) for k,v in row.items()})
    assert len(result) == len(event["candidates"])
    return result


def summary_rank(scores):
    order = sorted(((cost, i) for i, cost in enumerate(scores) if math.isfinite(cost)))
    a, b = order[:2]
    return dict(winner=a[1], cost=a[0], runner=b[1], runner_cost=b[0], margin=b[0]-a[0],
                nonfinite=[i for i, cost in enumerate(scores) if not math.isfinite(cost)])


def official_strategy(event, field):
    names = [f"wall_{i}" for i in range(len(event["world"]))]
    names += [f"agent_{i}" for i in event["frame_agent_ids"]]
    return {name: side for name, side in zip(names, event[field], strict=True) if side}


def pareto(components):
    tol = 1e-10
    return [[j for j, b in enumerate(components) if
             all(y <= x + tol for x, y in zip(a,b)) and any(y < x - tol for x,y in zip(a,b))]
            for a in components]


def compare(event, input_file, results, omissions):
    rows = []
    reference = event["agent"]
    preferred = z(event["adjusted"])
    desired_speed = reference["preferred_speed"]
    prescribed = desired_speed * preferred / abs(preferred)
    modes = {
        "2019_matched": native(event, 2019, (prescribed.real, prescribed.imag)),
        "2026_matched": native(event, 2026, (prescribed.real, prescribed.imag)),
        "2026_adjusted": native(event, 2026, event["adjusted"]),
        "2026_range5": native(event, 2026, event["adjusted"], 5),
        "2026_people_only": native({**event,"nearby_edges":[]},2026,(prescribed.real,prescribed.imag)),
    }
    all_sides = {key: sides(event, z(event[vec])) for key, vec in [("sa", "adjusted"),("sc", "next")]}
    for field, calculated in all_sides.items():
        assert calculated == official_strategy(event, field), (event["tick"], field, calculated, official_strategy(event, field))
    for c in event["candidates"]:
        v = z(c["v"])
        times = contacts(event, v)
        first, ttc = min(times.items(), key=lambda item:item[1], default=("none", math.inf))
        if not math.isfinite(ttc):
            first = "none"
        distance = min(5.0, ttc * abs(v))
        part = [5-distance, unsigned_angle(v,preferred), (abs(v)-desired_speed)/desired_speed,
                unsigned_angle(v,z(reference["v"]))]
        signed = sum(part)
        assert abs(signed - c["score"]) < 1e-8
        for a,b in zip(part, [c["contact_term"], c["pref_angle"], c["speed_term"], c["prev_angle"]]):
            assert abs(a-b) < 1e-8
        decisions = sides(event, v)
        flipped = [k for k, s in all_sides["sa"].items() if decisions.get(k,0) * s < 0]
        lim = c["limiter"]
        limiter = "cap" if lim is None else (f"agent_{lim['id']}" if lim["type"]=="agent" else f"wall_{lim['obstacle']}/segment_{lim['index']}")
        assert ("cap" if distance==5 else first) == limiter
        row = dict(tick=event["tick"], id=event["id"], candidate=c["index"], fraction=c["fraction"],
                   offset_deg=math.degrees(c["offset_rad"]), vx=v.real, vy=v.imag, selected=int(c["chosen"]),
                   criterion_limiter=limiter, raw_first=first, raw_first_ttc=ttc, distance=distance,
                   collision=part[0], angle_adj=part[1], signed_speed=part[2], angle_old=part[3],
                   signed=signed, frozen=c["score"], abs_only=signed + abs(part[2])-part[2],
                   strategy=json.dumps(decisions,separators=(",",":")), flips_from_A=" ".join(flipped))
        for key, values in modes.items():
            result = values[c["index"]]
            for k, val in result.items():
                if k != "candidate":
                    row[f"{key}_{k}"] = val
            expected = sum([result[k] for k in ("collision","angle_adj","abs_speed","angle_old")])
            assert abs(expected-result["cost"]) < 5e-6 or math.isnan(expected) and math.isnan(result["cost"])
        rows.append(row)
    for key, speed in (("signed","signed_speed"),("abs_only","signed_speed")):
        components = [[r["collision"], r["angle_adj"], abs(r[speed]) if key == "abs_only" else r[speed], r["angle_old"]] for r in rows]
        for row, indices in zip(rows, pareto(components)):
            row[f"dominators_{key}"] = " ".join(map(str, indices))
    objects = [f"agent_{a['id']}" for a in event["nearby_agents"]]
    objects += sorted({f"wall_{a['obj']}" for a in event["nearby_edges"]})
    for omit in ["none", "all_agents", "all_walls"] + objects:
        scores = []
        for row in rows:
            v = complex(row["vx"],row["vy"])
            ttc = min((t for obj,t in contacts(event,v).items()
                       if obj.split("/")[0] != omit and not (omit == "all_agents" and obj.startswith("agent"))
                       and not (omit == "all_walls" and obj.startswith("wall"))), default=math.inf)
            penalty = 5 - min(5.0, abs(v)*ttc)
            scores.append(row["signed"]-row["collision"]+penalty)
        omissions.append({"tick":event["tick"],"omit":omit,**summary_rank(scores)})
    metric_keys = ["signed","abs_only"] + [f"{key}_cost" for key in modes]
    ranks = {key:summary_rank([r[key] for r in rows]) for key in metric_keys}
    assert rows[ranks["signed"]["winner"]]["selected"] == 1
    pair = {k: max(abs(r[k]-r[f"2026_matched_{ref}"]) for r in rows) for k,ref in [
        ("distance","distance"),("abs_only","cost"),("angle_adj","angle_adj"),("angle_old","angle_old")]}
    results.extend(rows)
    return dict(tick=event["tick"], id=event["id"], time=event["t"], tau=event["tau"],
                input_file=input_file.name,input_sha256=hashlib.sha256(input_file.read_bytes()).hexdigest(),
                people=len(event["nearby_agents"]), wall_segments=len(event["nearby_edges"]),
                pref_adjusted=abs(preferred),preferred_speed=desired_speed,
                sa=all_sides["sa"], sc=all_sides["sc"], conflict=event["conflicts"],
                ranks=ranks,max_abs_2026_matched_difference=pair,
                max_independent_signed_error=max(abs(r["signed"]-r["frozen"]) for r in rows))


def controls():
    agent = {"p":[0,0], "v":[1,0], "radius":.25}
    examples = []
    def register(name, others, edges, velocities, target_ttcs):
        cand = [{"index":i,"v":v} for i,v in enumerate(velocities)]
        event = dict(agent=agent,nearby_agents=others,nearby_edges=edges,candidates=cand)
        for year in [2019,2026]:
            for row, exact in zip(native(event, year, [1,0]), target_ttcs):
                t = row["ttc"]
                examples.append({"case":name,"year":year,"candidate":row["candidate"],"speed":abs(z(velocities[row["candidate"]])),
                                 "analytic_ttc":exact,"native_ttc":t,"analytic_agreement":t==exact or abs(t-exact)<1e-5,
                                 "native_cost":row["cost"],"distance":row["distance"],"first":row["first"]})
    def other(p,v):
        return [{"id":1,"p":p,"v":v,"radius":.25}]
    register("empty_straight", [], [], [[.5,0],[1,0]], [math.inf,math.inf])
    register("perpendicular_crossing", other([2,-2],[0,1]), [], [[1,0]], [2-.5/math.sqrt(2)])
    register("wall_interior", [], [{"obj":1,"a":[2,1],"b":[2,-1]}], [[1,0]], [1.75])
    register("separated_equal_velocities", other([2,0],[1,0]), [], [[1,0]], [math.inf])
    register("exact_tangent_double_root", other([2,.5],[0,0]), [], [[2,0]], [1])
    assert all(r["analytic_agreement"] for r in examples if r["case"] in ("empty_straight","perpendicular_crossing"))
    assert all(abs(r["native_cost"] - (1-r["speed"])) < 1e-6 for r in examples if r["case"] == "empty_straight")
    assert [r["analytic_agreement"] for r in examples if r["case"] == "wall_interior"] == [False, True]
    return examples


def topology_table(event, rank):
    rows = []
    p = z(event["agent"]["p"])
    probes = [("A", z(event["adjusted"]), event["tau"])]
    for name in ("winner", "runner"):
        candidate = event["candidates"][rank[name]]
        probes.append((f"{name}_{candidate['index']}", z(candidate["v"]), event["tau"]))
    if event["tick"] == 232:
        # This endpoint is below/above the lower-left corner under a 0.02 s
        # shortening of the strategy horizon. Keep scores and frame inputs fixed.
        probes.append(("winner_shorter_0.02s", z(event["next"]), event["tau"] - .02))
    for label, v, tau in probes:
        endpoint = p + tau*v
        decisions = sides({**event,"tau":tau},v)
        for kind, objects in [("wall",event["nearby_edges"]),("agent",event["nearby_agents"])]:
            for j, item in enumerate(objects):
                obj = f"wall_{item['obj']}" if kind == "wall" else f"agent_{item['id']}"
                rows.append(dict(tick=event["tick"], probe=label,tau=tau,vx=v.real,vy=v.imag,
                                 projected_x=endpoint.real,projected_y=endpoint.imag,object=obj,
                                 wall_segment=j if kind=="wall" else "",object_side=decisions.get(obj,0),
                                 edge_vote=wall_side(p,v*tau,item) if kind=="wall" else ""))
    return rows


def main():
    build()
    rows, omissions, summaries, votes = [], [], [], []
    for tick in TICKS:
        path = ROOT.parent / "replay" / f"event_{tick}.json"
        event = json.loads(path.read_text(encoding="utf-8"))
        result = compare(event,path,rows,omissions)
        summaries.append(result)
        votes.extend(topology_table(event,result["ranks"]["signed"]))
    write_csv("candidates.csv",rows)
    write_csv("omit_object.csv",omissions)
    write_csv("analytic_controls.csv",controls())
    write_csv("topology.csv",votes)
    (ROOT / "summary.json").write_text(json.dumps(summaries, indent=2, allow_nan=False)+"\n", encoding="utf-8")


if __name__ == "__main__":
    main()
