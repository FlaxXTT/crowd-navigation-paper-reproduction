"""Shared experiment runner, always persists the numerical input and output digests."""
import csv
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile
from concurrent.futures import ThreadPoolExecutor
from statistics import mean,stdev

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
ARCHIVE=ROOT/'runs/blind/raw'
FROZEN_ABS=ROOT/'optimization_review/ablation/build/frozen_abs/sim.exe'


def sha(path):
    with Path(path).open('rb') as stream:return hashlib.file_digest(stream,'sha256').hexdigest()


def save(path,obj):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(obj,indent=2,ensure_ascii=False),encoding='utf8')


def table(path):
    with Path(path).open(encoding='utf-8-sig',newline='') as stream:return list(csv.DictReader(stream))


def csv_out(path,rows):
    path.parent.mkdir(exist_ok=True,parents=True)
    with path.open('w',encoding='utf8',newline='') as stream:
        w=csv.DictWriter(stream,fieldnames=rows[0]);w.writeheader();w.writerows(rows)


def execute(job):
    exe,scene,variant,folder,ticks=job
    spec=dict(executable=sha(exe),scene_sha256=sha(scene),variant=variant,ticks=ticks)
    if folder.exists():
        old=json.loads((folder/'receipt.json').read_text())
        if spec!=old['inputs'] or any(sha(folder/k)!=h for k,h in old['outputs'].items()):
            raise ValueError(f'Stale result: {folder}')
        return
    folder.parent.mkdir(exist_ok=True,parents=True)
    with tempfile.TemporaryDirectory(dir=folder.parent) as tmp:
        dest=Path(tmp)/'raw'
        command=[str(exe.resolve()),os.path.relpath(scene,ROOT),variant,os.path.relpath(dest,ROOT)]
        if ticks:command.append(str(ticks))
        subprocess.run(command,cwd=ROOT,check=True)
        files=['frames.csv','events.csv','trace.csv','individuals.csv','timing.csv']
        if not all((dest/name).is_file() for name in files):
            raise ValueError(f'Incomplete simulation output: {variant}')
        save(dest/'receipt.json',dict(inputs=spec,outputs={p.name:sha(p) for p in sorted(dest.glob('*.csv'))}))
        dest.rename(folder)


def batch(jobs,workers=8):
    with ThreadPoolExecutor(max_workers=workers) as pool:list(pool.map(execute,jobs))


def stats(raw,end=300):
    people=[r for r in table(raw/'individuals.csv') if r['support']=='0']
    rows=[r for r in people if r['arrived']=='1' and float(r['added'])>50 and float(r['end'])<end]
    result=dict(N=len(rows),arrived=sum(r['arrived']=='1' for r in people))
    for metric,f in [('Time',lambda r:float(r['end'])-float(r['added'])),('Dist',lambda r:float(r['dist'])),
                     ('AvgSpeed',lambda r:float(r['dist'])/(float(r['end'])-float(r['added']))),
                     ('SlowTime',lambda r:float(r['slow']))]:
        values=[f(r) for r in rows]
        result[metric+'_mean']=mean(values) if values else None
        result[metric+'_sd']=stdev(values) if len(values)>1 else None
    return result
