"""Conservative whole-paper score: missing evidence keeps its weight and yields no awarded points."""
import argparse
import json
import runpy
from math import ceil,isfinite
from pathlib import Path
from scipy.stats import ttest_ind_from_stats
from trial import ROOT,HERE,table,csv_out,stats,save

CONTROLS={'std20':'std','std05':'std','std01s':'std','streams20':'streams','streams05':'streams','streams01s':'streams','complete':'std'}
METRICS=('Dist','Time','AvgSpeed','SlowTime')
SCENES=('ut_one','ut_two','ut_guide')
NUM_WEIGHTS=(15,15,11)


def score(raw, dest, supplemental=None):
    paper={(r['scene'],r['variant']):r for r in table(ROOT/'comparison/paper_tables.csv')}
    values={};details=[];sections=[];gates={};directions=[];stars=[]
    def section(k,total,weight,ok,unknown=0):
        if not 0<=ok<=total or not 0<=unknown<=total-ok:raise ValueError(k)
        sections.append(dict(section=k,items=total,hits=ok,unknown=unknown,weight=weight,
                             points=weight*ok/total,unverified_points=weight*unknown/total))
    for scene,w in zip(SCENES,NUM_WEIGHTS):
        count=0
        for (s,v),p in paper.items():
            if s!=scene:continue
            r=stats(raw/(s+'__'+v));values[s,v]=r
            fields=['N',*[m+'_'+x for m in METRICS for x in ('mean','sd')]]
            for k in fields:
                if p[k]=='':continue
                target=float(p[k]);obs=r[k];tol=max(abs(target)*.1,.5 if k=='N' else .005)
                passed=obs is not None and abs(obs-target)<=tol+1e-12
                details.append(dict(scene=s,variant=v,field=k,paper=target,local=obs,tolerance=tol,passed=passed))
                count+=int(passed)
        assert sum(x['scene']==scene for x in details)==82
        section(scene+'_numbers',82,w,count)
        gates[scene+'_numeric_ge90']=count>=ceil(.9*82)
    for v,control in CONTROLS.items():
        r,b=values['ut_one',v],values['ut_one',control];p=paper['ut_one',v]
        d=None if not r['N'] or not b['N'] else r['Time_mean']-b['Time_mean']
        directions.append(dict(variant=v,control=control,effect_s=d,matched=d is not None and d<0))
        for m in METRICS:
            pval=None
            if min(r['N'],b['N'])>=2:
                pval=ttest_ind_from_stats(r[m+'_mean'],r[m+'_sd'],r['N'],b[m+'_mean'],b[m+'_sd'],b['N'],equal_var=True).pvalue
            expected=m in p['significant_metrics'].split('|')
            stars.append(dict(variant=v,metric=m,p=pval,matched=pval is not None and isfinite(pval) and (pval<.001)==expected))
    ntime=sum(r['matched'] for r in directions)
    section('ut_one_time_signs',7,3,ntime);gates['all_7_time_signs']=ntime==7
    section('ut_one_significance',28,1,sum(r['matched'] for r in stars))
    checks=[]
    for s,a,b,key,positive in [('ut_two','std20','std','N',True),('ut_two','std20','std','Time_mean',False)]:
        x,y=values[s,a][key],values[s,b][key];checks.append(bool(x is not None and y is not None and ((x>y) if positive else (x<y))))
    section('ut_two_strategy',2,2,sum(checks));gates['two_way_benefit']=all(checks)
    guide,two=values['ut_guide','std'],values['ut_two','std']
    g=[guide['N']>two['N'],guide['SlowTime_mean'] is not None and two['SlowTime_mean'] is not None and guide['SlowTime_mean']<two['SlowTime_mean']]
    section('ut_guide_benefit',2,2,sum(g));gates['guidance_benefit']=all(g)
    t3=[r for (s,v),r in values.items() if s=='ut_guide' and r['Time_mean'] is not None]
    section('ut_guide_rank',2,1,int(bool(t3) and guide['N']==max(r['N'] for r in t3))+int(bool(t3) and guide['Time_mean']==min(r['Time_mean'] for r in t3)))
    demo=[]
    for v in ('ca','std','std20'):
        people=[r for r in table(raw/('demo__'+v)/'individuals.csv') if r['support']=='0']
        assert len(people)==1
        demo.append((people[0]['arrived']=='1')==(v=='std20'))
    section('demo_observed_outcome',3,6,sum(demo))
    events=[r for r in table(raw/'demo__std20/events.csv') if r['id']=='0' and r['kind']=='path_change']
    section('demo_replacements',1,1,int(len(events)==4))
    scene_dir=raw.parent/'inputs/scenes'
    if not scene_dir.exists():scene_dir=ROOT/'experiment/scenes'
    behavior=runpy.run_path(str(HERE/'behavior_checks/check.py'))['evaluate'](raw,scene_dir)
    event_check=behavior['demo']
    section('demo_marker_positions',4,3,event_check.get('ordered_hits',0),
            4 if event_check['status']=='unknown' else 0)
    circle={}
    for v in ('ca','std',*CONTROLS):
        f=raw/('circle__'+v)/'individuals.csv'
        if not f.exists() and supplemental:f=supplemental/('circle__'+v)/'individuals.csv'
        if f.exists():circle[v]=sum(r['arrived']=='1' for r in table(f))
    completed=sum(circle.get(v)==80 for v in CONTROLS)
    section('circle_all_arrive',7,10,completed,sum(v not in circle for v in CONTROLS))
    gates['circle_all_7']=completed==7
    base=behavior['baseline']
    section('circle_baselines',2,2,int(base.get('ca_central',False))+int(base.get('standard_more',False)),
            2 if base['status']=='unknown' else 0)
    guided_status=behavior['guided']['status']
    section('circle_guided_spatial',1,2,int(guided_status=='pass'),int(guided_status=='unknown'))
    # No credit from raw hashes for methodology, spatial claims, author's deadlock labels or performance.
    # An independent reviewer can add grounded, scope-specific credit separately.
    spatial=runpy.run_path(str(HERE/'flow_evidence/check.py'))
    vis=spatial['local']('evaluated',raw,scene_dir)
    predicates=spatial['checks'](vis)
    section('ut_one_spread',1,1,int(predicates['fig7_inlet'] and predicates['fig7_wider']))
    section('ut_two_spread',1,1,int(predicates['fig8_bend']))
    section('ut_guide_spread',1,1,int(predicates['guidance_lanes']))
    for k,n,w in [('method',5,10),('ut_two_deadlock',10,2),
                  ('circle_reference_time',1,1),
                  ('performance',10,10)]:
        section(k,n,w,0,n)
    assert abs(sum(r['weight'] for r in sections)-100)<1e-10
    points=sum(r['points'] for r in sections);unverified=sum(r['unverified_points'] for r in sections)
    result=dict(verified_points=points,unverified_points=unverified,upper_if_all_unknown_match=points+unverified,
                passed=all(gates.values()) and points>90,gates=gates,circle=circle,numbers={s:sum(r['passed'] for r in details if r['scene']==s) for s in SCENES})
    dest.mkdir(parents=True,exist_ok=True)
    save(dest/'behavior.json',behavior)
    csv_out(dest/'spatial.csv',vis)
    for file,rows in [('numeric',details),('sections',sections),('direction',directions),('stars',stars)]:csv_out(dest/(file+'.csv'),rows)
    save(dest/'score.json',result);print(dest,result['numbers'],round(points,2),round(unverified,2),result['gates'],flush=True)
    return result


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('raw',type=Path);p.add_argument('out',type=Path);p.add_argument('--supplement',type=Path)
    a=p.parse_args();score(a.raw,a.out,a.supplement)
