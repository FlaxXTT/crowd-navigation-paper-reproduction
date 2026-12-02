"""Toggle terminal-aware collision cost only after the final other person exits."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

DIR=Path(__file__).resolve().parent
sys.path.insert(0,str(DIR.parent))
from trial import ROOT,HERE,execute,save,sha,table,csv_out
from probe import change


def main():
    rows=[]
    scene=HERE/'study/doors_friction_video3_aligned/20201203/inputs/scenes/circle.scene'
    for mode,subject in [('visible_nominal',22),('visible_neighbors',43)]:
        src=DIR/'terminal'/mode
        d=DIR/'same_state'/mode
        upstream=d/'upstream';shutil.copytree(src/'upstream',upstream,dirs_exist_ok=True)
        code=(upstream/'bodies.inc').read_text(encoding='utf8')
        code=change(code,'if(entry<candidateTTC)','if(::enable_terminal_cost && entry<candidateTTC)')
        (upstream/'bodies.inc').write_text(code,encoding='utf8')
        (d/'kernel.hpp').write_text('extern bool enable_terminal_cost;\n'+(src/'kernel.hpp').read_text(encoding='utf8'),encoding='utf8')
        shutil.copyfile(src/'local.cpp',d/'local.cpp')
        old=src/'build.json'
        cmd=json.loads(old.read_text())['inputs']['command'][:]
        sim=(ROOT/cmd[-5]).read_text(encoding='utf8')
        sim=change(sim,'const int n=int(agents.size());','const int n=int(agents.size());\n        enable_terminal_cost=(n==1 && admitted==scene.requests.size());')
        (d/'sim.cpp').write_text('bool enable_terminal_cost=false;\n'+sim,encoding='utf8')
        exe=d/'sim.exe'
        cmd[-5],cmd[-3],cmd[-1]=[os.path.relpath(p,ROOT) for p in (d/'sim.cpp',d/'local.cpp',exe)]
        conf=dict(source=[sha(p) for p in (d/'sim.cpp',d/'kernel.hpp',upstream/'bodies.inc',d/'local.cpp')],parent=sha(old),cmd=cmd)
        record=d/'build.json'
        if not record.exists():
            subprocess.run(cmd,cwd=ROOT,check=True)
            save(record,dict(inputs=conf,exe=sha(exe)))
        elif json.loads(record.read_text())!=dict(inputs=conf,exe=sha(exe)):raise ValueError(mode)
        execute((exe,scene,'complete',d/'raw',None))
        prev=DIR/mode/'raw';curr=d/'raw'
        onset=next(float(r['t']) for r in table(prev/'frames.csv') if r['n']=='1')
        for file in ('frames','trace','events','damping'):
            def prefix(path):
                # Events are written at the beginning of each step. A frame and its
                # endpoint traces are written at the end of the previous step.
                return [r for r in table(path/(file+'.csv')) if float(r['t'])<onset or (file!='events' and float(r['t'])==onset)]
            if prefix(prev)!=prefix(curr):raise ValueError(f'Pre-intervention mismatch: {mode}/{file}')
        people=table(curr/'individuals.csv')
        before=table(prev/'individuals.csv')
        if [r for r in people if int(r['id'])!=subject]!=[r for r in before if int(r['id'])!=subject]:
            raise ValueError('Other people changed before intervention')
        focal=next(r for r in people if int(r['id'])==subject)
        original=next(r for r in before if int(r['id'])==subject)
        rows.append(dict(mode=mode,id=subject,onset=onset,other_people_verified=len(people)-1,
                         before_arrived=original['arrived'],before_end=original['end'],before_dist=original['dist'],
                         after_arrived=focal['arrived'],after_end=focal['end'],after_dist=focal['dist']))
    csv_out(DIR/'intervention.csv',rows)


if __name__=='__main__':main()
