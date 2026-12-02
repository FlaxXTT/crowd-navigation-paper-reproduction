"""Recompute the registered outcomes from recorded individual journeys (standard library)."""

import csv
import filecmp
import math
from decimal import Decimal
from statistics import fmean

from run import (BASE, FORMS, HERE, LOGS, MOTION, OLD, REFERENCE, ROOT, SEEDS, VARIANTS, helpers,
                 raw, read_json, rel, save_json, sha, verify, write_csv)

METRICS = {'eligible': 'N', 'distance_m': 'Dist_mean', 'time_s': 'Time_mean',
           'speed_mps': 'AvgSpeed_mean', 'slow_time_s': 'SlowTime_mean'}


def read_csv(path):
    with path.open(encoding='utf-8', newline='') as stream:
        return list(csv.DictReader(stream))


def direction(a, b):
    if a == 0 or b == 0:
        return 'both_zero' if a == b else 'one_zero'
    return 'same' if (a > 0) == (b > 0) else 'opposite'


def summarize(seed, form, variant, manifest):
    folder = raw(seed, form, variant)
    record = read_json(folder / 'run.json')
    if (record['seed'], record['formula'], record['variant'], record['input_sha256'], record['binary_sha256']) != (
            seed, form, variant, manifest['input_sha256'][str(seed)], manifest['builds'][form]['binary_sha256']):
        raise ValueError(folder)
    for name in LOGS:
        verify(folder / name, record['outputs'][name])
    people = read_csv(folder / 'individuals.csv')
    frames = read_csv(folder / 'frames.csv')
    last = frames[-1]
    if len(frames) != 3000 or float(last['t']) != 300 or int(last['requests_due']) != 900:
        raise ValueError(f'Incomplete simulation {folder}')
    if ({int(r['id']) for r in people} != set(range(len(people))) or
            any((r['support'], r['direction']) != ('0', '0') for r in people)):
        raise ValueError(f'Unexpected IDs, directions or supporting agents {folder}')
    admitted = len(people)
    arrived = sum(int(r['arrived']) for r in people)
    if (admitted, arrived, admitted-arrived) != tuple(int(last[k]) for k in ('admitted', 'arrived', 'n')):
        raise ValueError(f'Frame and journey counts disagree {folder}')
    eligible = [p for p in people if p['arrived']=='1' and float(p['added'])>50 and float(p['end'])<300]
    if not eligible:
        raise ValueError(f'No eligible journeys {folder}')
    times = [float(p['end'])-float(p['added']) for p in eligible]
    distances = [float(p['dist']) for p in eligible]
    speeds = [d / t for d, t in zip(distances, times) if t > 0]
    if len(speeds) != len(times):
        raise ValueError(f'Nonpositive travel time {folder}')
    return dict(seed=seed, formula=form, variant=variant, requests_due=900, admitted=admitted, arrived=arrived,
                censored=admitted-arrived, eligible=len(eligible), distance_m=fmean(distances),
                time_s=fmean(times), speed_mps=fmean(speeds), slow_time_s=fmean(float(p['slow']) for p in eligible))


def main():
    manifest = read_json(HERE / 'provenance.json')
    verify(HERE / 'protocol.md', manifest['protocol_sha256'])
    verify(HERE / 'run.py', manifest['runner_sha256'])
    verify(REFERENCE, manifest['helper_sha256'])
    verify(ROOT / 'freeze/blind.json', manifest['receipt_sha256'])
    receipt = read_json(ROOT / 'freeze/blind.json')['files']
    paper_path = ROOT / 'comparison/paper_tables.csv'
    verify(paper_path, manifest['paper_table_sha256'])
    paper = {r['variant']: r for r in read_csv(paper_path) if r['scene']=='ut_one'}
    controls_path = ROOT / 'runs/blind/tables/table1_ut_one.csv'
    verify(controls_path, receipt[rel(controls_path)])
    controls = {r['variant']: r for r in read_csv(controls_path)}
    assert not read_json(HERE / 'execution_failures.json')
    for seed in SEEDS:
        verify(HERE / 'inputs' / str(seed) / 'scenes/ut_one.scene', manifest['input_sha256'][str(seed)])
    for form in FORMS:
        verify(HERE / 'build' / (form+'.exe'), manifest['builds'][form]['binary_sha256'])
    replay_records = read_csv(HERE / 'frozen_replays.csv')
    assert len(replay_records) == 36
    assert {(x['variant'], x['file']) for x in replay_records} == {(v,n) for v in VARIANTS for n in MOTION}
    for row in replay_records:
        source = helpers['old_path'](row['variant']) / row['file']
        result = raw(OLD, 'signed', row['variant']) / row['file']
        verify(source, receipt[rel(source)])
        assert sha(source) == row['frozen_sha256'] == row['replay_sha256'] == sha(result)
        assert row['byte_equal'] == 'True' and filecmp.cmp(source, result, shallow=False)

    cells, shifts, comparisons, scores = [], [], [], []
    paired_effects = []
    for seed in SEEDS:
        runs = {}
        deltas = {}
        for form in FORMS:
            for v in VARIANTS:
                row = summarize(seed, form, v, manifest)
                if seed == OLD and form == 'signed':
                    ref = controls[v]
                    for key, col in {**METRICS, 'eligible':'NrAgents', 'admitted':'admitted', 'arrived':'arrived',
                                     'censored':'censored'}.items():
                        assert math.isclose(row[key], float(ref[col]), abs_tol=1e-10, rel_tol=1e-10), (v, key)
                runs[form, v] = row
                extras = {}
                for k, col in METRICS.items():
                    original = float(paper[v][col])
                    extras['paper_'+k] = original
                    extras['minus_paper_'+k] = row[k] - original
                cells.append(dict(row, **extras))
            group = []
            for v, baseline in BASE.items():
                row = dict(seed=seed, formula=form, variant=v, baseline=baseline)
                for key, column in METRICS.items():
                    obs = runs[form,v][key] - runs[form,baseline][key]
                    target = float(Decimal(paper[v][column]) - Decimal(paper[baseline][column]))
                    row.update({key:obs, 'paper_'+key:target, 'error_'+key:obs-target,
                                'direction_'+key:direction(obs,target)})
                row['absolute_time_error_s'] = abs(row['error_time_s'])
                comparisons.append(row)
                group.append(row)
                deltas[form, v] = row
            scores.append(dict(seed=seed, formula=form, comparisons=len(group),
                               time_same_direction=sum(r['direction_time_s']=='same' for r in group),
                               time_opposite_direction=sum(r['direction_time_s']=='opposite' for r in group),
                               time_zero=sum(r['time_s']==0 for r in group),
                               time_mae_s=fmean(r['absolute_time_error_s'] for r in group)))
        for v in VARIANTS:
            shifts.append(dict(seed=seed, variant=v, **{k:runs['absolute',v][k]-runs['signed',v][k]
                                                        for k in (*METRICS, 'admitted','arrived','censored')}))
        for v, b in BASE.items():
            before, after = deltas['signed',v], deltas['absolute',v]
            improvement = before['absolute_time_error_s']-after['absolute_time_error_s']
            paired_effects.append(dict(seed=seed, variant=v, baseline=b, signed_time_s=before['time_s'],
                                       absolute_time_s=after['time_s'], paper_time_s=before['paper_time_s'],
                                       signed_time_error_abs_s=before['absolute_time_error_s'],
                                       absolute_time_error_abs_s=after['absolute_time_error_s'],
                                       reduction_in_abs_error_s=improvement, closer=improvement>0,
                                       absolute_time_direction=after['direction_time_s'],
                                       signed_speed_mps=before['speed_mps'], absolute_speed_mps=after['speed_mps'],
                                       paper_speed_mps=before['paper_speed_mps'], signed_distance_m=before['distance_m'],
                                       absolute_distance_m=after['distance_m'], paper_distance_m=before['paper_distance_m']))
    datasets = {'configurations.csv':cells, 'comparisons.csv':comparisons, 'scores.csv':scores,
                'formula_shifts.csv':shifts, 'paired_effects.csv':paired_effects}
    for filename, rows in datasets.items():
        write_csv(filename, rows)
    heldout = [p for p in paired_effects if p['seed'] != OLD]
    summary = {'heldout':{'signed_matches':sum(direction(p['signed_time_s'],p['paper_time_s'])=='same' for p in heldout),
                          'absolute_matches':sum(p['absolute_time_direction']=='same' for p in heldout),
                          'comparisons':len(heldout), 'closer':sum(p['closer'] for p in heldout),
                          'signed_time_mae_s':fmean(p['signed_time_error_abs_s'] for p in heldout),
                          'absolute_time_mae_s':fmean(p['absolute_time_error_abs_s'] for p in heldout)},
               'completed_runs':len(cells), 'frozen_motion_replays':len(replay_records),
               'frozen_table_rows_matched':len(VARIANTS),
               'summary_rows':{name:len(rows) for name, rows in datasets.items()},
               'sha256':{name:sha(HERE / name) for name in (*datasets, 'run.py', 'analyze.py', 'protocol.md',
                                                           'provenance.json','execution_failures.json','frozen_replays.csv')}}
    save_json(HERE/'verification.json', summary)


if __name__ == '__main__':
    main()
