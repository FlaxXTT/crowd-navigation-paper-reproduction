"""Execute a candidate with one shared configuration across variants. Reserve final inputs behind a hash lock."""
import argparse
import hashlib
import json
import os
import runpy
import tempfile
from pathlib import Path
from trial import FROZEN_ABS,HERE,ROOT,batch,save,sha
from input_model import write

CASES=runpy.run_path(str(ROOT/'experiment/run.py'))['CASES']
FINAL={81001,81002,81003}


def binary(name):
    if name=='control':return FROZEN_ABS
    if name=='historical_kernel':return HERE/'historical_kernel/build/sim.exe'
    if name=='tangent':return HERE/'friction/build/sim.exe'
    if name in ('k15000','k60000','k120000','cap1'):
        return HERE/'friction_range/build'/name/'sim.exe'
    if name in ('raw','enum','float','clamp'):
        return runpy.run_path(str(HERE/'sampler.py'))['build'](name)
    external=HERE/'deep'/name/'sim.exe'
    if external.is_file():return external
    raise ValueError(name)


def inputs(seed,folder,layout,circle):
    all_inputs={}
    for s in ('ut_one','ut_two','ut_guide'):
        if layout in ('video','video2','video3'):
            all_inputs[s]=runpy.run_path(str(HERE/'inputs/uturn_inputs.py'))['write'](seed,s,folder)
        elif layout=='original':all_inputs[s]=write(seed,s,folder)
        else:raise ValueError(layout)
    if circle=='single':
        for s in ('circle','circle_guide'):all_inputs[s]=write(seed,s,folder)
    else:
        runpy.run_path(str(HERE/'inputs/circle_inputs.py'))['generate'](circle,folder)
        for s in ('circle','circle_guide'):all_inputs[s]=folder/'scenes'/(s+'.scene')
    if layout=='video3':
        all_inputs['demo']=runpy.run_path(str(HERE/'demo_geometry/recover.py'))['write'](folder,layout='snapped_video')
    elif layout=='video2':all_inputs['demo']=runpy.run_path(str(HERE/'inputs/demo_inputs.py'))['write'](folder,True)
    else:all_inputs['demo']=write(seed,'demo',folder)
    return all_inputs


def signature(model,layout,circle):
    files=[HERE/'study.py',HERE/'trial.py',HERE/'input_model.py',HERE/'inputs/uturn_inputs.py',
           HERE/'inputs/circle_inputs.py',ROOT/'experiment/scenes.py',HERE/'protocol.md',HERE/'score.py']
    if circle=='pixels':files.append(HERE/'inputs/circle_pixels.csv')
    if layout=='video2':files.append(HERE/'inputs/demo_inputs.py')
    if layout=='video3':
        files.extend([HERE/'inputs/demo_inputs.py',HERE/'demo_geometry/recover.py',HERE/'demo_geometry/calibration.json',
                      HERE/'demo_geometry/video_markers.csv'])
    files.extend([HERE/'behavior_checks/check.py',HERE/'behavior_checks/reference.json',
                  HERE/'flow_evidence/check.py',ROOT/'comparison/paper_tables.csv',ROOT/'paper.pdf',
                  HERE/'inputs/mmc1.mp4',ROOT/'freeze/blind.json',ROOT/'experiment/run.py'])
    if model=='doors_friction':
        files.extend([HERE/'door_build.py',HERE/'door_graph.inc',HERE/'deep/doors_friction/manifest.json',
                      HERE/'deep/doors_friction/planning.cpp',HERE/'friction_range/build/k60000/sim.cpp',
                      HERE/'friction_range/build/k60000/tangent.hpp',HERE/'historical_kernel/build/local.cpp',
                      HERE/'historical_kernel/kernel.hpp',HERE/'historical_kernel/avoid.inc',ROOT/'experiment/model.hpp',
                      HERE/'selection.md'])
        files.extend(p for p in (HERE/'historical_kernel/upstream').iterdir() if p.is_file())
        files.extend(p for p in (ROOT/'experiment/vendor').rglob('*') if p.is_file())
    return dict(model=model,layout=layout,circle=circle,executable=sha(binary(model)),
                files={str(p.relative_to(ROOT)):sha(p) for p in files})


def main():
    p=argparse.ArgumentParser();p.add_argument('--model',required=True);p.add_argument('--layout',default='video')
    p.add_argument('--circle',default='aligned',choices=['single','aligned','pixels'])
    p.add_argument('--seeds',nargs='+',type=int,default=[20201203]);p.add_argument('--jobs',type=int,default=8)
    p.add_argument('--scenes',nargs='+',choices=CASES);p.add_argument('--variants',nargs='+');p.add_argument('--ticks',type=int)
    p.add_argument('--lock',action='store_true');a=p.parse_args()
    config=signature(a.model,a.layout,a.circle)
    lock=HERE/'locked'/'selection_81001_81003.json'
    if a.lock:
        lock.parent.mkdir(exist_ok=True)
        if lock.exists():raise ValueError('This cohort already has a sealed selection')
        scene_hashes={}
        with tempfile.TemporaryDirectory() as tmp:
            for seed in sorted(FINAL):
                by_scene=inputs(seed,Path(tmp)/str(seed),a.layout,a.circle)
                scene_hashes[str(seed)]={s:sha(path) for s,path in by_scene.items()}
        with lock.open('x',encoding='utf8') as f:
            json.dump(dict(config=config,seeds=scene_hashes),f,indent=2,ensure_ascii=False)
        print('Locked',lock);return
    if FINAL.intersection(a.seeds):
        sealed=json.loads(lock.read_text(encoding='utf8'))
        if sealed['config']!=config or a.ticks or a.scenes or a.variants:
            raise ValueError('Reserved cohorts require the complete locked configuration')
    for seed in a.seeds:
        name=f'{a.model}_{a.layout}_{a.circle}'
        folder=HERE/'study'/name/str(seed)
        scenarios=inputs(seed,folder/'inputs',a.layout,a.circle)
        if seed in FINAL and {s:sha(p) for s,p in scenarios.items()}!=sealed['seeds'][str(seed)]:
            raise ValueError('Generated input differs from lock')
        jobs=[]
        for s,path in scenarios.items():
            if a.scenes and s not in a.scenes:continue
            variants=CASES['ut_one'] if s=='circle' else CASES[s]
            for v in variants:
                if a.variants and v not in a.variants:continue
                jobs.append((binary(a.model),path,v,folder/('raw' if not a.ticks else f'short_{a.ticks}')/(s+'__'+v),a.ticks))
        batch(jobs,a.jobs);print(name,seed,len(jobs),'complete',flush=True)


if __name__=='__main__':main()
