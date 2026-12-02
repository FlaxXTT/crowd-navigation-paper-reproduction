"""Run the two registered formulas on the four shared request streams (Python 3.11+)."""

import argparse
import csv
import filecmp
import os
import platform
import runpy
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
REFERENCE = HERE.parent / 'seed/run_seeds.py'
helpers = runpy.run_path(str(REFERENCE))
sha, verify, read_json, save_json = (helpers[k] for k in ('sha', 'verify', 'read_json', 'save_json'))
VARIANTS, BASE, LOGS, OLD = (helpers[k] for k in ('VARIANTS', 'BASE', 'LOGS', 'OLD'))
SEEDS = (OLD, 42001, 42002, 42003)
FORMS = ('signed', 'absolute')
MOTION = tuple(n for n in LOGS if n != 'timing.csv')


def rel(path):
    return path.relative_to(ROOT).as_posix()


def write_csv(name, rows):
    with (HERE / name).open('w', encoding='utf-8', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def raw(seed, form, variant):
    return HERE / 'raw' / str(seed) / form / variant


def prepare():
    receipt = read_json(ROOT / 'freeze/blind.json')['files']
    path = helpers['old_path']('std') / 'run.json'
    verify(path, receipt[rel(path)])
    signature = read_json(path)['inputs']
    sources = signature['sources_sha256']
    for key, expected in sources.items():
        if receipt[key] != expected:
            raise ValueError(key)
        verify(ROOT / key, expected)
    for key in ('experiment/run.py', 'experiment/metrics.md', 'experiment/scenes/ut_one.scene',
                'experiment/scenes/ut_one.json', 'runs/blind/tables/table1_ut_one.csv'):
        verify(ROOT / key, receipt[key])
    for v in VARIANTS:
        for name in ('run.json', *LOGS):
            path = helpers['old_path'](v) / name
            verify(path, receipt[rel(path)])

    module = runpy.run_path(str(ROOT / 'experiment/scenes.py'))
    original = ROOT / 'experiment/scenes/ut_one.scene'
    original_rows = original.read_text(encoding='ascii').splitlines()
    header = 2 + int(original_rows[0].split()[1])

    def structure(rows):
        return rows[:header], [[row.split()[i] for i in (0, 6, 7, 8)] for row in rows[header:]]

    scenes = {}
    for seed in SEEDS:
        directory = HERE / 'inputs' / str(seed)
        directory.mkdir(parents=True, exist_ok=True)
        module['uturn'].__globals__['SEED'] = seed
        module['write_scene'].__globals__['HERE'] = directory
        module['write_scene']('ut_one', module['uturn'](False, False))
        scene = directory / 'scenes/ut_one.scene'
        verify(scene.with_suffix('.json'), receipt['experiment/scenes/ut_one.json'])
        if structure(scene.read_text(encoding='ascii').splitlines()) != structure(original_rows):
            raise ValueError(f'Structure or scheduling changed at {seed}')
        if seed == OLD:
            verify(scene, signature['input_sha256'])
        scenes[seed] = scene
    if len({sha(p) for p in scenes.values()}) != len(SEEDS):
        raise ValueError('Duplicate seeds or request streams')

    build = HERE / 'build'
    build.mkdir(exist_ok=True)
    local = ROOT / 'experiment/local.cpp'
    original_source = local.read_bytes()
    before, after = b'direction_cost+fraction-1', b'direction_cost+std::abs(fraction-1)'
    if original_source.count(before) != 1:
        raise ValueError('Expected exactly one signed speed expression')
    modified = build / 'local.cpp'
    modified.write_bytes(original_source.replace(before, after))
    (build / 'model.hpp').write_bytes((ROOT / 'experiment/model.hpp').read_bytes())
    verify(build / 'model.hpp', sources['experiment/model.hpp'])
    compiler = subprocess.check_output(['g++', '--version'], text=True).splitlines()[0]
    if compiler != signature['compiler']:
        raise ValueError(compiler)
    manifest_path = HERE / 'provenance.json'
    existing = read_json(manifest_path) if manifest_path.exists() else None
    binaries = {}
    builds = {}
    for form in FORMS:
        binary = build / (form + '.exe')
        command = [*signature['build_command'][:-1], rel(binary)]
        if form == 'absolute':
            command[command.index('experiment/local.cpp')] = rel(modified)
        source = modified if form == 'absolute' else local
        if existing:
            build_record = existing['builds'][form]
            if (command, sha(source)) != (build_record['command'], build_record['local_sha256']):
                raise ValueError(f'{form} compile provenance mismatch')
            verify(binary, build_record['binary_sha256'])
        else:
            subprocess.run(command, check=True, cwd=ROOT,
                           env=dict(os.environ, TMP=str(build), TEMP=str(build), TMPDIR=str(build)))
        builds[form] = dict(command=command, local_sha256=sha(source), binary_sha256=sha(binary))
        binaries[form] = binary
    provenance = dict(protocol_sha256=sha(HERE / 'protocol.md'), runner_sha256=sha(Path(__file__)),
                      helper_sha256=sha(REFERENCE), receipt_sha256=sha(ROOT / 'freeze/blind.json'),
                      paper_table_sha256=sha(ROOT / 'comparison/paper_tables.csv'), sources_sha256=sources,
                      compiler=compiler, python=sys.version, platform=platform.platform(), builds=builds,
                      input_sha256={str(s): sha(p) for s, p in scenes.items()})
    if existing and existing != provenance:
        raise ValueError('Existing run provenance differs')
    save_json(manifest_path, provenance)
    return scenes, binaries, provenance


def run_one(seed, form, variant, scene, binary, provenance):
    destination = raw(seed, form, variant)
    destination.parent.mkdir(parents=True, exist_ok=True)
    expected = dict(seed=seed, formula=form, variant=variant,
                    input_sha256=provenance['input_sha256'][str(seed)],
                    binary_sha256=provenance['builds'][form]['binary_sha256'])
    if destination.exists():
        record = read_json(destination / 'run.json')
        if any(record[k] != value for k, value in expected.items()):
            raise ValueError(f'Run provenance mismatch {destination}')
        for name in LOGS:
            verify(destination / name, record['outputs'][name])
    else:
        temp = Path(tempfile.mkdtemp(prefix=variant+'.', dir=destination.parent))
        command = [rel(binary), rel(scene), variant, rel(temp)]
        attempt = subprocess.run(command, cwd=ROOT, capture_output=True)
        if attempt.returncode:
            (temp / 'stderr.txt').write_bytes(attempt.stderr)
            (temp / 'stdout.txt').write_bytes(attempt.stdout)
            raise RuntimeError(f'{command} returned {attempt.returncode}, see {temp}')
        hashes = {name: sha(temp / name) for name in LOGS}
        save_json(temp / 'run.json', dict(expected, cwd='project root', command=command, outputs=hashes))
        temp.rename(destination)
    print(f'{seed} {form} {variant} verified', flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--jobs', type=int, default=12)
    args = parser.parse_args()
    scenes, binaries, provenance = prepare()
    failed = []
    with ThreadPoolExecutor(max_workers=args.jobs) as pool:
        futures = {pool.submit(run_one, s, f, v, scenes[s], binaries[f], provenance): (s, f, v)
                   for s in SEEDS for f in FORMS for v in VARIANTS}
        for task in as_completed(futures):
            try:
                task.result()
            except Exception as error:
                failed.append(dict(zip(('seed', 'formula', 'variant'), futures[task]), error=str(error)))
                print(failed[-1], flush=True)
    save_json(HERE / 'execution_failures.json', failed)
    replays = []
    for v in VARIANTS:
        for name in MOTION:
            original = helpers['old_path'](v) / name
            replay = raw(OLD, 'signed', v) / name
            replays.append(dict(variant=v, file=name, frozen_sha256=sha(original),
                                replay_sha256=sha(replay) if replay.is_file() else None,
                                byte_equal=replay.is_file() and filecmp.cmp(original, replay, shallow=False)))
    write_csv('frozen_replays.csv', replays)
    if failed or any(not row['byte_equal'] for row in replays):
        raise SystemExit('Run errors or mismatches recorded')


if __name__ == '__main__':
    main()
