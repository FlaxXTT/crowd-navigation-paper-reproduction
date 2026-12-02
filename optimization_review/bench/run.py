"""Run the preregistered heading experiment. Invoke from any working directory."""
import argparse
import hashlib
import json
import os
import runpy
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
FIRST = 20201203
HOLDOUT = (61001, 61002, 61003)
LOGS = ('frames.csv', 'individuals.csv', 'events.csv', 'trace.csv', 'timing.csv')
FILES = ('sim.cpp', 'planning.cpp', 'local.cpp', 'model.hpp')
EXP = ROOT / 'experiment'


def digest(p):
    with p.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def save(path, obj):
    path.write_text(json.dumps(obj, indent=2), encoding='utf-8')


def rel(p):
    return p.relative_to(ROOT).as_posix()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--jobs', type=int, default=10)
    args = parser.parse_args()
    receipt = json.loads((ROOT/'freeze/blind.json').read_text())['files']
    frozen = ROOT/'runs/blind'
    def checked(p):
        if digest(p) != receipt[rel(p)]:
            raise ValueError(f'Sealed file differs: {p}')
    for key in receipt:
        if key.startswith(('experiment/', 'runs/blind/raw/', 'runs/blind/tables/')):
            checked(ROOT/key)
    cases = runpy.run_path(str(EXP/'run.py'))['CASES']
    binaries = {}
    build = HERE/'build'
    build.mkdir(exist_ok=True)
    builds = {}
    version = subprocess.check_output(['g++','--version'],text=True).splitlines()[0]
    ref = json.loads((frozen/'raw/ut_one__std/run.json').read_text())['inputs']
    if version != ref['compiler']:
        raise ValueError(f'Different compiler: {version}')
    for arm, src in [('frozen',EXP),('heading',HERE/'snapshot')]:
        binary = build/(arm+'.exe' if os.name=='nt' else arm)
        command = ['g++','-std=c++17','-O3','-DNDEBUG','-Iexperiment/vendor',
                   *(rel(src/f) for f in FILES if f.endswith('.cpp')), '-o', rel(binary)]
        spec = {'compiler':version, 'command':command,
                'sources':{rel(src/f):digest(src/f) for f in FILES},
                'vendor':{k:v for k,v in ref['sources_sha256'].items() if k.startswith('experiment/vendor/')}}
        stamp = build/(arm+'.json')
        if stamp.exists():
            previous = json.loads(stamp.read_text())
            if previous['inputs'] != spec or digest(binary) != previous['sha256']:
                raise ValueError(f'Build differs: {arm}')
        else:
            subprocess.run(command,cwd=ROOT,check=True,env=dict(os.environ,TMP=str(build),TEMP=str(build),TMPDIR=str(build)))
            save(stamp,{'inputs':spec,'sha256':digest(binary)})
        builds[arm] = json.loads(stamp.read_text())
        binaries[arm] = binary
    scenes = runpy.run_path(str(EXP/'scenes.py'))
    inputs = {(FIRST,s):EXP/'scenes'/(s+'.scene') for s in cases}
    for seed in HOLDOUT:
        folder = HERE/'inputs'/str(seed)
        folder.mkdir(parents=True, exist_ok=True)
        scenes['uturn'].__globals__['SEED'] = seed
        scenes['write_scene'].__globals__['HERE'] = folder
        scenes['write_scene']('ut_one',scenes['uturn'](False,False))
        inputs[seed,'ut_one'] = folder/'scenes/ut_one.scene'
        if digest(folder/'scenes/ut_one.json') != receipt['experiment/scenes/ut_one.json']:
            raise ValueError('Altered geometry')
    if len({digest(inputs[seed,'ut_one']) for seed in (FIRST,*HOLDOUT)}) != 4:
        raise ValueError('Duplicate request streams')
    check_source = HERE/'heading_checks.cpp'
    check_binary = build/'heading_checks.exe'
    cmd = ['g++','-std=c++17','-O3','-DNDEBUG','-I'+rel(HERE/'snapshot'),'-Iexperiment/vendor',
           rel(check_source),rel(HERE/'snapshot/local.cpp'),rel(HERE/'snapshot/planning.cpp'),'-o',rel(check_binary)]
    subprocess.run(cmd,cwd=ROOT,check=True)
    check = subprocess.check_output([str(check_binary)],cwd=ROOT,text=True).strip()
    save(HERE/'heading_checks.json',{'command':cmd,'source':digest(check_source),'result':check})
    save(HERE/'provenance.json',{'protocol':digest(HERE/'protocol_heading.md'),'runner':digest(Path(__file__)),
                                 'freeze_receipt':digest(ROOT/'freeze/blind.json'),'paper_tables':digest(ROOT/'comparison/paper_tables.csv'),
                                 'scene_generator':digest(EXP/'scenes.py'),'summarizer':digest(EXP/'summarize.py'),
                                 'python':sys.version,'jobs':args.jobs,'builds':builds,
                                 'inputs':{rel(p):digest(p) for p in inputs.values()}})
    def run(task):
        seed,arm,scene,variant = task
        dest = HERE/'raw'/str(seed)/arm/(scene+'__'+variant)
        source = inputs[seed,scene]
        signature = {'seed':seed,'arm':arm,'scene':scene,'variant':variant,'input':digest(source),'binary':builds[arm]['sha256']}
        if dest.exists():
            record = json.loads((dest/'run.json').read_text())
            if record['inputs'] != signature or any(digest(dest/f) != record['outputs'][f] for f in LOGS):
                raise ValueError(f'Existing run differs: {dest}')
        else:
            temp = Path(tempfile.mkdtemp(prefix=variant+'.',dir=dest.parent))
            command = [rel(binaries[arm]), rel(source), variant, rel(temp)]
            subprocess.run(command,cwd=ROOT,check=True)
            save(temp/'run.json',{'inputs':signature,'command':command,'outputs':{f:digest(temp/f) for f in LOGS}})
            temp.rename(dest)
        if seed == FIRST and arm == 'frozen':
            checks = {f:digest(dest/f) == receipt[rel(frozen/'raw'/dest.name/f)] for f in LOGS if f != 'timing.csv'}
            if not all(checks.values()):
                raise ValueError(f'Replay mismatch: {checks}')
            save(HERE/'replay.json',{'case':dest.name,'seed':seed,'byte_identical':checks})
        return dest.name,arm,seed
    tasks = [(FIRST,'frozen','ut_one','std')]
    tasks += [(FIRST,'heading',s,v) for s,variants in cases.items() for v in variants]
    tasks += [(seed,a,'ut_one',v) for seed in HOLDOUT for v in cases['ut_one'] if v != 'ca' for a in binaries]
    for seed,arm in sorted({(s,a) for s,a,_,_ in tasks}):
        (HERE/'raw'/str(seed)/arm).mkdir(parents=True,exist_ok=True)
    with ThreadPoolExecutor(max_workers=args.jobs) as pool:
        pending = [pool.submit(run,t) for t in tasks]
        for i,f in enumerate(as_completed(pending),1):
            print(i,'/',len(tasks),*f.result(),flush=True)


if __name__ == '__main__':
    main()
