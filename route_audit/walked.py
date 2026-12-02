"""Compare executed trajectories using directed physical cross-sections, with subframe interpolation."""
import csv
import json
import math
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPLAY = HERE/'replay'
OUT = HERE/'measurements'
TOL = 1e-7
CASES = {'10_standard': REPLAY/'std', '10_enhanced': REPLAY/'std20',
         '10_reject': REPLAY/'reject', '151_standard': REPLAY/'secondary/std',
         '151_enhanced': REPLAY/'secondary/std20', '151_reject': REPLAY/'secondary/reject'}


def read_lines(path):
    return [json.loads(line) for line in path.read_text(encoding='utf-8').splitlines() if line.strip()]


def cross(u,v):
    return u[0]*v[1]-u[1]*v[0]


def diff(a,b):
    return a[0]-b[0],a[1]-b[1]


def hits(frames,cuts):
    output=[]
    station=0.0
    for r in frames:
        p,q=r['p0'],r['p1']
        step=math.dist(p,q)
        assert abs(station-r['dist0'])<1e-7
        at=[]
        for c in cuts:
            a,b=c['a'],c['b']
            axis=diff(b,a)
            length=math.dist(a,b)
            u,v=cross(axis,diff(p,a)),cross(axis,diff(q,a))
            # Same half-open boundary convention as the frozen planner.
            if abs(u)<1e-8*length: u=0.
            if abs(v)<1e-8*length: v=0.
            if (u>=0)==(v>=0): continue
            alpha=u/(u-v)
            x,y=p[0]+alpha*(q[0]-p[0]),p[1]+alpha*(q[1]-p[1])
            along=(x-a[0])*axis[0]+(y-a[1])*axis[1]
            if -3e-7<=along<=length*length+3e-7:
                directed=c['id']*(1 if v>u else -1)
                at.append((alpha,directed,x,y))
        for alpha,directed,x,y in sorted(at):
            output.append(dict(cut=directed,t=(r['tick']+alpha)/10,station=station+alpha*step,x=x,y=y))
        station+=step
        assert abs(station-r['dist1'])<1e-7
    return output


def first_value_diff(a,b,field,tol):
    by_tick={r['tick']:r for r in b}
    for r in a:
        s=by_tick.get(r['tick'])
        if s and math.dist(r[field],s[field])>tol:
            return dict(tick=r['tick'],time=(r['tick']+(field in ('p1','v1')))/10,
                        delta=math.dist(r[field],s[field]))
    return None


def fork_analysis(first,second,history_a,history_b):
    """First unequal physical portal choice and earliest shared downstream portal."""
    i=0
    while i<min(len(first),len(second)) and first[i]['cut']==second[i]['cut']:
        i+=1
    result=dict(shared_prefix=[v['cut'] for v in first[:i]],first_a=first[i:i+1],first_b=second[i:i+1])
    if i==len(first) and i==len(second):
        result['identical_crossings']=True
        return result
    candidates=[(max(j,k),j+k,j,k) for j in range(i,len(first)) for k in range(i,len(second))
                if first[j]['cut']==second[k]['cut']]
    if not candidates: return result
    _,_,j,k=min(candidates)
    def segment(rows,last,history):
        start=rows[i-1] if i else dict(cut='entry',t=history[0]['tick']/10,station=0,
                                      x=history[0]['p0'][0],y=history[0]['p0'][1])
        end=rows[last]
        return dict(start=start,end=end,distance=end['station']-start['station'],
                    intermediate=[v['cut'] for v in rows[i:last]])
    sa,sb=segment(first,j,history_a),segment(second,k,history_b)
    result.update(a=sa,b=sb,difference_b_minus_a=sb['distance']-sa['distance'])
    return result


def reduce_crossings(rows):
    reduced=[]
    for v in rows:
        if reduced and reduced[-1]['cut']==-v['cut']:
            reduced.pop()
        else:
            reduced.append(v)
    return reduced


def paired_frames(path,left,right):
    by_tick=[{r['tick']:r for r in run} for run in (left,right)]
    columns=['tick','t0_s','t1_s']
    vectors=('p0','p1','v0','att','pref','next')
    scalars=('dist0','dist1','route5','route10','accepted5','accepted10','stage10_status','cuts5','cuts10')
    for arm in ('standard','enhanced'):
        columns.extend(f'{arm}_{key}_{axis}' for key in vectors for axis in ('x','y'))
        columns.extend(f'{arm}_{key}' for key in scalars)
    columns+=['frame_end_position_gap_m','enhanced_minus_standard_accumulated_m']
    with path.open('w',newline='') as stream:
        writer=csv.DictWriter(stream,fieldnames=columns)
        writer.writeheader()
        for tick in sorted(set(by_tick[0])|set(by_tick[1])):
            result=dict(tick=tick,t0_s=tick/10,t1_s=(tick+1)/10)
            a,b=(lookup.get(tick) for lookup in by_tick)
            for r,arm in [(a,'standard'),(b,'enhanced')]:
                if r is None: continue
                for key in vectors:
                    result[f'{arm}_{key}_x'],result[f'{arm}_{key}_y']=r[key]
                for key in scalars:
                    result[f'{arm}_{key}']=r[key]
            if a and b:
                result['frame_end_position_gap_m']=math.dist(a['p1'],b['p1'])
                result['enhanced_minus_standard_accumulated_m']=b['dist1']-a['dist1']
            writer.writerow(result)


def corridor_distances(frames,outer):
    # The U's rectangular notch ends at the two re-entrant corners.
    inner=outer[5:7]
    x_tip=inner[0][0]
    assert inner[1][0]==x_tip
    mid_y=(inner[0][1]+inner[1][1])/2
    totals={'upper_m':0.,'turn_m':0.,'lower_m':0.}
    for r in frames:
        p,q=r['p0'],r['p1']
        breaks={0.,1.}
        for axis,level in [(0,x_tip),(1,mid_y)]:
            if (p[axis]<level<q[axis]) or (q[axis]<level<p[axis]):
                breaks.add((level-p[axis])/(q[axis]-p[axis]))
        parts=sorted(breaks)
        for lo,hi in zip(parts,parts[1:]):
            mid=(lo+hi)/2
            x=p[0]+mid*(q[0]-p[0]); y=p[1]+mid*(q[1]-p[1])
            area='turn_m' if x>=x_tip else ('upper_m' if y>mid_y else 'lower_m')
            totals[area]+=(hi-lo)*math.dist(p,q)
    assert abs(sum(totals.values())-frames[-1]['dist1'])<1e-7
    return totals


def main():
    OUT.mkdir(exist_ok=True)
    cuts=json.loads((REPLAY/'std20/cuts.json').read_text())
    histories={k:read_lines(p/'frames_id.jsonl') for k,p in CASES.items()}
    outer=json.loads((HERE.parent/'experiment/scenes/ut_one.json').read_text())['rings'][0]
    zones={k:corridor_distances(v,outer) for k,v in histories.items()}
    (OUT/'corridor_distances.json').write_text(json.dumps(zones,indent=2),encoding='utf-8')
    for identity in (10,151):
        paired_frames(OUT/f'paired_frames_id{identity}.csv',histories[f'{identity}_standard'],
                      histories[f'{identity}_enhanced'])
    paths={k:hits(rows,cuts) for k,rows in histories.items()}
    with (OUT/'physical_crossings.csv').open('w',newline='') as stream:
        writer=csv.DictWriter(stream,fieldnames=['run','cut','t','station','x','y'])
        writer.writeheader()
        for run,rows in paths.items():
            writer.writerows(dict(run=run,**v) for v in rows)
    summary={}
    for a,b in [('10_standard','10_enhanced'),('10_reject','10_enhanced'),
                ('151_standard','151_enhanced'),('151_reject','151_enhanced')]:
        left,right=histories[a],histories[b]
        assert left[0]['id']==right[0]['id']
        result=dict(a=a,b=b,entry_tick_a=left[0]['tick'],entry_tick_b=right[0]['tick'],
                    start_gap_m=math.dist(left[0]['p0'],right[0]['p0']),
                    end_gap_m=math.dist(left[-1]['p1'],right[-1]['p1']),
                    total_a_m=left[-1]['dist1'],total_b_m=right[-1]['dist1'],
                    total_delta_m=right[-1]['dist1']-left[-1]['dist1'],
                    end_a_s=(left[-1]['tick']+1)/10,end_b_s=(right[-1]['tick']+1)/10,
                    raw_fork=fork_analysis(paths[a],paths[b],left,right),
                    reduced_fork=fork_analysis(reduce_crossings(paths[a]),reduce_crossings(paths[b]),left,right))
        for field in ('p0','v0','att','pref','next','p1','v1'):
            result['first_'+field]=first_value_diff(left,right,field,TOL)
        result['first_mm_position']=first_value_diff(left,right,'p1',.001)
        summary[a+'__'+b]=result
    # Use the physical fork/rejoin pair determined from the Standard/enhanced comparison
    # for the one-event control as well, even when both control arms take the same channel.
    fork=summary['10_standard__10_enhanced']['raw_fork']
    if 'a' in fork:
        gate1,gate2=fork['a']['start']['cut'],fork['a']['end']['cut']
        measured={}
        for k in ('10_standard','10_enhanced','10_reject'):
            first=next(h for h in paths[k] if h['cut']==gate1)
            last=next(h for h in paths[k] if h['cut']==gate2 and h['t']>first['t'])
            measured[k]=dict(start=first,end=last,walked_m=last['station']-first['station'])
        summary['same_gate_pair_id10']=measured
    (OUT/'walked.json').write_text(json.dumps(summary,indent=2),encoding='utf-8')


if __name__=='__main__':
    main()
