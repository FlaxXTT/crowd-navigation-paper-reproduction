"""Run only one timing process at a time. Validate each full run against its original motion hashes."""
import argparse
import csv
import json
import os
from pathlib import Path
import platform
import statistics
import subprocess
import time
import winreg
import psutil
from build import P,ROOT,build,sha

VARIANTS=['std','std20','std05','std01s','streams','streams20','streams05','streams01s','complete']
MOTION=['individuals.csv','events.csv','frames.csv','trace.csv']
R=P/'runs'

def csv_read(p):
    with p.open(encoding='utf8') as fd:return list(csv.DictReader(fd))
def csv_out(p,rows):
    with p.open('w',encoding='utf8',newline='') as fd:
        w=csv.DictWriter(fd,fieldnames=rows[0]);w.writeheader();w.writerows(rows)
def save(p,d):p.write_text(json.dumps(d,indent=2,ensure_ascii=False),encoding='utf8')
def background():
    return [p.pid for p in psutil.process_iter(['name']) if str(p.info['name']).lower()=='sim.exe']

def reference(arm,scene,exe):
    archive=ROOT/'search90/historical_kernel/raw/3000'/('ut_one__'+arm)
    if archive.exists():
        rec=json.loads((archive/'receipt.json').read_text())
        if rec['inputs']['executable']==sha(exe) and rec['inputs']['scene_sha256']==sha(scene):return archive
    folder=P/'reference'/arm
    if not (folder/'individuals.csv').exists():
        subprocess.run([str(exe),str(scene.relative_to(ROOT)),arm,str(folder.relative_to(ROOT)),'3000'],check=True,cwd=ROOT)
    return folder

def measure(exe,scene,arm,workers,rep,ref):
    folder=R/f'{workers}t_r{rep}'/arm
    rec=folder/'record.json'
    if rec.exists():
        data=json.loads(rec.read_text())
        assert sha(exe)==data['binary'] and sha(scene)==data['scene']
        return
    folder.parent.mkdir(parents=True,exist_ok=True)
    env={**os.environ,'PERF_WORKERS':str(workers),'OMP_DYNAMIC':'FALSE','OMP_WAIT_POLICY':'PASSIVE'}
    cmd=[str(exe),str(scene.relative_to(ROOT)),arm,str(folder.relative_to(ROOT)),'3000']
    bg_start=background();start=time.monotonic()
    proc=subprocess.Popen(cmd,cwd=ROOT,env=env)
    os_cpu=[]; peers=set(bg_start)
    while True:
        try: status=proc.wait(timeout=1.5);break
        except subprocess.TimeoutExpired:
            peers.update(i for i in background() if i!=proc.pid)
            os_cpu.append(psutil.cpu_percent())
    if status:raise subprocess.CalledProcessError(status,cmd)
    duration=time.monotonic()-start
    hashes={k:sha(folder/k) for k in MOTION}
    mismatches=[k for k,h in hashes.items() if h!=sha(ref/k)]
    measurements=csv_read(folder/'performance_frames.csv')
    assert len(measurements)==2500 and all(int(r['team'])==workers for r in measurements)
    save(rec,dict(cmd=cmd,workers=workers,rep=rep,binary=sha(exe),scene=sha(scene),motion_hashes=hashes,
        different_from_reference=mismatches,original_reference=str(ref.relative_to(ROOT)),seconds=duration,
        system_cpu_percent=os_cpu,other_simulator_pids=sorted(peers),omp_wait_policy=env['OMP_WAIT_POLICY']))
    if mismatches:raise RuntimeError((arm,workers,mismatches))
    print(workers,rep,arm,round(duration,2),flush=True)

def summarize():
    rows=[];cells=[]
    for rec in sorted(R.glob('*/*/record.json')):
        meta=json.loads(rec.read_text()); base=rec.parent;arm=base.name
        timing=[float(r['us_per_agent_frame']) for r in csv_read(base/'timing.csv')]
        f=csv_read(base/'performance_frames.csv')
        weights=[float(r['stages_us'])/int(r['n']) for r in f]
        total=sum(timing)
        assert abs(total-statistics.mean(weights))<1e-6
        top=sorted(range(1,13),key=lambda i:timing[i-1],reverse=True)
        rows.append(dict(variant=arm,threads=meta['workers'],rep=meta['rep'],frame_count=len(f),
            mean_n=statistics.mean(int(r['n']) for r in f),substeps_us_agent_frame=total,
            kernel_ms_frame=statistics.mean(float(r['stages_us']) for r in f)/1000,
            complete_ms_frame=statistics.mean(float(r['wall_us']) for r in f)/1000,
            p95_complete_ms=statistics.quantiles([float(r['wall_us']) for r in f],n=100)[94]/1000,
            top3=' '.join(map(str,top[:3])),paper_top3_share=sum(timing[i-1] for i in (3,9,4))/total,
            motion_verified=not meta['different_from_reference'],other_simulator_samples=bool(meta['other_simulator_pids'])))
        for i,val in enumerate(timing,1):cells.append(dict(variant=arm,threads=meta['workers'],rep=meta['rep'],stage=i,us_agent_frame=val,share=val/total))
    csv_out(P/'measurements.csv',rows);csv_out(P/'stages.csv',cells)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--quick',action='store_true');args=p.parse_args()
    exe=build();scene=ROOT/'search90/contact_search/inputs/20201203/scenes/ut_one.scene'
    original=ROOT/'search90/historical_kernel/build/sim.exe'
    with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,r'HARDWARE\DESCRIPTION\System\CentralProcessor\0') as reg:
        cpu=winreg.QueryValueEx(reg,'ProcessorNameString')[0]
    save(P/'machine.json',dict(cpu=cpu,windows=platform.platform(),physical_cores=psutil.cpu_count(False),logical_processors=psutil.cpu_count(),
        compiler=subprocess.check_output(['g++','--version'],text=True).splitlines()[0],
        author_cpu='Intel Core i7-7920HQ',author_os='Windows 10',author_threads=4))
    subset=['std','complete'] if args.quick else VARIANTS
    refs={arm:reference(arm,scene,original) for arm in subset}
    for arm in subset:
        measure(exe,scene,arm,4,1,refs[arm]);summarize()
    if not args.quick:
        for rep in [2,3]:
            for arm in (['complete','std'] if rep==2 else ['std','complete']):
                measure(exe,scene,arm,4,rep,refs[arm]);summarize()
        for arm in ('std','complete'):
            measure(exe,scene,arm,1,1,refs[arm]);summarize()
