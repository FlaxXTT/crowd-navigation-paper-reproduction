"""Compare original February angle implementations against the same local 5000 N/m UTurn model."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import json
import subprocess
if __package__:
    from .run import HOME_DIR,B,ARMS,SCENES,execute,aggregate,transform as contact_transform,once,sha
else:
    from run import HOME_DIR,B,ARMS,SCENES,execute,aggregate,transform as contact_transform,once,sha

REVISIONS={'feb13':'b4afbbd271df9c405e4d10f631da8b2d3f86ed92',
           'feb19':'5f1fee059456de92f65c31001999bf127e6c77df'}

def transform(source,revision='feb13'):
    """Apply to frozen+abs+raw_angle local.cpp (k=2000); use -I. for the pinned header."""
    include=(HOME_DIR/'history'/(revision+'_vector2D.h')).as_posix()
    source=once(source,'#include "model.hpp"','#include "model.hpp"\n#include "'+include+'"')
    begin=source.index('    auto raw_angle=')
    end=source.index('    const bool old_heading=',begin)
    return contact_transform(source[:begin]+'''    auto raw_angle=[](Vec u,Vec v){
        return angle(Vector2D(u.x,u.y),Vector2D(v.x,v.y));
    };
'''+source[end:],'k5000')

def build():
    raw=Path('search90/local_motion/build/raw_angle/local.cpp').read_text()
    manifest=HOME_DIR/'history/build.json'
    if manifest.exists():
        saved=json.loads(manifest.read_text())
        for r in saved:
            key=r['model']
            assert r['binary_sha']==sha(B/key/'sim.exe')
            assert r['header_sha']==sha(HOME_DIR/'history'/(key+'_vector2D.h'))
            assert r['source_sha']==sha(B/key/'local.cpp') and (B/key/'local.cpp').read_text()==transform(raw,key)
        return
    receipt=[]
    for key,rev in REVISIONS.items():
        hdr=HOME_DIR/'history'/(key+'_vector2D.h')
        git_dir=HOME_DIR/'sources/git-history.git'
        g=['git','--git-dir='+str(git_dir),'show',rev+':include/tools/vector2D.h']
        hdr.write_bytes(subprocess.check_output(g))
        d=B/key;d.mkdir(exist_ok=True)
        p=d/'local.cpp';p.write_text(transform(raw,key),encoding='utf8')
        args=['g++','-std=c++17','-O3','-DNDEBUG','-I.','-Iexperiment','-Iexperiment/vendor',
              str(p),str(B/'sim.o'),str(B/'planning.o'),'-o',str(d/'sim.exe')]
        subprocess.run(args,check=True)
        receipt.append(dict(model=key,header_command=g,header_sha=sha(hdr),source_sha=sha(p),build_command=args,binary_sha=sha(d/'sim.exe')))
    (HOME_DIR/'history/build.json').write_text(json.dumps(receipt,indent=2))

if __name__=='__main__':
    build()
    specs=[(n,s,a,3000,20201203) for n in REVISIONS for s in SCENES for a in ARMS]
    with ThreadPoolExecutor(6) as pool:list(pool.map(execute,specs))
    aggregate()
