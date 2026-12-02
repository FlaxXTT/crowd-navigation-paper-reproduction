"""Local CI. Scientific failure and the integrity of a report about that failure have separate exit codes."""
import argparse
import csv
import hashlib
import json
from pathlib import Path
from statistics import mean
from zipfile import ZipFile

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
RERUN=HERE/'rerun/sandbox/results'
LOCK='e092a7bbfc91e53a409d40ab954d0b9e4bff2198f9102a947e86880898cb39a5'


def read(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))


def limits():
    data=read(HERE/'limits.json')
    canonical=json.dumps(data,sort_keys=True,separators=(',',':')).encode()
    if hashlib.sha256(canonical).hexdigest()!=LOCK: raise ValueError('Acceptance protocol digest changed')
    return data


def run():
    p=limits()
    ref=read(ROOT/'freeze/blind.json')
    for path,field in [(ROOT/'paper.pdf','input_sha256'),(ROOT/'freeze/blind.zip','archive_sha256')]:
        if hashlib.sha256(path.read_bytes()).hexdigest()!=p[field]: raise ValueError('Input identity: '+str(path))
    cases=sorted({k.split('/')[3] for k in ref['files'] if k.startswith('runs/blind/raw/')})
    raw=RERUN/'raw'
    if len(cases)!=37 or set(cases)!={d.name for d in raw.iterdir() if d.is_dir()}:
        raise ValueError('Incomplete/extra configurations')
    matched=0
    stats={'candidate':{},'rerun':{}}
    with ZipFile(ROOT/'freeze/blind.zip') as archive:
        for name in cases:
            for file in ('individuals.csv','frames.csv','trace.csv','events.csv'):
                member=f'runs/blind/raw/{name}/{file}'
                prior=archive.read(member)
                fresh=(raw/name/file).read_bytes()
                if hashlib.sha256(prior).hexdigest()!=ref['files'][member] or prior!=fresh:
                    raise ValueError('Motion evidence mismatch: '+member)
                matched+=1
                if file=='individuals.csv':
                    for arm,b in [('candidate',prior),('rerun',fresh)]:
                        people=[r for r in csv.DictReader(b.decode('utf-8-sig').splitlines()) if int(r['arrived'])
                                and float(r['added'])>50 and float(r['end'])<300]
                        stats[arm][name]=(len(people),mean(float(r['end'])-float(r['added']) for r in people) if people else None)
    rows=[]
    for gate in p['scientific_gate']:
        if gate['id']=='T1_TIME':
            pairs=[('ut_one__'+v,'ut_one__'+c,1) for v,c in zip(gate['variants'],gate['controls'],strict=True)]
        elif gate['id']=='T2_N': pairs=[('ut_two__std20','ut_two__std',0)]
        else: pairs=[('ut_guide__std','ut_two__std',0)]
        for a,b,i in pairs:
            ds={arm:s[a][i]-s[b][i] for arm,s in stats.items()}
            ok=all((x<gate['bound'] if gate['operator']=='<' else x>gate['bound']) for x in ds.values())
            rows.append(dict(id=gate['id'],enhanced=a,baseline=b,operator=gate['operator'],bound=gate['bound'],
                             unit=gate['unit'],passed=ok,**ds))
    return dict(technical='passed',cases=len(cases),matched=matched,locked_digest=LOCK,
                scientific='passed' if all(r['passed'] for r in rows) else 'failed',checks=rows)


if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('gate',choices=['evidence','science','delivery'])
    cmd=ap.parse_args().gate
    verdict=run()
    (HERE/'ci_result.json').write_text(json.dumps(verdict,indent=2),encoding='utf-8')
    print(f"{verdict['cases']} cases; {verdict['matched']} matched files; scientific gate {verdict['scientific']}")
    if cmd=='science' and verdict['scientific']!='passed': raise SystemExit(1)
    if cmd=='delivery':
        from verify_report import check
        check()
