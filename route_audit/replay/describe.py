"""Measure effective remaining curves using a vertex-independent arclength parametrization."""
import argparse
from bisect import bisect_right
from itertools import accumulate
import json
import math
from pathlib import Path

from run_replay import load_lines,write

def length(p):
    return sum(math.dist(a,b) for a,b in zip(p,p[1:]))

def remaining(row,paths,stage10):
    if stage10 and row['accepted10']:
        return paths[row['route10']]
    points=paths[row['route5']]
    station=0.
    result=[row['p0']]
    def append(v):
        if math.dist(v,result[-1])>1e-13: result.append(v)
    append(row['att'])
    for a,b in zip(points,points[1:]):
        station+=math.dist(a,b)
        if station>row['att_station5']+1e-11:append(b)
    return result

def curve_diff(left,right):
    """Max separation at equal normalized arclength. Convex on every interval."""
    if left==right:return 0.
    def knots(points):
        steps=[math.dist(a,b) for a,b in zip(points,points[1:])]
        total=sum(steps)
        return [0.,*(v/total for v in accumulate(steps))] if total else [0.]
    def at(points,ks,s):
        j=bisect_right(ks,s)-1
        if j>=len(ks)-1:return points[-1]
        k=(s-ks[j])/(ks[j+1]-ks[j]);a,b=points[j:j+2]
        return [u+(v-u)*k for u,v in zip(a,b)]
    ka,kb=knots(left),knots(right)
    return max(math.dist(at(left,ka,s),at(right,kb,s)) for s in set(ka+kb))

def describe(base):
    rows={a:load_lines(base/a/'frames_id.jsonl') for a in ('std','std20','reject')}
    paths={a:{r['key']:r['points'] for r in load_lines(base/a/'paths.jsonl')} for a in rows}
    results={}
    for arm,rr in rows.items():
        start,end=rr[0],rr[-1]; goal=paths[arm][start['route0']][-1]
        s={'first_tick':start['tick'],'last_tick':end['tick'],'start':start['p0'],'goal':goal,'arrival_point':end['p1'],
           'actual_distance_m':end['dist1'],'arrival_to_goal_m':math.dist(end['p1'],goal),
           'closed_to_goal_m':end['dist1']+math.dist(end['p1'],goal),'c_events':[]}
        for q in rr:
            if not q['accepted10']:continue
            before=remaining(q,paths[arm],False);after=remaining(q,paths[arm],True)
            s['c_events'].append({'tick':q['tick'],'old_length':length(before),'new_length':length(after),
                             'curve_delta_m':curve_diff(before,after),'cuts5':q['cuts5'],'cuts10':q['cuts10'],
                             'same_channel':q['cuts5']==q['cuts10'],'graph':q['graph10'],'output':q['output10']})
        results[arm]=s
    for arm in ('std','reject'):
        first={}
        by_tick={q['tick']:q for q in rows[arm]}
        for q in rows['std20']:
            if q['tick'] not in by_tick:continue
            s=by_tick[q['tick']]
            for key in ('p0','v0','p1','v1','att','pref','next'):
                d=math.dist(q[key],s[key])
                for threshold in (1e-7,.001):
                    tag=f'{key}_above_{threshold}'
                    if d>threshold and tag not in first:
                        first[tag]={'tick':q['tick'],'time_s':(q['tick']+int(key in ('p1','v1')))/10,'magnitude':d}
            for stage in (5,10):
                if f'cuts{stage}' not in first and q[f'cuts{stage}']!=s[f'cuts{stage}']:
                    first[f'cuts{stage}']={'tick':q['tick'],'std20':q[f'cuts{stage}'],arm:s[f'cuts{stage}']}
                if f'curve{stage}_above_0.001' in first:continue
                left=remaining(s,paths[arm],stage==10);right=remaining(q,paths['std20'],stage==10)
                d=curve_diff(left,right)
                for threshold in (1e-7,.001):
                    tag=f'curve{stage}_above_{threshold}'
                    if d>threshold and tag not in first:first[tag]={'tick':q['tick'],'max_normalized_arclength_gap_m':d}
        results['std20_vs_'+arm]=first
    write(base/'timeline.json',results)

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory',type=Path)
    arg=parser.parse_args()
    for d in (arg.directory,arg.directory/'secondary'):describe(d)
