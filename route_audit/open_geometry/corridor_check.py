from math import dist, pi
from pathlib import Path
import subprocess

import numpy as np
from scipy.optimize import linprog
from scipy.sparse import coo_matrix
from geometry import LineString, Point, Polygon, line
from shapely.ops import substring


def upstream(corridor):
    doors = corridor["doors"]
    values = [[len(doors), *corridor["start"], *corridor["goal"]]]
    values.extend([*d["left"], *d["right"]] for d in doors)
    stdin = "\n".join(" ".join(map(str, row)) for row in values)
    exe = Path(__file__).resolve().with_name("funnel_driver.exe")
    raw = subprocess.run([str(exe)], input=stdin, capture_output=True, text=True,
                         check=True, timeout=10).stdout
    output = []
    for row in raw.splitlines():
        xy = [float(v) for v in row.split()]
        if not output or xy != output[-1]:
            output.append(xy)
    return output


def ordered_feasibility(corridor, route, tol=1e-5):
    # Find monotonically ordered crossings, including boundary contacts.
    # Verify each subpath stays in its assigned cell. Preserve arclength for
    # revisits instead of projecting the whole path to its first occurrence.
    chain = line(route)
    cells = [Polygon(p) for p in corridor["cells"]]
    assert len(cells) == len(corridor["doors"]) + 1
    assert all(c.is_valid and c.convex_hull.area - c.area < 1e-9 for c in cells)
    stations, legs, acc = [0.], [], 0.
    for a, b in zip(route, route[1:]):
        leg = line([a, b])
        legs.append((acc, leg))
        acc += leg.length
    for i, door in enumerate(corridor["doors"]):
        gate = line([door["left"], door["right"]])
        if not all(poly.buffer(tol).covers(gate) for poly in cells[i:i+2]):
            raise ValueError(f"portal {i} outside an adjacent cell")
        zone = gate.buffer(tol)
        for base, leg in legs:
            if base + leg.length < stations[-1] - 1e-12:
                continue
            inter = leg.intersection(zone)
            if inter.is_empty:
                continue
            seg_marks = [base + leg.project(Point(c)) for c in inter.coords]
            if max(seg_marks) >= stations[-1] - 1e-12:
                stations.append(max(stations[-1], min(seg_marks)))
                break
        else:
            return {"feasible": False, "missed_door_index": i}
    stations.append(chain.length)
    violations = []
    for i, (s, t) in enumerate(zip(stations, stations[1:])):
        # A crossing may be selected at the near edge of the gate tolerance.
        part = substring(chain, s, t)
        if not cells[i].buffer(2 * tol).covers(part):
            violations.append(i)
    return {"feasible": not violations, "outside_cells": violations, "portals": len(stations) - 2,
            "gate_tolerance_m": tol, "cell_tolerance_m": 2 * tol}


def length_bounds(corridor, seed_path, tol=1e-6):
    # In each convex cell, the shortest connection between consecutive
    # gate points is a segment. Its Euclidean norm dominates projections onto
    # any unit vectors. The LP uses these valid linear lower bounds, and its
    # points on the gates give a separate feasible Euclidean upper bound.
    doors = corridor["doors"]
    starts = np.array([corridor["start"], *[d["left"] for d in doors], corridor["goal"]])
    dirs = np.array([[0., 0.], *[(np.array(d["right"]) - d["left"]) for d in doors], [0., 0.]])
    size = len(starts)
    delta = np.diff(starts, axis=0)
    angles = np.arange(16) * (2 * pi / 16)
    samples = list(zip(np.cos(angles), np.sin(angles)))
    for d in np.diff(seed_path, axis=0):
        if np.linalg.norm(d) > 0:
            samples.append(d / np.linalg.norm(d))
    # Variables t for all vertices (endpoints' directions are zero), then one
    # lower length approximation per segment.
    normals = [list(samples) for _ in delta]
    segidx = np.arange(size-1)
    cost = np.r_[np.zeros(size), np.ones(size-1)]
    bounds = [(0., 1.)] * size + [(0., None)] * (size-1)
    lower, upper = -np.inf, np.inf
    for iteration in range(40):
        idx = np.repeat(segidx, list(map(len, normals)))
        u = np.concatenate(normals)
        rowid = np.arange(len(idx))
        a = np.einsum("ij,ij->i", -u, dirs[idx])
        b = np.einsum("ij,ij->i", u, dirs[idx+1])
        rhs = -np.einsum("ij,ij->i", u, delta[idx])
        matrix = coo_matrix((np.r_[a, b, -np.ones(len(idx))],
                             (np.tile(rowid, 3), np.r_[idx, idx+1, size+idx])),
                            shape=(len(idx), len(cost))).tocsr()
        lp = linprog(cost, A_ub=matrix, b_ub=rhs, bounds=bounds, method="highs",
                     options={"primal_feasibility_tolerance":1e-9, "dual_feasibility_tolerance":1e-9})
        if not lp.success:
            raise RuntimeError(lp.message)
        pts = starts + np.clip(lp.x[:size], 0., 1.)[:, None] * dirs
        legs = np.diff(pts, axis=0)
        lengths = np.linalg.norm(legs, axis=1)
        if lengths.sum() < upper:
            upper, best_points = float(lengths.sum()), pts.copy()
        # Construct a valid dual certificate from the returned weights. Every
        # unit-ball vector v gives |leg| >= dot(v,leg). Minimizing that sum
        # over each gate independently gives a lower bound for all paths.
        v = np.zeros((size-1, 2))
        np.add.at(v, idx, np.maximum(-lp.ineqlin.marginals, 0)[:,None] * u)
        v /= np.maximum(np.linalg.norm(v, axis=1), 1)[:,None]
        coef = np.einsum("ij,ij->i", v[:-1]-v[1:], dirs[1:-1])
        certificate = np.einsum("ij,ij->", v, delta) + np.minimum(coef, 0).sum()
        lower = max(lower, float(certificate))
        if upper - lower <= tol:
            break
        for ns, d, length in zip(normals, legs, lengths):
            if length > 0:
                ns.append(d / length)
    return {"lower_m": lower, "upper_m": upper, "gap_m": upper-lower,
            "iterations": iteration + 1, "tol_m": tol, "feasible_gate_points": best_points.tolist()}
