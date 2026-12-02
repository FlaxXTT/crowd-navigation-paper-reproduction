"""Extend only the frozen Circle horizon and test agreement with each 180 s prefix."""
import csv
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from zipfile import ZIP_DEFLATED, ZipFile

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
VARIANTS=('std20','std05','std01s','streams20','streams05','streams01s','complete')


def run(destination):
    subprocess.run([sys.executable,'-B','tools/freeze.py','verify'],cwd=ROOT,check=True)
    destination.mkdir(parents=True,exist_ok=False)
    rows=[]
    proof=[]
    with tempfile.TemporaryDirectory(dir=HERE) as name:
        work=Path(name)
        binary=work/('sim.exe' if os.name=='nt' else 'sim')
        subprocess.run([os.environ.get('CXX','g++'),'-std=c++17','-O3','-DNDEBUG','-Iexperiment/vendor',
                        'experiment/sim.cpp','experiment/planning.cpp','experiment/local.cpp','-o',
                        os.path.relpath(binary,ROOT)],cwd=ROOT,check=True)
        scene=work/'circle.scene'
        base_scene=(ROOT/'experiment/scenes/circle.scene').read_bytes()
        assert base_scene.startswith(b'1800 ')
        scene.write_bytes(b'6000'+base_scene[4:])
        with ZipFile(destination/'raw.zip','x',compression=ZIP_DEFLATED) as archive:
            archive.write(scene,'circle.scene')
            for variant in VARIANTS:
                output=work/variant
                subprocess.run([str(binary),os.path.relpath(scene,ROOT),variant,os.path.relpath(output,ROOT)],
                               cwd=ROOT,check=True)
                base=ROOT/('runs/blind/raw' if variant=='std05' else 'comparison/supplement/results/raw')/('circle__'+variant)
                for file in ('trace.csv','events.csv','frames.csv'):
                    lines=(output/file).read_bytes().splitlines(keepends=True)
                    keep=lambda t: t<180 if file=='events.csv' else t<=180
                    prefix=lines[0]+b''.join(line for line in lines[1:] if keep(float(line.split(b',',1)[0])))
                    assert prefix==(base/file).read_bytes(), f'{variant}: prefix mismatch for {file}'
                    proof.append(dict(variant=variant,file=file,sha256_180s=hashlib.sha256(prefix).hexdigest()))
                with (output/'individuals.csv').open(newline='') as stream:
                    people=list(csv.DictReader(stream))
                arrivals=[float(r['end']) for r in people if r['arrived']=='1']
                counts={f'arrived_{t}s':sum(end<=t for end in arrivals) for t in (180,300,600)}
                rows.append(dict(variant=variant,n=len(people),**counts,last_arrival_s=max(arrivals,default=None)))
                for file in output.glob('*.csv'):
                    archive.write(file,f'{variant}/{file.name}')
    with (destination/'summary.csv').open('w',newline='') as stream:
        writer=csv.DictWriter(stream,fieldnames=rows[0].keys())
        writer.writeheader();writer.writerows(rows)
    (destination/'prefix_hashes.json').write_text(json.dumps(proof,indent=2),encoding='utf-8')
    print(rows)


if __name__=='__main__':
    run(Path(sys.argv[1]).resolve() if len(sys.argv)>1 else HERE/'results')
