"""Independent binary64 geometry for exported states; distances are in metres."""
from math import atan2, inf, sqrt


def z(v):
    return complex(*v)


def dot(a, b):
    return (a.conjugate() * b).real


def cross(a, b):
    return (a.conjugate() * b).imag


def unsigned_angle(a, b):
    return abs(atan2(cross(a, b), dot(a, b))) if a and b else 0.0


def disk_time(displacement, relative_velocity, clearance):
    """Intersect a moving ray with the expanded disk using projected distances."""
    if abs(displacement) <= clearance:
        return 0.0
    speed = abs(relative_velocity)
    if not speed:
        return inf
    axis = relative_velocity / speed
    along = dot(displacement, axis)
    perp = abs(cross(displacement, axis))
    if along <= 0 or perp > clearance:
        return inf
    return (along - sqrt(max(0.0, clearance**2 - perp**2))) / speed


def wall_time(p, v, a, b, radius):
    axis = (b - a) / abs(b - a)
    length = abs(b - a)
    station, offset = dot(p - a, axis), cross(axis, p - a)
    if 0 <= station <= length and abs(offset) <= radius:
        return 0.0
    times = [disk_time(q - p, v, radius) for q in (a, b)]
    normal_speed = cross(axis, v)
    if normal_speed:
        # Include both straight edges of the capsule; one hit is entry.
        for boundary in (-radius, radius):
            t = (boundary - offset) / normal_speed
            if t >= 0 and 0 <= station + t * dot(v, axis) <= length:
                times.append(t)
    return min(times)


def contacts(event, v):
    focal = event["agent"]
    p, radius = z(focal["p"]), focal["radius"]
    times = {}
    for i, wall in enumerate(event["nearby_edges"]):
        times[f"wall_{wall['obj']}/segment_{i}"] = wall_time(p, v, z(wall["a"]), z(wall["b"]), radius)
    for a in event["nearby_agents"]:
        times[f"agent_{a['id']}"] = disk_time(z(a["p"]) - p, v - z(a["v"]), radius + a["radius"])
    return times


def topology_side(value):
    return -1 if value > 1e-10 else 1 if value < -1e-10 else 0


def agent_side(step, relative_position, other_step):
    # The strategy concerns projected center trajectories inside the finite
    # horizon, while physical TTC concerns swept disks at equal absolute time.
    length2 = abs(step)**2
    start = dot(relative_position, step)
    change = dot(other_step, step)
    if start < -1e-10 or start + change > length2 + 1e-10:
        return 0
    det = cross(step, other_step)
    if abs(det) > 1e-10:
        ours = cross(relative_position, other_step) / det
        theirs = cross(relative_position, step) / det
        if -1e-10 <= ours <= 1 + 1e-10 and -1e-10 <= theirs <= 1 + 1e-10:
            return topology_side(cross(step, relative_position + other_step * max(0, min(1, ours))))
    if abs(change) < 1e-10:
        if not -1e-10 <= start <= length2 + 1e-10:
            return 0
        midpoint = .5
    else:
        lo, hi = sorted((-start/change, (length2-start)/change))
        lo, hi = max(0, lo), min(1, hi)
        if lo > hi + 1e-10:
            return 0
        midpoint = (lo + hi)/2
    return topology_side(cross(step, relative_position + other_step * midpoint))


def wall_side(p, step, edge):
    a, b = z(edge["a"]), z(edge["b"])
    axis = b - a
    side0 = cross(axis, p - a)
    side1 = cross(axis, p + step - a)
    if side0 > 1e-10:
        return 0
    u0, du, extent = dot(p - a, axis), dot(step, axis), abs(axis)**2
    if side1 <= 1e-10 and (max(u0, u0 + du) < 0 or min(u0, u0 + du) > extent):
        return 0
    if side1 > 1e-10:
        u = u0 + du * max(0, min(1, -side0 / (side1 - side0)))
        if u < -1e-10 or u > extent + 1e-10:
            return 1 if u < extent / 2 else -1
    return topology_side(du)


def sides(event, v):
    step, p = v * event["tau"], z(event["agent"]["p"])
    votes = {}
    for edge in event["nearby_edges"]:
        obj = f"wall_{edge['obj']}"
        side = wall_side(p, step, edge)
        if side:
            votes.setdefault(obj, set()).add(side)
    result = {obj: next(iter(vote)) for obj, vote in votes.items() if len(vote) == 1}
    for a in event["nearby_agents"]:
        result[f"agent_{a['id']}"] = agent_side(step, z(a["p"]) - p, z(a["v"]) * event["tau"])
    return {key: val for key, val in result.items() if val}
