"""Assemble registered measurements and scope-checked review evidence without modifying the sealed scorer."""
import argparse
from collections import defaultdict
import json
from trial import HERE, ROOT, csv_out, save, sha, table

NAME = 'doors_friction_video3_aligned'


def load(path):
    return json.loads(path.read_text(encoding='utf8'))


def verify_run(folder, model, sealed):
    cases = list((folder/'raw').glob('*/receipt.json'))
    if len(cases) != 44:
        raise ValueError(f'Expected 44 completed conditions in {folder}')
    seed = folder.name
    for path in cases:
        receipt = load(path)
        scene, variant = path.parent.name.split('__')
        scene_hash = sha(folder/'inputs/scenes'/(scene+'.scene'))
        if seed in sealed['seeds'] and scene_hash != sealed['seeds'][seed][scene]:
            raise ValueError(f'Unsealed input {scene} at {seed}')
        if receipt['inputs'] != dict(executable=model, scene_sha256=scene_hash, variant=variant, ticks=None):
            raise ValueError(f'Input receipt mismatch at {path}')
        for file, digest in receipt['outputs'].items():
            if sha(path.parent/file) != digest:
                raise ValueError(f'Output digest mismatch at {path.parent/file}')
    return len(cases)


def report(seeds):
    lock = HERE/'locked/selection_81001_81003.json'
    method_file = HERE/'audit/method_verdict.json'
    perf = HERE/'selected_performance/doors_friction'
    audit, rubric = load(perf/'audit.json'), load(perf/'rubric.json')
    method, sealed = load(method_file), load(lock)
    config=sealed['config']
    for name,digest in config['files'].items():
        if sha(ROOT/name)!=digest:
            raise ValueError(f'Sealed source or evidence has changed: {name}')
    if sha(HERE/'deep/doors_friction/sim.exe')!=config['executable']:
        raise ValueError('The selected executable has changed')
    assert method['candidate'] == 'doors_friction/video3/aligned'
    assert len({r['id'] for r in method['checks']}) == 5
    method_points = 2*sum(r['status']=='pass' for r in method['checks'])
    method_unknown = 2*sum(r['status']=='unknown' for r in method['checks'])
    assert method_points == method['verified_points']
    assert audit['candidate']=='doors_friction' and audit['verified_csv']==65 and audit['primary_rows']==9
    assert rubric['stage_ranking_share']['top_three'] < 9 and not rubric['frame_and_scale']['tested_5500_6000']
    assert audit['cross_cpu_timing_scored'] is False and rubric['nine_absolute_values']['comparable_rows']==0
    # Registered 2/4/2/2 performance rubric. Procedure documented, absolute and scale unresolved.
    # Full top-three agreement is observed to fail. No fractional rule was registered.
    perf_points = rubric['methods']['weight']
    perf_unknown = rubric['nine_absolute_values']['weight'] + rubric['frame_and_scale']['weight']
    evidence = {str(p.relative_to(ROOT)):sha(p) for p in
                [lock,method_file,perf/'audit.json',perf/'rubric.json',perf/'verification.csv']}
    output = HERE/'acceptance'
    overall, breakdown, sections = [], [], []
    for seed in seeds:
        folder = HERE/'study'/NAME/str(seed)
        score_dir = folder/'score'
        automatic = load(score_dir/'score.json')
        count = verify_run(folder,sealed['config']['executable'],sealed)
        evidence[str((score_dir/'score.json').relative_to(ROOT))] = sha(score_dir/'score.json')
        earned, unknown = 0., 0.
        for row in table(score_dir/'sections.csv'):
            key = row['section']
            points, remaining = float(row['points']), float(row['unverified_points'])
            if key=='method':
                assert points==0 and remaining==10
                points, remaining = method_points, method_unknown
            if key=='performance':
                assert points==0 and remaining==10
                points, remaining = perf_points, perf_unknown
            earned += points
            unknown += remaining
            sections.append(dict(seed=seed,section=key,max_points=row['weight'],points=points,unverified=remaining))
        assert abs(automatic['verified_points']+method_points+perf_points-earned)<1e-8
        gate_results = automatic['gates']
        overall.append(dict(seed=seed,cohort='held_out' if str(seed) in sealed['seeds'] else 'discovery',
                            conditions=count,**automatic['numbers'],points=earned,unknown=unknown,
                            upper_bound=earned+unknown,**gate_results,passed=earned>90 and all(gate_results.values())))
        cells = defaultdict(list)
        for r in table(score_dir/'numeric.csv'):
            cells[r['scene'],r['field']].append(r)
        for (scene,field), rows in cells.items():
            breakdown.append(dict(seed=seed,scene=scene,field=field,hits=sum(r['passed']=='True' for r in rows),total=len(rows)))
    csv_out(output/'summary.csv',overall)
    csv_out(output/'numeric_by_metric.csv',breakdown)
    csv_out(output/'sections.csv',sections)
    save(output/'sources.json',evidence)
    for r in overall:
        print(r['seed'],r['ut_one'],r['ut_two'],r['ut_guide'],round(r['points'],2),r['passed'])


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('seeds',nargs='*',type=int,default=[20201203,71001,81001,81002,81003])
    report(parser.parse_args().seeds)
