"""Inspect selected commits of the official UMANS graph. --fetch reads only selected missing source blobs."""
import argparse
import csv
import hashlib
import json
from pathlib import Path
import re
import subprocess

P=Path(__file__).resolve().parent
G=P/'sources/git-history.git'
D=P/'history'
D.mkdir(exist_ok=True)
HEAD='6ac29c7a195e0a0df2ad12963a6065c4bdb6cad4'

def git(*args,raw=False,data=None):
    out=subprocess.check_output(['git','--git-dir='+str(G),*args],input=data)
    return out if raw else out.decode('utf8','replace').strip()

def body(text,method):
    index=text.find(method)
    if index<0:return ''
    start=text.index('{',index)
    count=1
    for end in range(start+1,len(text)):
        count += (text[end]=='{')-(text[end]=='}')
        if not count:return text[index:end+1]
    raise ValueError(method)

def main(fetch):
    labels=['a4c3ec8','dd79063^','dd79063','34ac908','d31b260^','d31b260','e5771f4^','e5771f4','2c073f9','b4afbbd',
            'd140811','5f436db^','5f436db','5f1fee0^1','5f1fee0','f08e8aa','86e9284']
    for date in ('2020-01-31','2020-03-31','2020-04-13','2020-04-20'):
        labels.append(git('rev-list','--first-parent','-1','--before='+date+'T23:59:59Z',HEAD))
    commits=list(dict.fromkeys(git('rev-parse',c) for c in labels))
    paths={}
    for c in commits:
        tree=git('ls-tree','-r',c).splitlines()
        includes=['/tools/vector2D.h','/core/policy.h','/core/policy.cpp','/core/costFunction.cpp',
                  '/core/agent.cpp','/core/worldBase.cpp','/CostFunctions/VanToll.cpp']
        sources={}
        for row in tree:
            meta,path=row.split('\t')
            if any(path.endswith(i) for i in includes):
                sources[path.rsplit('/',1)[-1]]=(path,meta.split()[2])
        paths[c]=sources
    hashes=sorted({oid for d in paths.values() for path,oid in d.values()})
    if fetch:
        # A partial clone can batch its required blobs into a single read-only request.
        git('fetch','--no-tags','--no-write-fetch-head','origin','--stdin',data=('\n'.join(hashes)+'\n').encode())
    blobs={oid:git('cat-file','blob',oid,raw=True) for oid in hashes}
    master=list(reversed(git('rev-list','--first-parent',HEAD).splitlines()))
    summary=[]
    for c in commits:
        sha,parents,date,committed,author,message=git('show','-s','--format=%H%n%P%n%aI%n%cI%n%an%n%s',c).split('\n',5)
        files={n:blobs[o].decode('utf8','replace') for n,(p,o) in paths[c].items()}
        angle=body(files['vector2D.h'],'inline float angle(')
        cos=body(files['vector2D.h'],'inline float cosAngle(')
        cost=body(files['VanToll.cpp'],'float VanToll::GetCost(') if 'VanToll.cpp' in files else ''
        ttc=body(files['costFunction.cpp'],'float CostFunction::ComputeTimeToFirstCollision(')
        forces=body(files['policy.cpp'],'Vector2D Policy::ComputeContactForces(')
        k=re.search(r'float contactForceScale_\s*=\s*([^;]+);',files['policy.h'])
        mass=re.search(r'const float mass\s*=\s*([^;]+);',files['agent.cpp'])
        # Compare the two exact functions to the 2019 first release, in addition to storing the full definitions.
        evidence=dict(angle=angle,cosAngle=cos,GetCost=cost,firstTTC=ttc,contact=forces,
                      source_paths={n:p for n,(p,_) in paths[c].items()},
                      git_blobs={n:o for n,(_,o) in paths[c].items()})
        (D/(c+'.json')).write_text(json.dumps(evidence,ensure_ascii=False,indent=2),encoding='utf8')
        if not summary:
            ref_angle,ref_cos=angle,cos
        walls=('neighbors.second' in ttc or 'neighbors.obstacles' in ttc or 'neighboringObstacles' in ttc or
               ('obstacle' in ttc.lower() and 'linesegment' in ttc.lower()))
        raw_angle=('acosf(cosAngle' in angle or 'acos(va.dot(vb) / lengths)' in angle)
        abs_speed=bool(re.search(r'abs\s*\(speed\s*-\s*prefSpeed\)',cost))
        row=dict(sha=c,parents=parents,author=author,author_date=date,committed=committed,subject=message,
                 angle_exact_2019=angle==ref_angle and cos==ref_cos,raw_unclamped=raw_angle,
                 source_angle_syntax=' '.join(angle.split()),wall_ttc=walls,wall_contact='nearestPointOnLine' in forces,
                 normal_scale=k[1] if k else '',mass=mass[1] if mass else '',abs_speed=abs_speed,
                 actual_getcost='ComputeTimeToFirstCollision' in cost)
        summary.append(row)
    with (D/'commits.csv').open('w',encoding='utf8',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=summary[0]);writer.writeheader();writer.writerows(summary)
    timeline={d:git('rev-list','--first-parent','-1','--before='+d+'T23:59:59Z',HEAD) for d in
              ('2020-01-31','2020-03-31','2020-04-13','2020-04-20')}
    merge={}
    for c in ['d31b260','e5771f4','b4afbbd','5f436db','5f1fee0']:
        ancestors=set(git('rev-list','--ancestry-path',c+'..'+HEAD).splitlines())|{git('rev-parse',c)}
        first=next(i for i in master if i in ancestors)
        merge[c]=dict(sha=first,record=git('show','-s','--format=%cI %s',first))
    (D/'timeline.json').write_text(json.dumps(dict(paper_sha256=hashlib.sha256((P.parents[1]/'paper.pdf').read_bytes()).hexdigest(),
        default_first_parent_latest_by_utc=timeline,first_default_first_parent_containing=merge,
        milestones=dict(received='2020-01-31',revised='2020-03-31',accepted='2020-04-13',online='2020-04-20')),indent=2))

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--fetch',action='store_true')
    main(p.parse_args().fetch)
