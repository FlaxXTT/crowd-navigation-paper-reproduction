"""Build fixed shared coefficients or return the pinned endpoint executables."""
import hashlib
import json
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
PREV=ROOT/'search90/friction'
CS=ROOT/'search90/contact_search'
MODELS=('k0','k15000','k60000','k120000','k240000','cap1')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def once(s,a,b):
    assert s.count(a)==1,a
    return s.replace(a,b)

def build(name):
    if name=='cap1_refine':
        import sys
        subprocess.run([sys.executable,'-B',str(HERE/'repair_cap.py'),'--build-only'],cwd=ROOT,check=True)
        return HERE/'build/cap1_refine/sim.exe'
    if name not in MODELS:raise ValueError(name)
    # Use the same verified binaries as the last report for both reference endpoints.
    if name=='k0':
        exe=CS/'build/feb13/sim.exe'
        assert sha(exe)==json.loads((CS/'history/build.json').read_text())[0]['binary_sha']
        return exe
    if name=='k240000':
        exe=PREV/'build/sim.exe'
        assert sha(exe)==json.loads((PREV/'build/build.json').read_text())['binary']
        return exe
    d=HERE/'build'/name;d.mkdir(exist_ok=True,parents=True)
    value=240000 if name=='cap1' else int(name[1:])
    header=once((PREV/'tangent.hpp').read_text(),'dt*240000./80.',f'dt*{value}./80.')
    if name=='cap1':
        header=once(header,'template<class Step>',(HERE/'coulomb.inc').read_text()+'\ntemplate<class Step>')
    h=d/'tangent.hpp';h.write_text(header,encoding='ascii')
    source=once((PREV/'sim.cpp').read_text(),'#include "search90/friction/tangent.hpp"','#include "tangent.hpp"')
    if name=='cap1':source=once(source,'friction::solve(prediction,links)','friction::solve_capped(prediction,links)')
    sim=d/'sim.cpp';sim.write_text(source,encoding='ascii')
    local=CS/'build/feb13/local.cpp';obj=CS/'build/planning.o'
    exe=d/'sim.exe';receipt=d/'build.json'
    cmd=['g++','-std=c++17','-O3','-DNDEBUG','-I.','-Iexperiment','-Iexperiment/vendor',
         str(sim.relative_to(ROOT)),str(local.relative_to(ROOT)),str(obj.relative_to(ROOT)),'-o',str(exe.relative_to(ROOT))]
    meta=dict(model=name,kappa=value,mu=1 if name=='cap1' else None,command=cmd,
              files={f.relative_to(ROOT).as_posix():sha(f) for f in [h,sim,local,obj,ROOT/'experiment/model.hpp',CS/'history/feb13_vector2D.h']})
    if not (receipt.exists() and exe.exists() and json.loads(receipt.read_text())==dict(**meta,binary=sha(exe))):
        subprocess.run(cmd,check=True,cwd=ROOT)
        receipt.write_text(json.dumps(dict(**meta,binary=sha(exe)),indent=2))
    return exe

if __name__=='__main__':
    import sys
    with ThreadPoolExecutor(3) as pool:
        for p in pool.map(build,sys.argv[1:] or MODELS):print(p,flush=True)
