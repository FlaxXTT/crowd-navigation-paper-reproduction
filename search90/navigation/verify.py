"""Verify raw file digests, identical simulated prefixes, and focused geometry fixtures."""
import csv
import json
import subprocess
from run import HERE, ROOT, AUDIT, ARMS, SCENE, digest

def readrows(path):
    with path.open(newline='') as f:
        return list(csv.DictReader(f))

def main():
    records=[]
    for name in ('absolute','body_margin','disk_sight','physical_edge'):
        long = AUDIT/'raw/20201203/absolute' if name=='absolute' else HERE/'raw'/name/'300'
        for arm in ARMS:
            short = HERE/'raw'/name/'140'/arm
            for path in [short, long/arm]:
                if not (path/'run.json').is_file(): continue
                m=json.loads((path/'run.json').read_text())
                assert all(digest(path/file)==value for file,value in m['outputs'].items())
                if 'inputs' in m: assert m['inputs']['scene']==digest(SCENE)
            if not (long/arm/'run.json').exists(): continue
            for filename in ['frames.csv','events.csv','trace.csv']:
                small=readrows(short/filename)
                big=readrows(long/arm/filename)
                assert big[:len(small)]==small,(name,arm,filename)
            arrived=parse_arrived(short,140)
            assert arrived==parse_arrived(long/arm,140)
            records.append(dict(candidate=name,arm=arm,frames=1400,arrivals=len(arrived)))
    probes={}
    for name,options in [('geometry_checks',['-Iexperiment/vendor']),('edge_checks',[])]:
        relative=HERE.relative_to(ROOT)
        exe=relative/'build'/(name+'.exe')
        subprocess.run(['g++','-std=c++17','-O2',*options,str(relative/(name+'.cpp')),'-o',str(exe)],cwd=ROOT,check=True)
        probes[name]=subprocess.check_output([str(ROOT/exe)],cwd=ROOT,text=True).splitlines()
    (HERE/'verification.json').write_text(json.dumps(dict(prefix_checks=records,geometry=probes),indent=2))

def parse_arrived(path, cutoff):
    return [r for r in readrows(path/'individuals.csv') if int(r['arrived']) and float(r['end'])<=cutoff]

if __name__=='__main__':
    main()
