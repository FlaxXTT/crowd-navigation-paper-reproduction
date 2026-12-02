from math import dist, hypot
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent / ".deps"))
from shapely import LineString, Point, Polygon
from shapely.ops import nearest_points

TOL = 1e-7


def line(points):
    return LineString(points if len(points) > 1 else points * 2)


def oriented_side(cut, p):
    a, b = cut["a"], cut["b"]
    x, y = b[0] - a[0], b[1] - a[1]
    return (x * (p[1] - a[1]) - y * (p[0] - a[0])) / hypot(x, y)


def intersect_ranges(segment, gate, station):
    # GEOS intersects each polyline leg separately to preserve revisits.
    hit = segment.intersection(gate)
    if hit.is_empty:
        return []
    if hit.geom_type == "Point":
        d = station + segment.project(hit)
        return [(d, d)]
    if hit.geom_type == "LineString":
        ends = [station + segment.project(Point(c)) for c in hit.coords]
        return [(min(ends), max(ends))]
    raise ValueError(f"Unexpected intersection of two segments: {hit.geom_type}")


def crossings(points, cuts):
    chain = line(points)
    legs = [line([a, b]) for a, b in zip(points, points[1:])]
    stations = [0.]
    for leg in legs:
        stations.append(stations[-1] + leg.length)
    hits, touches = [], []
    for cut in cuts:
        ranges = []
        gate = line([cut["a"], cut["b"]])
        for s, leg in zip(stations, legs):
            if leg.length == 0:
                continue
            for lo, hi in intersect_ranges(leg, gate, s):
                if ranges and abs(lo - ranges[-1][1]) <= TOL:
                    ranges[-1][1] = hi
                else:
                    ranges.append([lo, hi])
        for lo, hi in ranges:
            # Find the states on approach/departure, allowing a vertex on
            # the gate or a collinear stretch; retain touches as diagnostics.
            before = next((oriented_side(cut, p) for s, p in reversed(list(zip(stations, points)))
                           if s < lo - TOL and abs(oriented_side(cut, p)) > 1e-8), 0.)
            after = next((oriented_side(cut, p) for s, p in zip(stations, points)
                          if s > hi + TOL and abs(oriented_side(cut, p)) > 1e-8), 0.)
            hit = {"cut": cut["id"], "station": lo, "xy": list(chain.interpolate(lo).coords[0])}
            if hi > lo + TOL:
                hit["overlap_end_station"] = hi
            if before * after < 0:
                hit["signed"] = cut["id"] * (1 if after > before else -1)
                hits.append(hit)
            else:
                touches.append(hit)
    hits.sort(key=lambda h: (h["station"], h["signed"]))
    reduced = []
    for h in hits:
        if reduced and reduced[-1] == -h["signed"]:
            reduced.pop()
        else:
            reduced.append(h["signed"])
    return {"hits": hits, "touches": touches, "sequence": reduced}


def measure(points, world, cuts, radius):
    chain = line(points)
    boundary = world.boundary
    p, q = nearest_points(chain, boundary)
    d = chain.distance(boundary)
    return {"start": points[0], "goal": points[-1], "length_m": chain.length,
            "center_to_wall_min_m": d, "body_to_wall_min_m": d - radius,
            "nearest_center": list(p.coords[0]), "nearest_wall": list(q.coords[0]),
            "within_world": bool(world.covers(chain)), "crossings": crossings(points, cuts)}


def common_from_start(a, b):
    # Walk paired monotone arclength stations. On straight segments separation
    # is affine, so the end of each common subsegment supplies the check.
    a, b = line(a), line(b)
    if a.interpolate(0).distance(b.interpolate(0)) > TOL:
        raise ValueError("different endpoints")
    def marks(chain):
        d = 0.
        for p, q in zip(chain.coords, list(chain.coords)[1:]):
            d += dist(p, q)
            yield d
    s0 = 0.
    for s in sorted({*marks(a), *marks(b), min(a.length, b.length)}):
        if s > min(a.length, b.length):
            break
        if a.interpolate(s).distance(b.interpolate(s)) > TOL:
            break
        s0 = s
    return {"length_m": s0, "xy": list(a.interpolate(s0).coords[0])}


def split_merge(a, b):
    prefix = common_from_start(a, b)
    suffix = common_from_start(a[::-1], b[::-1])
    return {"shared_prefix": prefix, "shared_suffix": suffix,
            "old_between_m": line(a).length - prefix["length_m"] - suffix["length_m"],
            "new_between_m": line(b).length - prefix["length_m"] - suffix["length_m"]}
