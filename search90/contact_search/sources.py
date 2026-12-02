"""Record pinned contact implementation from official source archives; default is fully offline."""
import argparse
import hashlib
import json
from pathlib import Path
import tarfile
import urllib.request

HERE=Path(__file__).resolve().parent
S=HERE/'sources'
S.mkdir(exist_ok=True)
HIST='86e92847c79c9b444e90b0f97d8a9409c9f58ade'
API='https://gitlab.inria.fr/api/v4/projects/7842/repository/archive.tar.gz?sha='
COMMIT={'2019':'a4c3ec8cf11115865fbd46b65e3950856649a644','2020':HIST,'later':'6ac29c7a195e0a0df2ad12963a6065c4bdb6cad4'}
ARCHIVES={'2019':HERE.parents[1]/'route_audit/open_local/umans-a4c3ec8.tar.gz',
    '2020':S/'historical.tar.gz','later':HERE.parents[1]/'route_audit/open_local/umans-6ac29c7-engine.tar.gz'}

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--fetch',action='store_true')
    args=p.parse_args()
    if args.fetch:
        if not ARCHIVES['2020'].exists():
            url=API+HIST
            with urllib.request.urlopen(url,timeout=45) as resp:
                ARCHIVES['2020'].write_bytes(resp.read())
    rows=[]
    for year,path in ARCHIVES.items():
        with tarfile.open(path) as archive:
            for m in archive:
                if not m.isfile():continue
                parts=m.name.split('/'); rel='/'.join(parts[1:])
                if rel.endswith(('/core/policy.cpp','/core/policy.h','/core/worldBase.cpp','/core/costFunction.cpp','/core/agent.cpp','/core/agent.h','/CostFunctions/SocialForcesAvoidance.cpp','/CostFunctions/VanToll.cpp','/tools/vector2D.h','/policies/VanToll.xml')) or rel in ('LICENSE','COPYING'):
                    b=archive.extractfile(m).read()
                    dest=S/year/rel
                    dest.parent.mkdir(parents=True,exist_ok=True)
                    dest.write_bytes(b)
                    rows.append(dict(year=year,commit=COMMIT[year],path=rel,sha256=hashlib.sha256(b).hexdigest()))
    (S/'manifest.json').write_text(json.dumps(dict(files=rows,
        archives={k:hashlib.sha256(v.read_bytes()).hexdigest() for k,v in ARCHIVES.items()}),indent=2))

if __name__=='__main__':main()
