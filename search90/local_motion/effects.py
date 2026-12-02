"""Recreate paired effects and hash-verify frozen+abs against archived one-way motion."""
import csv
import json
from pathlib import Path
from run import F, RAW, sha, summarize

def read(path):
    with path.open() as f:
        return list(csv.DictReader(f))

def main():
    summarize()
    arms={tuple(r[k] for k in ('ticks','name','scene','arm')):r for r in read(F/'results.csv')}
    printed={(r['scene'],r['variant']):r for r in read(Path('comparison/paper_tables.csv'))}
    effects=[]
    for (ticks,name,scene,arm),treat in arms.items():
        if arm in ('std','streams'):
            continue
        ab='streams' if arm.startswith('streams') else 'std'
        baseline=arms[ticks,name,scene,ab]
        row=dict(ticks=ticks,model=name,scene=scene,arm=arm,baseline=ab)
        for metric,paper in [('time','Time_mean'),('eligible','N'),('distance','Dist_mean'),('speed','AvgSpeed_mean'),('slow','SlowTime_mean')]:
            row[metric]=float(treat[metric])-float(baseline[metric])
            row['paper_'+metric]=float(printed[scene,arm][paper])-float(printed[scene,ab][paper])
        effects.append(row)
    with (F/'paired.csv').open('w',newline='') as fd:
        w=csv.DictWriter(fd,fieldnames=effects[0]);w.writeheader();w.writerows(effects)
    motion=('individuals.csv','events.csv','frames.csv','trace.csv')
    matches={}
    for arm in ('std','std20','streams','streams20'):
        p=RAW/'3000/control/ut_one'/arm
        archive=Path('independent_audit/diagnostics/speed_cost/raw/20201203/absolute')/arm
        matches[arm]={f:sha(p/f) for f in motion}
        assert all(matches[arm][f]==sha(archive/f) for f in motion)
    audit=json.loads((F/'angle_audit/summary.json').read_text())['results']
    (F/'verification.json').write_text(json.dumps(dict(frozen_abs_archive_matches=matches,
        total_author_candidate_checks=sum(r.get('all_candidates',0) for r in audit),
        angle_mismatches=sum(r.get('author_angle_mismatches',0) for r in audit),
        primary_source_hash=sha(F/'build/raw_angle/local.cpp'),diff_sha256=sha(F/'build/raw_angle/against_abs.diff'),
        raw_completed_sum=len(arms),angle_audit_runs=len(audit)),indent=2))

if __name__=='__main__':
    main()
