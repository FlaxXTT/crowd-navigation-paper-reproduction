"""Generate shared, method-only geometry and scheduled inputs. Coordinates are metres."""

import json
import math
import random
from pathlib import Path

HERE = Path(__file__).resolve().parent
SEED = 20201203


def rectangle(x1, y1, x2, y2):
    return [(x1, y1), (x2, y1), (x2, y2), (x1, y2)]


def orient(ring, outer):
    area2 = sum(a[0]*b[1] - a[1]*b[0] for a, b in zip(ring, ring[1:] + ring[:1]))
    return ring[::-1] if (area2 < 0) != outer else ring


def transform(rings, convert):
    return [orient([convert(*point) for point in ring], i == 0) for i, ring in enumerate(rings)]


def request(tick, start, goal, speed=1.2, fixed=False, support=False, alternatives=()):
    return dict(tick=tick, start=start, goal=goal, speed=speed, fixed=fixed, support=support,
                alternatives=list(alternatives))


def uturn(two_way, guided):
    outer = [(2,2), (665,2), (665,334), (2,334), (2,201), (533,201), (533,135), (2,135)]
    rings = [outer]
    guidance = []
    for x, y, width, height, is_guide in [
        *((x, y, 17, 17, False) for y in (44, 94, 243, 293) for x in (185, 334, 483)),
        *((x, y, 17, 17, True) for y in (69, 268) for x in (259, 408)),
        (598, 168, 17, 33, True),
    ]:
        if is_guide and guided:
            guidance.append(len(rings))
        rings.append(rectangle(x-width/2, y-height/2, x+width/2, y+height/2))
    rings = transform(rings, lambda x,y: ((x-2)*40/663, (334-y)*24/332))
    rng = random.Random(SEED)

    def sample(upper):
        y0, y1 = ((334-135)*24/332, 24) if upper else (0, (334-201)*24/332)
        return rng.uniform(0.6, 1.6), rng.uniform(y0+0.6, y1-0.6)

    requests = []
    for k in range(900):
        upper = not two_way or k % 2 == 0
        start, goal = sample(upper), sample(not upper)
        requests.append(request((k*10+2)//3, start, goal, rng.uniform(1.2, 1.4),
                                alternatives=[sample(upper) for _ in range(15)]))
    return rings, guidance, requests, 3000


def circle(guided):
    rings = [rectangle(-10,-10,10,10)]
    for x in (-1.5,1.5):
        for y in (-1.5,1.5):
            rings.append(rectangle(x-1,y-1,x+1,y+1))
    requests = []
    for k in range(80):
        theta = k*math.tau/80
        start = 7.5*math.cos(theta), 7.5*math.sin(theta)
        requests.append(request(0, start, (-start[0], -start[1])))
    return transform(rings, lambda x,y:(x,y)), list(range(1,5)) if guided else [], requests, 1800


def demo():
    outer = [(2,2),(188,2),(188,268),(506,268),(506,188),(268,188),(268,2),
             (479,2),(479,56),(533,56),(533,2),(665,2),(665,82),(585,82),
             (585,268),(665,268),(665,400),(2,400),(2,268),(82,268),(82,82),(2,82)]
    step = [(321,56),(427,56),(427,109),(533,109),(533,136),(321,136)]
    rings = [outer, step, rectangle(109,215,162,241), rectangle(294,294,321,321),
             rectangle(294,347,321,374)]

    def coords(x,y):
        return (x-2)/26, (400-y)/26

    requests = [request(0, coords(35,45), coords(638,42))]
    for x,y in [(180,208),(169,221),(563,118),(540,122),(576,130),(549,135),(565,140)]:
        p = coords(x,y)
        requests.append(request(0,p,p,fixed=True,support=True))
    left = [(254,281),(298,282),(346,282),(393,285),(444,288),(491,287),(539,285),
            (585,284),(632,282),(255,333),(299,331),(347,330),(391,335),(442,334),
            (489,331),(537,330),(585,331),(632,333)]
    right = [(35,385),(82,381),(130,387),(177,379),(224,379),(276,387),(323,381),
             (370,382),(416,386)]
    for positions, goal_x in [(left,11),(right,656)]:
        for x,y in positions:
            requests.append(request(0,coords(x,y),coords(goal_x,y),support=True))
    return transform(rings, coords), [], requests, 1800


def write_scene(name, data):
    rings, guide, requests, ticks = data
    destination = HERE / 'scenes'
    destination.mkdir(exist_ok=True)
    (destination / (name+'.json')).write_text(json.dumps(dict(rings=rings, guide=guide, ticks=ticks),
                                                         indent=2), encoding='utf-8')
    with (destination / (name+'.scene')).open('w', encoding='ascii', newline='\n') as stream:
        print(ticks, len(rings), len(guide), len(requests), file=stream)
        for ring in rings:
            print(len(ring), *(z for p in ring for z in p), file=stream)
        print(*guide, file=stream)
        for r in requests:
            print(r['tick'], *r['start'], *r['goal'], r['speed'], int(r['fixed']), int(r['support']),
                  len(r['alternatives']), *(z for p in r['alternatives'] for z in p), file=stream)


if __name__ == '__main__':
    for name, data in [('ut_one',uturn(False,False)), ('ut_two',uturn(True,False)),
                       ('ut_guide',uturn(True,True)), ('circle',circle(False)),
                       ('circle_guide',circle(True)), ('demo',demo())]:
        write_scene(name, data)
