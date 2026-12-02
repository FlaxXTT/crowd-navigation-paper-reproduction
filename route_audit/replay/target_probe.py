"""Individually add and release the conflicting obstacle constraint in the measured state."""
import argparse
import json
import math
import os
from pathlib import Path
import subprocess
from build_replay import HERE,ROOT
from run_replay import write

def examine(e,exe):
    w=e['world'];g=e['guide'];sc=e['sc']
    cases={'none':[],'full':sc,'obstacle_entries_only':sc[:len(w)],'agent_entries_only':[0]*len(w)+sc[len(w):]}
    for hit in e['conflicts']:
        if hit['type']!='obstacle':continue
        key=hit['id'];alone=[0]*len(w);alone[key]=sc[key]
        except_this=sc[:];except_this[key]=0
        cases[f'only_obstacle_{key}']=alone
        cases[f'release_obstacle_{key}']=except_this
    values=[len(w)]
    for ring in w:
        values.append(len(ring))
        for v in ring:values+=v
    values+=e['agent']['p']+e['agent']['goal']+[len(g)]+g+[len(cases)]
    for t in cases.values():values.extend([len(t),*t])
    data=subprocess.check_output([str(exe)],input=' '.join(map(str,values)),text=True)
    output={}
    for key,line in zip(cases,data.splitlines(),strict=True):
        q=json.loads(line);points=q['points']
        output[key]={'graph':q['graph'],'output':q['output'],'feasible':bool(points),'cuts':q['cuts'],'points':points,
                     'length_m':sum(math.dist(a,b) for a,b in zip(points,points[1:])),
                     'pruned':q['pruned'],'matches_full_geometry':points==e['constrained']['points'],
                     'matches_relaxed_geometry':points==e['relaxed']['points']}
    assert output['full']['matches_full_geometry'] and output['none']['matches_relaxed_geometry']
    return {'tick':e['tick'],'id':e['id'],'probes':output}

def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('directory',type=Path)
    args=parser.parse_args()
    exe=HERE/'build/target_probe.exe'
    subprocess.run([os.environ.get('CXX','g++'),'-std=c++17','-O3','-DNDEBUG','-Iexperiment/vendor','-Iexperiment',
                    '-Iroute_audit/replay','route_audit/replay/target_probe.cpp','route_audit/replay/build/planning.cpp',
                    '-o',str(exe.relative_to(ROOT))],cwd=ROOT,check=True)
    for d in (args.directory,args.directory/'secondary'):
        events=sorted([json.loads(p.read_text()) for p in d.glob('event_*.json')],key=lambda q:q['tick'])
        write(d/'target_probes.json',[examine(e,exe) for e in events])

if __name__=='__main__':main()
