"""Rebuild one candidate and run four UTurn arms. Seed 20201203 only."""
import argparse
import csv
import hashlib
import json
import os
import shutil
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXP = ROOT / 'experiment'
AUDIT = ROOT / 'independent_audit/diagnostics/speed_cost'
ARMS = ('std', 'std20', 'streams', 'streams20')
SCENE = EXP / 'scenes/ut_one.scene'

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def plan_source(name):
    source = (EXP / 'planning.cpp').read_text()
    if name == 'body_margin':
        assert source.count('clearance = .5') == 1
        return source.replace('clearance = .5', 'clearance = .75')
    if name == 'disk_sight':
        old = 'double t=first_hidden(w,p,u,v);'
        assert source.count(old) == 1
        return source.replace('struct Site {', (HERE / 'disk_sight.inc').read_text() + '\nstruct Site {').replace(old, 'double t=disk_hidden(w,p,u,v);')
    if name == 'physical_edge':
        return source
    raise ValueError(name)

def build(name):
    record = json.loads((AUDIT / 'provenance.json').read_text()) 
    meta = record['builds']['absolute']
    for file, sha in record['sources_sha256'].items():
        assert digest(ROOT / file) == sha, file
    assert digest(SCENE) == record['input_sha256']['20201203']
    assert digest(AUDIT / 'build/local.cpp') == meta['local_sha256']
    if name == 'absolute':
        exe = AUDIT / 'build/absolute.exe'
        assert digest(exe) == meta['binary_sha256']
        return exe
    folder = HERE / 'build' / name
    folder.mkdir(parents=True, exist_ok=True)
    (folder / 'planning.cpp').write_text(plan_source(name), encoding='ascii')
    shutil.copyfile(EXP / 'model.hpp', folder / 'model.hpp')
    exe = folder / 'sim.exe'
    compiler = meta['command'].copy()
    compiler[compiler.index('experiment/planning.cpp')] = str(folder / 'planning.cpp')
    compiler[-1] = str(exe)
    local = AUDIT / 'build/local.cpp'
    if name == 'physical_edge':
        source = local.read_text()
        marker = 'signed char value=obstacle_decision(p,step,e);'
        assert source.count(marker)==1 and source.count('struct DiscNeighbor {')==1
        source = source.replace('struct DiscNeighbor {',(HERE/'physical_edge.inc').read_text()+'\nstruct DiscNeighbor {')
        source = source.replace(marker,'signed char value=obstacle_decision(p,step,strategy_boundary(w,e));')
        local = folder/'local.cpp'
        local.write_text(source,encoding='ascii')
        compiler[compiler.index(meta['command'][-3])] = str(local)
    key = dict(planner=digest(folder / 'planning.cpp'), local=digest(local), command=compiler, compiler=subprocess.check_output(['g++','--version'],text=True).splitlines()[0])
    manifest = folder / 'build.json'
    if not (manifest.exists() and exe.exists() and json.loads(manifest.read_text()) == {**key, 'binary':digest(exe)}):
        subprocess.run(compiler, check=True, cwd=ROOT, env=dict(os.environ, TMP=str(folder), TEMP=str(folder), TMPDIR=str(folder)))
        manifest.write_text(json.dumps({**key,'binary':digest(exe)},indent=2))
    return exe

def run(name, seconds, jobs, arms):
    binary = build(name)
    def one(arm):
        out = HERE / 'raw' / name / str(seconds) / arm
        receipt = out / 'run.json'
        inputs = dict(scene=digest(SCENE), binary=digest(binary), seconds=seconds, arm=arm)
        if receipt.exists():
            meta = json.loads(receipt.read_text())
            assert inputs == meta['inputs']
            assert all(digest(out / file) == sha for file,sha in meta['outputs'].items())
            return
        subprocess.run([str(binary), str(SCENE.relative_to(ROOT)), arm, str(out.relative_to(ROOT)), str(10 * seconds)], check=True, cwd=ROOT)
        outputs = {file.name:digest(file) for file in out.glob('*.csv')}
        assert len(outputs)==5
        receipt.write_text(json.dumps(dict(inputs=inputs,outputs=outputs),indent=2))
        print(name,seconds,arm,'complete',flush=True)
    with ThreadPoolExecutor(max_workers=jobs) as pool:
        list(pool.map(one, arms))

if __name__ == '__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('name',choices=['absolute','body_margin','disk_sight','physical_edge'])
    parser.add_argument('seconds',type=int,choices=[140,300])
    parser.add_argument('--jobs',type=int,default=3)
    parser.add_argument('--arms',nargs='+',choices=ARMS,default=ARMS)
    args=parser.parse_args()
    run(args.name,args.seconds,args.jobs,args.arms)
