"""Write full diagnostic rows and paired effects for every completed arm."""
import csv
import json
from collections import Counter
from statistics import mean
from run import HERE, ROOT, AUDIT, ARMS

def rows(path):
    with path.open(newline='',encoding='utf-8-sig') as f:
        return list(csv.DictReader(f))

def save(name, data):
    if not data: return
    with (HERE/name).open('w',newline='',encoding='utf-8') as f:
        writer=csv.DictWriter(f,fieldnames=data[0])
        writer.writeheader()
        writer.writerows(data)

def analyze():
    paper={r['variant']:r for r in rows(ROOT/'comparison/paper_tables.csv') if r['scene']=='ut_one'}
    results=[]
    effects=[]
    ranked=[]
    for name in ('absolute','body_margin','disk_sight','physical_edge'):
        for sec in (140,300):
            group={}
            for arm in ARMS:
                folder=HERE/'raw'/name/str(sec)/arm
                if name=='absolute' and sec==300:
                    folder=AUDIT/'raw/20201203/absolute'/arm
                if not (folder/'run.json').exists(): continue
                agents=rows(folder/'individuals.csv')
                frame=rows(folder/'frames.csv')[-1]
                assert float(frame['t'])==sec
                elig=[r for r in agents if int(r['arrived']) and float(r['added'])>50 and float(r['end'])<sec]
                times=[float(r['end'])-float(r['added']) for r in elig]
                ev=Counter(r['layer'] for r in rows(folder/'events.csv') if r['kind']=='path_change')
                group[arm]=dict(candidate=name,seconds=sec,arm=arm,n=len(elig),
                    dist=mean(float(r['dist']) for r in elig) if elig else None,
                    time=mean(times) if elig else None,
                    speed=mean(float(r['dist'])/t for r,t in zip(elig,times)) if elig else None,
                    slow=mean(float(r['slow']) for r in elig) if elig else None,
                    arrived=int(frame['arrived']),admitted=int(frame['admitted']),path_fail=int(frame['path_fail']),
                    wall_guard=int(frame['wall_guard']),follow=ev['follow'],A=ev['A'],C=ev['C'])
            results.extend(group.values())
            per=[]
            for base,enh in [('std','std20'),('streams','streams20')]:
                if base not in group or enh not in group or group[base]['time'] is None or group[enh]['time'] is None: continue
                d=group[enh]['time']-group[base]['time']
                target=round(float(paper[enh]['Time_mean'])-float(paper[base]['Time_mean']),2)
                per.append(dict(candidate=name,seconds=sec,enhanced=enh,base=base,time_effect_s=d,paper_effect_s=target,
                               error_s=abs(d-target),direction_match=d*target>0))
            effects.extend(per)
            if len(per)==2:
                ranked.append(dict(candidate=name,seconds=sec,match=sum(r['direction_match'] for r in per),effect_mae_s=mean(r['error_s'] for r in per)))
    save('arms.csv',results)
    save('effects.csv',effects)
    save('scores.csv',ranked)
    print(json.dumps(ranked,indent=2))

if __name__=='__main__':
    analyze()
