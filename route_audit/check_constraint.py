"""Test necessity/sufficiency of the conflict object's side at each selected frame."""
import os
import math
import json
from pathlib import Path
import subprocess
import tempfile
from walked import hits

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent


def test(exe,path):
    d=json.loads(path.read_text())
    assert not any(d['guide'])
    rings=d['world']
    lines=[str(len(rings))]
    for r in rings: lines.append(' '.join(map(str,[len(r),*(k for p in r for k in p)])))
    lines.append(' '.join(map(str,[*d['agent']['p'],*d['agent']['goal']])))
    sa,sc=d['sa'],d['sc']
    targets={'relaxed':[],'full_SC':sc,'static_SC':sc[:len(rings)],'full_SA':sa}
    obstacle_ids=[c['id'] for c in d['conflicts'] if c['type']=='obstacle']
    for obj in obstacle_ids:
        without=sc.copy();without[obj]=0
        only=[0]*len(rings);only[obj]=sc[obj]
        targets[f'without_{obj}']=without
        targets[f'only_{obj}']=only
    for label,values in targets.items():
        lines.append(' '.join(map(str,[label,len(values),*values])))
    proc=subprocess.run([str(exe)],input='\n'.join(lines)+'\n',text=True,capture_output=True,check=True)
    result={}
    for row in proc.stdout.splitlines():
        name,size,*coords=row.split()
        points=list(zip(map(float,coords[::2]),map(float,coords[1::2])))
        assert len(points)==int(size)
        total=0.; segments=[]
        for i,(a,b) in enumerate(zip(points,points[1:])):
            after=total+math.dist(a,b)
            segments.append(dict(p0=a,p1=b,tick=i,dist0=total,dist1=after))
            total=after
        cuts=[]
        for item in hits(segments,d['cuts']):
            k=item['cut']
            if cuts and cuts[-1]==-k: cuts.pop()
            else: cuts.append(k)
        if name in ('relaxed','full_SC'):
            ref=d['relaxed' if name=='relaxed' else 'constrained']
            assert [list(p) for p in points]==ref['points'] and cuts==ref['cuts']
        result[name]=dict(length_m=total,cuts=cuts,points=points)
    return result


if __name__=='__main__':
    subprocess.run([os.sys.executable,'-B','tools/freeze.py','verify'],cwd=ROOT,check=True)
    with tempfile.TemporaryDirectory(dir=HERE) as work:
        exe=Path(work)/('probe.exe' if os.name=='nt' else 'probe')
        subprocess.run([os.environ.get('CXX','g++'),'-std=c++17','-O3','-DNDEBUG','-Iexperiment','-Iexperiment/vendor',
                        'route_audit/constraint_probe.cpp','experiment/planning.cpp','-o',os.path.relpath(exe,ROOT)],cwd=ROOT,check=True)
        result={}
        for relative in ('event_54.json','event_232.json','secondary/event_608.json'):
            result[relative]=test(exe,HERE/'replay'/relative)
        out=HERE/'measurements'
        out.mkdir(exist_ok=True)
        (out/'constraint_probes.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
        for f,tests in result.items(): print(f,{k:round(v['length_m'],5) for k,v in tests.items()})
