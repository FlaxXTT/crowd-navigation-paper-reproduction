"""Execute registered discovery jobs using fixed configuration identities."""
import argparse
import json
import os
import subprocess
from concurrent.futures import ThreadPoolExecutor
from build import HERE,ROOT,MODELS,PREV,build,sha

ARMS=('std','std20','streams','streams20')
SEEDS=(20201203,71001)
def inputs(seed):
    assert seed in SEEDS
    d=ROOT/'search90/study/k5000_video2_aligned'/str(seed)/'inputs/scenes'
    if not (d/'ut_one.scene').is_file():raise FileNotFoundError(d)
    return d
def raw(seed,sec,model,scene,v):
    if seed==20201203 and model in ('k0','k240000'):
        return PREV/'raw'/str(sec)/('control' if model=='k0' else 'implicit')/(scene+'__'+v)
    return HERE/'raw'/str(seed)/str(sec)/model/(scene+'__'+v)
def observed(seed,sec,model,scene,v):
    base=raw(seed,sec,model,scene,v)
    if sec==300 and model=='cap1' and scene=='ut_two':
        recovery=HERE/'recovery'/str(seed)/(scene+'__'+v)
        if (recovery/'run.json').exists() and not json.loads((recovery/'run.json').read_text())['exit']:
            return recovery
    return base
def execute(spec):
    seed,sec,m,e,s,v=spec
    path=raw(seed,sec,m,s,v);inp=inputs(seed)/(s+'.scene');receipt=path/'run.json'
    if receipt.exists():
        meta=json.loads(receipt.read_text());assert meta['binary']==sha(e) and meta['scene']==sha(inp)
        assert all(sha(path/f)==h for f,h in meta['outputs'].items())
        return
    cmd=[str(e.relative_to(ROOT)),str(inp.relative_to(ROOT)),v,str(path.relative_to(ROOT)),str(sec*10)]
    r=subprocess.run(cmd,cwd=ROOT,capture_output=True,text=True)
    path.mkdir(parents=True,exist_ok=True)
    receipt.write_text(json.dumps(dict(binary=sha(e),scene=sha(inp),command=cmd,exit=r.returncode,stderr=r.stderr,
            outputs={f.name:sha(f) for f in path.glob('*.csv')}),indent=2))
    print(seed,sec,m,s,v,r.returncode,flush=True)
def run(seeds,seconds,models,jobs):
    tasks=[]
    for m in models:
        exe=build(m)
        for seed in seeds:
            for scene in ('ut_one','ut_two'):
                tasks.extend((seed,seconds,m,exe,scene,v) for v in ARMS)
            if seconds==180 and seed==20201203:tasks.extend((seed,seconds,m,exe,'circle',v) for v in ('ca','std','std05'))
    with ThreadPoolExecutor(max_workers=jobs) as pool:list(pool.map(execute,tasks))
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('seconds',type=int,choices=(180,300));p.add_argument('--models',choices=MODELS,nargs='+',default=list(MODELS));p.add_argument('--seeds',type=int,choices=SEEDS,nargs='+',default=[20201203]);p.add_argument('--jobs',type=int,default=6);a=p.parse_args()
    run(a.seeds,a.seconds,a.models,a.jobs)
