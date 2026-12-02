"""Controlled A.5 interpretation. Change only which speed normalizes the absolute speed difference."""
from pathlib import Path
import json
import shutil
import subprocess
from run import F,ROOT,BUILD,UP,build,batch,stats,csv_out,save,sha

def nominal():
    build()
    d=F/'nominal'; d.mkdir(exist_ok=True)
    dst=d/'upstream';dst.mkdir(exist_ok=True)
    for f in UP.glob('*'):
        if f.is_file():shutil.copyfile(f,dst/f.name)
    inp=(dst/'bodies.inc').read_bytes()
    origin=b'const float deviationFromPreferredSpeed = abs(speed - prefSpeed) / prefSpeed;'
    swapped=b'const float deviationFromPreferredSpeed = abs(speed - agent->getPreferredSpeed()) / agent->getPreferredSpeed();'
    assert inp.count(origin)==1
    (dst/'bodies.inc').write_bytes(inp.replace(origin,swapped))
    shutil.copyfile(F/'kernel.hpp',d/'kernel.hpp')
    shutil.copyfile(BUILD/'local.cpp',d/'local.cpp')
    exe=d/'sim.exe'
    cmd=['g++','-std=c++17','-O3','-DNDEBUG','-fno-fast-math','-ffp-contract=off','-Iexperiment','-Iexperiment/vendor',
         'experiment/sim.cpp','experiment/planning.cpp',str(d/'local.cpp'),'-o',str(exe)]
    inputs=dict(command=cmd,original_source_sha256=sha(UP/'bodies.inc'),source_sha256=sha(dst/'bodies.inc'),from_formula=origin.decode(),to_formula=swapped.decode())
    receipt=d/'manifest.json'
    if not receipt.exists():
        subprocess.run(cmd,check=True);save(receipt,dict(inputs=inputs,binary=sha(exe)))
    else:
        saved=json.loads(receipt.read_text());assert saved['inputs']==inputs and saved['binary']==sha(exe)
    return exe

if __name__=='__main__':
    exe=nominal(); jobs=[];rows=[]
    for s in ('ut_one','ut_two'):
        for a in ('std','std20','streams','streams20'):
            dest=F/'nominal/raw'/(s+'__'+a)
            jobs.append((ROOT/exe,ROOT/'search90/contact_search/inputs/20201203/scenes'/(s+'.scene'),a,ROOT/dest,3000));rows.append((s,a,dest))
    batch(jobs,5)
    csv_out(F/'nominal_3000.csv',[dict(seed=20201203,ticks=3000,scene=s,arm=a,**stats(p)) for s,a,p in rows])
