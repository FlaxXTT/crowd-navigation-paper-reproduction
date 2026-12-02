"""Validate pre-intervention identity, exact reference prefixes, and predeclared confirmation rule."""
import json
from run import F,BASE,ARMS,SEEDS,read,write,sha

records=read(F/'results.csv')
rows={(int(r['seed']),r['mode'],r['arm']):r for r in records if r['ticks']=='1800'}
assert len(rows)==16
out=[]
for seed in SEEDS:
    for arm in ARMS:
        zero=rows[seed,'zero',arm];slide=rows[seed,'slide',arm]
        root=F/'runs'/str(seed)/'1800'
        sources={}
        for mode in ('zero','slide'):
            d=root/mode/arm
            receipt=json.loads((d/'receipt.json').read_text())
            assert all(sha(d/name)==value for name,value in receipt['outputs'].items())
            sources[mode]=read(d/'wall_response.csv')
            assert sum(float(r['solid_center_frames'])+float(r['limit_freezes'])+float(r['solid_response_centers']) for r in sources[mode])==0
        first=next(i for i,r in enumerate(sources['zero']) if float(r['triggers'])>0)
        assert sources['zero'][:first+1]==sources['slide'][:first+1]
        for filename in ('frames.csv','damping.csv'):
            control=read(root/'zero'/arm/filename);changed=read(root/'slide'/arm/filename)
            assert control[:first]==changed[:first]
        locked=BASE/str(seed)/'raw'/('ut_two__'+arm)
        for fname in ('frames.csv','damping.csv','trace.csv','events.csv'):
            assert (locked/fname).read_bytes().startswith((root/'zero'/arm/fname).read_bytes())
        arrived=lambda p:{r['id']:r for r in read(p/'individuals.csv') if r['arrived']=='1' and float(r['end'])<=180}
        assert arrived(root/'zero'/arm)==arrived(locked)
        out.append(dict(seed=seed,arm=arm,first_guard_s=sources['zero'][first]['t'],zero_end60=zero['last60'],slide_end60=slide['last60'],
            delta_last60=int(slide['last60'])-int(zero['last60']),zero_eligible=zero['eligible'],slide_eligible=slide['eligible'],
            zero_guards=zero['guards'],slide_guards=slide['guards'],guard_change_pct=100*(int(slide['guards'])/int(zero['guards'])-1),
            zero_shadow_chord_m=zero['recovered_chord'],zero_proposed_m=zero['proposed_length']))
write(F/'pairs.csv',out)
criteria={}
for arm in ('std','streams'):
    a=[r for r in out if r['arm']==arm]
    changes=[r['delta_last60'] for r in a];guards=[r['guard_change_pct'] for r in a]
    criteria[arm]=dict(flow=(min(changes)>=5 or max(changes)<=-5),guards=(min(guards)>=20 or max(guards)<=-20))
(F/'verification.json').write_text(json.dumps(dict(short_runs=len(rows),analytic_fixtures=len(read(F/'fixture_results.csv')),
    prefix_files_rechecked=32,completed_individual_subsets_verified=8,first_interventions_verified=8,
    all_guards_recovered_from_finite_wall_hits=all(float(r['grazes'])==0 for r in rows.values()),
    center_solid_or_limit_count=0,confirmation_criteria=criteria,discovery_seeds=list(SEEDS)),indent=2))
