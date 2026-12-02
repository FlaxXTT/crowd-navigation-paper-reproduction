"""Recompute contrasts from raw individuals, verify pairing, then export the entire result matrix."""
import csv
import json
import math
from pathlib import Path
from statistics import mean

from run import CASES, EXP, HERE, ROOT, PRIMARY, HOLDOUT, sha


ARMS=('frozen','heading','contact','planner','combined','frozen_abs','combined_abs')
CONTROLS={'std20':'std','std05':'std','std01s':'std','streams20':'streams',
          'streams05':'streams','streams01s':'streams','complete':'std'}


def read_csv(path):
    with path.open(encoding='utf-8-sig',newline='') as stream:
        return list(csv.DictReader(stream))


def write_csv(path, records):
    with path.open('w',encoding='utf-8',newline='') as stream:
        w=csv.DictWriter(stream,fieldnames=records[0].keys())
        w.writeheader();w.writerows(records)


def source(arm,seed,name):
    if arm=='frozen' and seed==PRIMARY:return ROOT/'runs/blind/raw'/name
    if arm in ('heading','frozen'):return HERE/'bench/raw'/str(seed)/arm/name
    return HERE/'ablation'/arm/str(seed)/'raw'/name


def summarize():
    dest=HERE/'results'
    dest.mkdir(exist_ok=True)
    paper={(r['scene'],r['variant']):r for r in read_csv(ROOT/'comparison/paper_tables.csv')}
    summaries=[]; contrasts=[]; scores=[]; matrix=[]; trajectory_metrics=[]; common_records=[]
    expectations={};verified=0
    for seed in (PRIMARY,*HOLDOUT):
        for arm in ARMS:
            by_key={}; common_people={}
            for scene,variants in CASES.items():
                for variant in variants:
                    single_ut=seed!=PRIMARY or arm.endswith('_abs')
                    if single_ut and (scene!='ut_one' or variant=='ca'): continue
                    name=scene+'__'+variant
                    p=source(arm,seed,name)
                    record=json.loads((p/'run.json').read_text())
                    inputs=record['inputs']
                    h=next(inputs[k] for k in ('input_sha256','scene_sha256','input') if k in inputs)
                    if expectations.setdefault((seed,scene),h)!=h: raise ValueError(f'Unpaired inputs: {p}')
                    for f,digest in record['outputs'].items():
                        if sha(p/f)!=digest:raise ValueError(f'Changed {p/f}')
                    verified+=1
                    people=read_csv(p/'individuals.csv')
                    frame=read_csv(p/'frames.csv')[-1]
                    assert len(people)==int(frame['admitted']) and sum(int(r['arrived']) for r in people)==int(frame['arrived'])
                    assert math.isclose(sum(float(r['dist']) for r in people),float(frame['total_dist']),rel_tol=1e-8,abs_tol=1e-4)
                    eligible=[r for r in people if r['arrived']=='1' and float(r['added'])>50 and float(r['end'])<300]
                    prefix=dict(seed=seed,arm=arm,scene=scene,variant=variant)
                    if scene.startswith('ut_'):
                        if scene=='ut_one':
                            common_people[variant]={r['id']:(float(r['end'])-float(r['added']),float(r['dist']))
                                                    for r in eligible}
                        row=dict(**prefix,admitted=len(people),arrived=int(frame['arrived']),eligible=len(eligible),
                                 time_s=mean(float(r['end'])-float(r['added']) for r in eligible) if eligible else None,
                                 distance_m=mean(float(r['dist']) for r in eligible) if eligible else None,
                                 speed_mps=mean(float(r['dist'])/(float(r['end'])-float(r['added'])) for r in eligible) if eligible else None,
                                 slow_s=mean(float(r['slow']) for r in eligible) if eligible else None,
                                 guard=int(frame['wall_guard']),path_fail=int(frame['path_fail']))
                        by_key[scene,variant]=row;summaries.append(row)
                    else:
                        main=[r for r in people if r['support']=='0']
                        arrivals=[float(r['end']) for r in main if r['arrived']=='1']
                        trajectory_metrics.append(dict(**prefix,admitted=len(main),arrived=len(arrivals),
                            last_arrival_s=max(arrivals,default=None),observed_end_s=frame['t']))
            errors=[];direction=0
            for v,b in CONTROLS.items():
                def contrast(key):
                    a,z=by_key['ut_one',v][key],by_key['ut_one',b][key]
                    return (a-z) if a is not None and z is not None else None
                target=float(paper['ut_one',v]['Time_mean'])-float(paper['ut_one',b]['Time_mean'])
                diff=contrast('time_s')
                if diff is not None:errors.append(abs(diff-target));direction+=int(diff*target>0)
                contrasts.append(dict(seed=seed,arm=arm,variant=v,control=b,paper_s=target,effect_s=diff,
                                      delta_distance_m=contrast('distance_m'),delta_speed_mps=contrast('speed_mps'),delta_eligible=contrast('eligible')))
                overlap=sorted(common_people[v].keys() & common_people[b].keys())
                dt=[]; distance_term=[]; pace_term=[]
                for identity in overlap:
                    ta,da=common_people[v][identity]
                    tb,db=common_people[b][identity]
                    pa,pb=ta/da,tb/db
                    dt.append(ta-tb)
                    distance_term.append((da-db)*(pa+pb)/2)
                    pace_term.append((pa-pb)*(da+db)/2)
                if dt:
                    assert abs(mean(distance_term)+mean(pace_term)-mean(dt))<1e-8
                    common_records.append(dict(seed=seed,arm=arm,variant=v,control=b,
                        n_common=len(dt),common_time_s=mean(dt),distance_term_s=mean(distance_term),
                        pace_term_s=mean(pace_term),composition_s=diff-mean(dt)))
            scores.append(dict(seed=seed,arm=arm,scored=len(errors),matched=direction,mae_s=mean(errors) if errors else None))
            for scene in ('ut_one','ut_two','ut_guide'):
                keys=[k for k,r in by_key.items() if k[0]==scene and r['time_s'] is not None and paper[k]['Time_mean']]
                if keys:
                    matrix.append(dict(arm=arm,seed=seed,scene=scene,comparable=len(keys),time_level_mae_s=mean(
                        abs(by_key[k]['time_s']-float(paper[k]['Time_mean'])) for k in keys)))
    for name,rows in [('uturn_metrics',summaries),('paired_effects',contrasts),('effects_score',scores),
                      ('levels_by_scene',matrix),('circle_demo',trajectory_metrics),('common_requests',common_records)]:
        write_csv(dest/(name+'.csv'),rows)
    held=[]
    for arm in ARMS:
        rows=[r for r in contrasts if r['arm']==arm and r['seed'] in HOLDOUT and r['effect_s'] is not None]
        assert len(rows)==21
        held.append(dict(arm=arm,n=len(rows),matches=sum(r['effect_s']*r['paper_s']>0 for r in rows),
                         effect_mae_s=mean(abs(r['effect_s']-r['paper_s']) for r in rows),
                         min_effect_s=min(r['effect_s'] for r in rows),max_effect_s=max(r['effect_s'] for r in rows)))
    write_csv(dest/'heldout.csv',held)
    print('Verified case records:',verified)
    for row in held:print(row)


if __name__=='__main__':summarize()
