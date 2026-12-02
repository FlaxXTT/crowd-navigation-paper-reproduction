"""Apply the spatial checks to complete original-seed discovery runs, without opening held-out seeds."""
import json
from check import ROOT,HERE,PANELS,local,save,checks

if __name__=='__main__':
    rows=[];details=[]
    for candidate in sorted((ROOT/'search90/study').iterdir()):
        d=candidate/'20201203';raw=d/'raw'
        if not all((raw/(s+'__'+v)/'receipt.json').exists() for s,v in PANELS):continue
        data=local(candidate.name,raw,d/'inputs/scenes')
        by={(r['scene'],r['variant']):r for r in data}
        bs,enh=[by['ut_two',v] for v in ('std','std20')]
        rows.append(dict(model=candidate.name,**checks(data),right_std=bs['right'],right_std20=enh['right'],
                         throat_std=bs['throat_fill'],throat_std20=enh['throat_fill']))
        details.extend(data)
    save('discovery_checks.csv',rows);save('discovery_spatial.csv',details)
