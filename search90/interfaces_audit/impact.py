"""Compute registered short gates and four-variant confirmations; no simulation is launched."""
from pathlib import Path
import sys
DIR=Path(__file__).resolve().parent
sys.path.insert(0,str(DIR.parent))
from trial import HERE,csv_out,table


def main():
    short={(r['mode'],r['seed'],r['scene'],r['variant']):r for r in table(DIR/'results_1800.csv')}
    checks=[]
    for mode in ('wall','signed_adj','signed_nom','wall_signed_nom'):
        for seed in ('20201203','71001'):
            def v(m,s,arm,field):
                raw=short[m,seed,s,arm][field]
                return float(raw) if raw else None
            deltas=[];more=[]
            for arm in ('std','streams'):
                old=v(mode,'ut_one',arm,'Time_mean')
                new=v(mode,'ut_one',arm+'20','Time_mean')
                deltas.append(None if old is None or new is None else new-old)
                more.append(int(v(mode,'ut_two',arm+'20','N')-v(mode,'ut_two',arm,'N')))
            flux=int(sum(v(mode,'ut_two',arm,'late_flux')-v('control','ut_two',arm,'late_flux') for arm in ('std','streams')))
            checks.append(dict(mode=mode,seed=seed,std_time_effect=deltas[0],streams_time_effect=deltas[1],
                               std_extra_N=more[0],streams_extra_N=more[1],late_flux_delta=flux,
                               eligible=flux<0 and all(n>0 for n in more) and all(d is not None and d<0 for d in deltas)))
    csv_out(DIR/'short_gates.csv',checks)
    checks=[]
    for row in table(DIR/'results_3000.csv'):
        v,seed=row['variant'],row['seed']
        baseline=HERE/'study/doors_friction_video3_aligned'/seed/'score/numeric.csv'
        for c in table(baseline):
            if c['scene']!='ut_two' or c['variant']!=v:continue
            field=c['field']; target,tol=map(float,[c['paper'],c['tolerance']])
            checks.append(dict(seed=seed,variant=v,field=field,paper=target,tolerance=tol,
                               control=c['local'],wall=row[field],control_match=c['passed']=='True',
                               wall_match=abs(float(row[field])-target)<=tol+1e-12))
    csv_out(DIR/'wall_cells.csv',checks)


if __name__=='__main__':
    main()
