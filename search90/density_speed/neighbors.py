"""Test the journal's existing neighbor list as the population for the density numerator."""
import json
import subprocess
import sys
from pathlib import Path
import os

DIR=Path(__file__).resolve().parent
sys.path.insert(0,str(DIR.parent))
from trial import HERE,ROOT,batch,csv_out,save,sha,stats,table
from study import CASES
from run import BASE,SEEDS,SCENES,ARMS,collect,edit

MODE='visible_neighbors'


def build():
    old=DIR/'build/visible_nominal'
    d=DIR/'build'/MODE
    d.mkdir(exist_ok=True,parents=True)
    src=d/'local.cpp';exe=d/'sim.exe'
    source=edit((old/'local.cpp').read_text(encoding='utf8'),
        'if(n.world && !people.nodes.empty())count=density_count(0,agents,i,d);',
        '''if(n.world){
        count=0;
        for(int j:n.agents){
            const Vec delta=agents[j].p-a.p;
            if(norm2(delta)<=stream_range*stream_range && dot(delta,d)>=-eps && walls.visible(a.p,agents[j].p))
                ++count;
        }
    }''')
    if src.exists() and src.read_text(encoding='utf8')!=source:raise ValueError('Changed candidate')
    src.write_text(source,encoding='utf8')
    cmd=json.loads((old/'build.json').read_text())['inputs']['command'][:]
    cmd[-3]=os.path.relpath(src,ROOT);cmd[-1]=os.path.relpath(exe,ROOT)
    inputs=dict(command=cmd,base=sha(old/'build.json'),local=sha(src))
    manifest=d/'build.json'
    if not manifest.exists():
        subprocess.run(cmd,cwd=ROOT,check=True)
        save(manifest,dict(inputs=inputs,binary=sha(exe)))
    elif json.loads(manifest.read_text())!=dict(inputs=inputs,binary=sha(exe)):raise ValueError('Stale build')
    return exe


def run(exe,full=False):
    jobs=[];entries=[];ticks=3000 if full else 1800
    for seed in SEEDS:
        for s in (CASES if full else (*SCENES,'circle')):
            if full:variants=CASES['ut_one'] if s=='circle' else CASES[s]
            elif s=='circle':
                if seed!=SEEDS[0]:continue
                variants=['complete']
            elif s=='ut_one':variants=(*ARMS,'complete')
            else:variants=ARMS
            for v in variants:
                d=DIR/'runs'/str(ticks)/MODE/str(seed)/'raw'/(s+'__'+v)
                d.parent.mkdir(parents=True,exist_ok=True)
                jobs.append((exe,BASE/str(seed)/'inputs/scenes'/(s+'.scene'),v,d,None if full or s=='circle' else ticks))
                if s in SCENES:entries.append((MODE,seed,s,v,d,ticks))
    batch(jobs,8)
    rows=[collect(*x) for x in entries]
    csv_out(DIR/f'neighbor_results_{ticks}.csv',rows)
    return rows


def main():
    exe=build();short=run(exe)
    ref={(int(r['seed']),r['scene'],r['variant']):r for r in table(DIR/'results_1800.csv') if r['mode']=='full_nominal'}
    new={(r['seed'],r['scene'],r['variant']):r for r in short}
    circle=DIR/'runs/1800'/MODE/str(SEEDS[0])/'raw/circle__complete/individuals.csv'
    arrived=sum(r['arrived']=='1' for r in table(circle))
    checks=[]
    for seed in SEEDS:
        key=(seed,'ut_guide','streams')
        reduction=float(ref[key]['moving_speed'])-new[key]['moving_speed']
        std=stats(BASE/str(seed)/'raw/ut_one__std',180)
        complete=new[seed,'ut_one','complete']['Time_mean']-std['Time_mean']
        streams=new[seed,'ut_one','streams20']['Time_mean']-new[seed,'ut_one','streams']['Time_mean']
        checks.append(dict(seed=seed,speed_reduction=reduction,complete_effect=complete,streams_effect=streams,circle=arrived,
                           passed=reduction>=.02 and complete<0 and streams<0 and arrived==80))
    csv_out(DIR/'neighbor_gates.csv',checks)
    if all(r['passed'] for r in checks):
        print('Confirming neighbor-limited numerator',flush=True)
        run(exe,True)


if __name__=='__main__':main()
