import csv
import json
import subprocess
from concurrent.futures import ThreadPoolExecutor
from build import ROOT,HERE,CS,sha,once,build
from run import SEEDS,inputs

def binary():
    build('cap1')
    src=HERE/'build/cap1';dest=HERE/'build/cap1_refine';dest.mkdir(exist_ok=True)
    header=(src/'tangent.hpp').read_text()
    header=once(header,'inline Audit solve_capped(', (HERE/'cap_newton.inc').read_text()+'\ninline Audit solve_capped(')
    header=once(header,'throw std::runtime_error("capped damping verification failed");','return refine_capped(rhs,velocity,links,out);')
    h=dest/'tangent.hpp';h.write_text(header,encoding='ascii')
    p=dest/'sim.cpp';p.write_bytes((src/'sim.cpp').read_bytes())
    exe=dest/'sim.exe';rec=dest/'build.json';m=json.loads((src/'build.json').read_text())
    cmd=[s.replace('cap1\\','cap1_refine\\').replace('cap1/','cap1_refine/') for s in m['command']]
    spec=dict(header=sha(h),base=m,cmd=cmd)
    if not (rec.exists() and exe.exists() and json.loads(rec.read_text())==dict(**spec,binary=sha(exe))):
        subprocess.run(cmd,check=True,cwd=ROOT);rec.write_text(json.dumps(dict(**spec,binary=sha(exe)),indent=2))
    return exe

def run_one(job):
    seed,exe,v=job
    base=HERE/'raw'/str(seed)/'300/cap1'/('ut_two__'+v)
    m=json.loads((base/'run.json').read_text());assert m['exit']!=0
    dest=HERE/'recovery'/str(seed)/('ut_two__'+v)
    receipt=dest/'run.json'
    if receipt.exists():
        prior=json.loads(receipt.read_text());assert prior['binary']==sha(exe) and all(sha(dest/n)==h for n,h in prior['outputs'].items())
        return
    args=[str(exe.relative_to(ROOT)),str((inputs(seed)/'ut_two.scene').relative_to(ROOT)),v,str(dest.relative_to(ROOT)),'3000']
    r=subprocess.run(args,capture_output=True,text=True,cwd=ROOT)
    # The old run terminates before recording its failed frame. Event entries
    # can include decisions from that frame and are still a valid prefix.
    for name in ('frames','trace','events','damping'):
        assert (dest/(name+'.csv')).read_bytes().startswith((base/(name+'.csv')).read_bytes()),(seed,v,name)
    with (base/'frames.csv').open() as f:last=list(csv.DictReader(f))[-1]['t']
    receipt.write_text(json.dumps(dict(binary=sha(exe),scene=m['scene'],command=args,original_code=m['exit'],
        verified_prefix_to=float(last),exit=r.returncode,stderr=r.stderr,outputs={x.name:sha(x) for x in dest.glob('*.csv')}),indent=2))
    print(seed,v,r.returncode,last,r.stderr,flush=True)
if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser();parser.add_argument('--build-only',action='store_true');args=parser.parse_args()
    e=binary()
    if not args.build_only:
        with ThreadPoolExecutor(4) as p:list(p.map(run_one,[(s,e,v) for s in SEEDS for v in ('std','streams')]))
