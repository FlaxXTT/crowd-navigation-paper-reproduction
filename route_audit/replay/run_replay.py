"""Run the registered selection, instrumented controls, one-shot refusals and byte checks."""
import argparse
import csv
from concurrent.futures import ThreadPoolExecutor
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import tempfile
import zipfile

from build_replay import HERE, ROOT, main as build

FILES=('events.csv','frames.csv','individuals.csv','trace.csv')
ZIP=ROOT/'freeze/blind.zip'

def write(path, data):
    path.write_text(json.dumps(data,indent=1,ensure_ascii=False)+'\n',encoding='utf-8')

def load_lines(path):
    return [json.loads(line) for line in path.read_text().splitlines()]

def frozen(archive, arm, name):
    return archive.read(f'runs/blind/raw/ut_one__{arm}/{name}')

def records(raw):
    return list(csv.DictReader(io.StringIO(raw.decode())))

def select():
    with zipfile.ZipFile(ZIP) as z:
        accepted=[(round(float(row['t'])*10),int(row['id'])) for row in records(frozen(z,'std20','events.csv'))
                  if row['layer']=='C' and row['kind']=='path_change']
        first=min(accepted)
        eligible=[]
        for arm in ('std','std20'):
            eligible.append({int(row['id']) for row in records(frozen(z,arm,'individuals.csv'))
                            if float(row['added'])>50 and float(row['end'])<300
                            and row['arrived']=='1' and row['support']=='0'})
    shared=sorted(set.intersection(*eligible))
    return dict(first_c_tick=first[0],first_tick_tied_ids=sorted(i for t,i in accepted if t==first[0]),
                primary=first[1],secondary=shared[0],joint_table1_count=len(shared))

def simulate(folder, arm, ident, probes=(), reject=-1, state=-1):
    folder.parent.mkdir(exist_ok=True,parents=True)
    env={**os.environ,'AUDIT_ID':str(ident),'AUDIT_REJECT':str(reject),
         'AUDIT_PROBES':','.join(map(str,probes)),'AUDIT_STATE_TICK':str(state)}
    command=[str(HERE/'build/replay.exe'),'experiment/scenes/ut_one.scene',
             arm,os.path.relpath(folder,ROOT)]
    subprocess.run(command,check=True,cwd=ROOT,env=env)

def check(a,b):
    assert a==b, 'byte verification failed'
    return {'equal':True,'bytes':len(a),'sha256':hashlib.sha256(a).hexdigest()}

def prefix(raw,name,tick):
    lines=raw.splitlines(keepends=True)
    col=lines[0].decode().strip().split(',').index('end' if name=='individuals.csv' else 't')
    limit=tick/10.
    def before(line):
        t=float(line.split(b',')[col])
        return t<limit if name=='events.csv' else t<=limit
    return b''.join([lines[0]]+[line for line in lines[1:] if before(line)])

def verify(base,ident,change):
    ordinary=base/'std20'
    counter=base/'reject'
    outcome={'id':ident,'intervention_tick':change,'formal':{},'prefix_csv':{}}
    with zipfile.ZipFile(ZIP) as z:
        for arm in ('std','std20'):
            outcome['formal'][arm]={}
            for name in FILES:
                actual=(base/arm/name).read_bytes()
                archived=frozen(z,arm,name)
                check(actual,(ROOT/'runs/blind/raw'/('ut_one__'+arm)/name).read_bytes())
                outcome['formal'][arm][name]=check(actual,archived)
    for name in FILES:
        outcome['prefix_csv'][name]=check(prefix((ordinary/name).read_bytes(),name,change),
                                          prefix((counter/name).read_bytes(),name,change))
    def selected_prefix(folder):
        lines=(folder/'frames_id.jsonl').read_bytes().splitlines(keepends=True)
        return b''.join(line for line in lines if json.loads(line)['tick']<change)
    outcome['prefix_selected_frames']=check(selected_prefix(ordinary),selected_prefix(counter))
    for name in ('frame_start_state.jsonl',f'event_{change}.json'):
        outcome[name]=check((ordinary/name).read_bytes(),(counter/name).read_bytes())
    replay=load_lines(counter/'frames_id.jsonl')
    assert [q['tick'] for q in replay if q['stage10_status']=='intervention_reject']==[change]
    regular=load_lines(ordinary/'frames_id.jsonl')
    r=next(q for q in regular if q['tick']==change)
    c=next(q for q in replay if q['tick']==change)
    assert r['accepted10'] and r['cuts5']!=r['cuts10'] and not c['accepted10']
    for field in ('p0','v0','pref','next','att','p1','v1','route0','route5','cuts5','force','dist0','dist1'):
        assert r[field]==c[field],field
    outcome['intervention_frame_same_motion_and_stage5']=True
    next_accept=next(q for q in replay if q['tick']>change and q['accepted10'])
    outcome['next_accept_tick']=next_accept['tick']
    outcome['next_accept_changes_channel']=next_accept['cuts5']!=next_accept['cuts10']
    for arm in ('std','std20','reject'):
        rr=load_lines(base/arm/'frames_id.jsonl')
        ev=records((base/arm/'events.csv').read_bytes())
        logged=[(round(float(e['t'])*10),e['layer']) for e in ev if int(e['id'])==ident]
        tagged=[(q['tick'],layer) for q in rr for flag,layer in [('accepted5','follow'),('accepted10','C')] if q[flag]]
        assert logged==tagged, (arm,'stage flags')
    outcome['stage_flags_match_event_csv_all_three_arms']=True
    write(base/'verification.json',outcome)

def run_case(base,ident,primary):
    base.mkdir(exist_ok=True,parents=True)
    with tempfile.TemporaryDirectory(dir=base) as scratch:
        screen=Path(scratch)/'screen'
        simulate(screen,'std20',ident)
        all_rows=load_lines(screen/'frames_id.jsonl')
        accepted=[q for q in all_rows if q['accepted10']]
        changes=[q for q in accepted if q['cuts5']!=q['cuts10']]
        if not changes:
            raise RuntimeError(f'Registered ID {ident} never changes channel; retain it and apply the protocol fallback.')
        change=changes[0]['tick']
        # Preserve all accepted events through the first channel change for the primary.
        probes=[q['tick'] for q in accepted if q['tick']<=change] if primary else [accepted[0]['tick'],change]
        with ThreadPoolExecutor(max_workers=3) as pool:
            futures=[pool.submit(simulate,base/'std','std',ident),
                     pool.submit(simulate,base/'std20','std20',ident,probes,-1,change),
                     pool.submit(simulate,base/'reject','std20',ident,[change],change,change)]
            for f in futures:f.result()
        for name in FILES+('frames_id.jsonl','paths.jsonl','cuts.json'):
            check((screen/name).read_bytes(),(base/'std20'/name).read_bytes())
    verify(base,ident,change)
    paths={r['key']:r['points'] for r in load_lines(base/'std20/paths.jsonl')}
    for tick in probes:
        e=json.loads((base/'std20'/f'event_{tick}.json').read_text())
        row=next(q for q in accepted if q['tick']==tick)
        e['new_remaining']=paths[row['route10']]
        e['new_cuts']=row['cuts10']
        assert e['new_remaining']==e['constrained']['points'] and e['new_cuts']==e['constrained']['cuts']
        e['stage10_accepted']=True
        write(base/f'event_{tick}.json',e)

def main():
    pa=argparse.ArgumentParser(description=__doc__)
    pa.add_argument('--output',type=Path,required=True,help='fresh directory under the project')
    pa.add_argument('--no-build',action='store_true')
    args=pa.parse_args()
    dest=args.output.resolve()
    if dest.exists() and any(dest.iterdir()):pa.error('choose an empty output directory')
    dest.mkdir(exist_ok=True,parents=True)
    if not args.no_build:build()
    selection=select();write(dest/'selection.json',selection)
    with ThreadPoolExecutor(max_workers=2) as pool:
        futures=[pool.submit(run_case,dest,selection['primary'],True),
                 pool.submit(run_case,dest/'secondary',selection['secondary'],False)]
        for f in futures:f.result()
    print('Verified both frozen arms, both one-shot interventions and both selected timelines.')

if __name__=='__main__': main()
