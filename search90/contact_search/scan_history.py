"""Check every reachable descendant of initial wall-TTC through the April 23 source snapshot."""
import argparse
import csv
from history import git,body,D

def main(fetch):
    first=git('rev-parse','e5771f4')
    commits=[first,*git('rev-list','--ancestry-path','--reverse',first+'..86e9284').splitlines()]
    labels={}
    for c in commits:
        rows=git('ls-tree','-r',c).splitlines()
        headers=[r for r in rows if r.endswith('/tools/vector2D.h')]
        assert len(headers)==1
        labels[c]=headers[0].split()[2]
    if fetch:
        git('fetch','--no-tags','--no-write-fetch-head','origin','--stdin',data=('\n'.join(sorted(set(labels.values())))+'\n').encode())
    types={}
    for blob in set(labels.values()):
        s=git('cat-file','blob',blob)
        angle=' '.join(body(s,'inline float angle(').split())
        if 'acosf(cosAngle' in angle: category='2019_acosf'
        elif 'acos(va.dot(vb) / lengths)' in angle:category='direct_acos'
        elif 'frac < -1 || frac > 1' in angle:category='protected_acos'
        else:raise ValueError(angle)
        types[blob]=category
    rows=[dict(commit=c,header_blob=oid,angle_type=types[oid]) for c,oid in labels.items()]
    with (D/'all_wall_descendant_angles.csv').open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=rows[0]);w.writeheader();w.writerows(rows)
    print({k:sum(v['angle_type']==k for v in rows) for k in set(types.values())})

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--fetch',action='store_true')
    main(p.parse_args().fetch)
