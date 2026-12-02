"""Check the delivered single-file HTML against its assets, new raw evidence, and review receipts."""
import base64
import csv
import hashlib
import json
import re
from ci import HERE,ROOT,RERUN,read,run
from publish_audit import audit


def check():
    dest=ROOT/'人群导航论文复现报告.html'
    text=dest.read_text(encoding='utf-8')
    data=json.loads(re.search(r'<script type="application/json" id="payload">(.*?)</script>',text,re.S)[1])
    assert data['ci']==run() and data['audit']==audit()['rows']
    figures={f'fig{i}' for i in range(1,11)}|{f'table{i}' for i in range(1,5)}
    assert {a['id'] for a in data['atlas']}==figures and len(data['atlas'])==14
    for a in data['atlas']:
        assert all(a.get(k) for k in ('purpose','reading','evidence','local'))
        assert base64.b64decode(a['full'].split(',',1)[1])==(HERE/'atlas'/a['image']).read_bytes()
        if a['kind']=='figure' or a['number']<=3:
            folder='matched_tables' if a['kind']=='table' else 'method_plates' if a['number']<=5 else 'matched'
            p=HERE/folder/a['image']
            assert base64.b64decode(a['rerun'].split(',',1)[1])==p.read_bytes()
            assert a['full']!=a['rerun']
            assert base64.b64decode(a['display'].split(',',1)[1])==(HERE/'display_crops'/a['image']).read_bytes()
    assert len(data['diagnostics'])==3
    for d in data['diagnostics']:
        assert base64.b64decode(d['src'].split(',',1)[1])==(HERE/'contrast'/d['image']).read_bytes()
    for c in data['code'].values():
        lines=(ROOT/c['file']).read_text(encoding='utf8').splitlines()
        assert c['body'].splitlines()==lines[c['line']-1:c['line']-1+len(c['body'].splitlines())]
    assert len(data['methods'])==10 and all(len(m['steps'])>=3 and m['fig'] in figures for m in data['methods'])
    assert len(data['variants'])==10 and len(data['rows'])==30
    with (ROOT/'comparison/paper_tables.csv').open(encoding='utf-8-sig') as f:
        paper={(r['scene'],r['variant']):r for r in csv.DictReader(f)}
    local={}
    for p in (RERUN/'tables').glob('table[123]_*.csv'):
        with p.open(encoding='utf-8-sig') as f:
            local.update({(r['scene'],r['variant']):r for r in csv.DictReader(f)})
    assert set(paper)==set(local)=={(r['scene'],r['variant']) for r in data['rows']}
    for r in data['rows']:
        key=r['scene'],r['variant'];a,b=paper[key],local[key]
        assert r['N']==[int(a['N']),int(b['NrAgents']),None,None]
        for m in ('Dist','Time','AvgSpeed','SlowTime'):
            assert r[m]==[float(t[m+s]) if t[m+s] else None for s in ('_mean','_sd') for t in (a,b)]
    qa=read(HERE/'qa/browser.json')
    assert qa['sha256']==hashlib.sha256(dest.read_bytes()).hexdigest() and qa['offline'] and not qa['page_errors']
    assert (qa['methods'],qa['variants'],qa['original_items'],qa['rerun_figures'],qa['table_views'])==(10,10,14,5,15)
    assert (qa['plate_views'],qa['principle_figures'],qa['rerun_tables'],qa['diagnostic_figures'])==(27,5,3,3)
    assert qa['code_views']>=20
    print('Passed: final offline HTML, 14 originals, 5 measured plates, 5 principle redraws, 3 table facsimiles, 3 diagnostic charts, code and raw data')
