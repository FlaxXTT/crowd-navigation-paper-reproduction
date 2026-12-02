"""Build a named post-unblinding revision and run sealed scenes or paired new inputs."""
import argparse
import concurrent.futures
import hashlib
import json
import os
from pathlib import Path
import runpy
import subprocess
import tempfile

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
EXP=ROOT/'experiment'
FILES=('sim.cpp','model.hpp','planning.cpp','local.cpp')
PRIMARY=20201203
HOLDOUT=(61001,61002,61003)
CASES=runpy.run_path(str(EXP/'run.py'))['CASES']


def sha(path):
    with path.open('rb') as s: return hashlib.file_digest(s,'sha256').hexdigest()


def save(path, data):
    path.write_text(json.dumps(data,indent=2),encoding='utf-8')


def run(arm, out, jobs, scenes, variants, seeds):
    receipt=json.loads((ROOT/'freeze/blind.json').read_text())['files']
    baseline=json.loads((ROOT/'runs/blind/raw/ut_one__std/run.json').read_text())['inputs']
    for k,h in baseline['sources_sha256'].items():
        if sha(ROOT/k)!=h or receipt[k]!=h: raise ValueError(f'Frozen source mismatch: {k}')
    out.mkdir(parents=True,exist_ok=True)
    build=out/'build'/arm
    build.mkdir(parents=True,exist_ok=True)
    sources={f:EXP/f for f in FILES}
    architecture=arm.removesuffix('_abs')
    if architecture in ('heading','combined'):
        for f in ['sim.cpp','model.hpp']: sources[f]=HERE/'src'/f
    if architecture in ('contact','combined'): sources['local.cpp']=HERE/'src/local.cpp'
    if architecture in ('planner','combined'): sources['planning.cpp']=HERE/'src/planning.cpp'
    contents={f:path.read_bytes() for f,path in sources.items()}
    if arm.endswith('_abs'):
        signed=b'direction_cost+fraction-1'
        if contents['local.cpp'].count(signed)!=1: raise ValueError('Unknown speed cost expression')
        contents['local.cpp']=contents['local.cpp'].replace(signed,b'direction_cost+std::abs(fraction-1)')
    compiler=os.environ.get('CXX','g++')
    compiler_version=subprocess.check_output([compiler,'--version'],text=True).splitlines()[0]
    binary=build/('sim.exe' if os.name=='nt' else 'sim')
    command=[compiler,'-std=c++17','-O3','-DNDEBUG','-I'+str(EXP/'vendor'),
             *[f for f in FILES if f.endswith('.cpp')],'-o',binary.name]
    spec=dict(files={f:hashlib.sha256(data).hexdigest() for f,data in contents.items()},compiler=compiler_version,command=command,
              freeze=json.loads((ROOT/'freeze/blind.json').read_text())['zip_sha256'])
    stamp=build/'provenance.json'
    if stamp.exists():
        saved=json.loads(stamp.read_text())
        if saved['spec']!=spec or saved['binary']!=sha(binary):
            raise ValueError(f'Inputs changed; use a new output directory: {build}')
    else:
        for f,data in contents.items(): (build/f).write_bytes(data)
        subprocess.run(command,cwd=build,check=True)
        save(stamp,dict(spec=spec,binary=sha(binary)))

    schedule=[]
    for seed in seeds:
        if seed!=PRIMARY:
            module=runpy.run_path(str(EXP/'scenes.py'))
            input_dir=out/'inputs'/str(seed)
            input_dir.parent.mkdir(parents=True,exist_ok=True)
            with tempfile.TemporaryDirectory(dir=input_dir.parent) as tmp:
                generated=Path(tmp)/'generated'
                generated.mkdir()
                module['uturn'].__globals__['SEED']=seed
                module['write_scene'].__globals__['HERE']=generated
                module['write_scene']('ut_one',module['uturn'](False,False))
                try:
                    generated.rename(input_dir)
                except OSError:
                    if not input_dir.is_dir(): raise
                    if any(sha(file)!=sha(input_dir/file.relative_to(generated))
                           for file in (generated/'scenes').iterdir()):
                        raise ValueError(f'Existing inputs changed: {input_dir}')
        for scene,registered in CASES.items():
            if scenes and scene not in scenes:continue
            only_one_way=seed!=PRIMARY or arm.endswith('_abs')
            if only_one_way and scene!='ut_one':continue
            source=(EXP if seed==PRIMARY else input_dir)/'scenes'/(scene+'.scene')
            if seed==PRIMARY and sha(source)!=receipt[source.relative_to(ROOT).as_posix()]:
                raise ValueError(f'Scene checksum mismatch: {scene}')
            for v in registered:
                if variants and v not in variants:continue
                if only_one_way and v=='ca':continue
                schedule.append((seed,scene,v,source))
    if not schedule: raise ValueError('No registered cases selected')

    def one(item):
        seed,scene,v,source=item
        raw=out/arm/str(seed)/'raw'
        raw.mkdir(parents=True,exist_ok=True)
        dest=raw/(scene+'__'+v)
        inputs=dict(seed=seed,scene=scene,variant=v,scene_sha256=sha(source),exe_sha256=sha(binary))
        if dest.is_dir():
            record=json.loads((dest/'run.json').read_text())
            if record['inputs']!=inputs or any(sha(dest/f)!=h for f,h in record['outputs'].items()):
                raise ValueError(f'Stale or incomplete case: {dest}')
            return
        with tempfile.TemporaryDirectory(dir=raw) as tmp:
            stage=Path(tmp)/'result'
            subprocess.run([str(binary),os.path.relpath(source,ROOT),v,os.path.relpath(stage,ROOT)],cwd=ROOT,check=True)
            hashes={f:sha(stage/f) for f in ('events.csv','frames.csv','individuals.csv','trace.csv','timing.csv')}
            save(stage/'run.json',dict(inputs=inputs,outputs=hashes))
            stage.rename(dest)
    with concurrent.futures.ThreadPoolExecutor(max_workers=jobs) as pool:
        for _ in pool.map(one,schedule): pass
    print(f'{arm}: {len(schedule)} registered runs complete',flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--arm',choices=['frozen','heading','contact','planner','combined','frozen_abs','combined_abs'],default='combined')
    p.add_argument('--output',type=Path,default=HERE/'ablation')
    p.add_argument('--jobs',type=int,default=8)
    p.add_argument('--scene',choices=CASES,action='append')
    p.add_argument('--variant',action='append')
    p.add_argument('--seed',type=int,action='append')
    a=p.parse_args()
    run(a.arm,a.output.resolve(),a.jobs,a.scene,a.variant,a.seed or [PRIMARY,*HOLDOUT])
