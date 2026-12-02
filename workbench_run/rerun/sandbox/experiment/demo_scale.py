"""Test initial global path feasibility across the figure-derived scale interval."""

import csv
import os
from pathlib import Path
import subprocess
import tempfile

from run import ROOT, HERE


def main():
    os.chdir(ROOT)
    binary = ROOT/'build'/('sim.exe' if os.name=='nt' else 'sim')
    lines = (HERE/'scenes'/'demo.scene').read_text().splitlines()
    ring_count = int(lines[0].split()[1])
    rows = []
    with tempfile.TemporaryDirectory(dir=ROOT/'build') as work:
        for scale in (26,27,28):
            base = Path(work)/str(scale)
            base.mkdir()
            scene = base/'demo.scene'
            scaled = [lines[0]]
            for k,line in enumerate(lines[1:],start=1):
                values = line.split()
                indices = range(1,len(values)) if k<=ring_count else (range(1,5) if k>ring_count+1 else ())
                for j in indices:
                    values[j]=str(float(values[j])*26/scale)
                scaled.append(' '.join(values))
            scene.write_text('\n'.join(scaled)+'\n',encoding='ascii')
            folder = base/'out'
            subprocess.run([str(binary),os.path.relpath(scene), 'std',os.path.relpath(folder),'1'],check=True)
            with (folder/'frames.csv').open() as file:
                record = next(csv.DictReader(file))
            rows.append([scale,26/scale,record['path_fail']])
    path = ROOT/'runs/blind/diagnostics/demo_scale.csv'
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open('w',encoding='ascii',newline='') as file:
        writer=csv.writer(file)
        writer.writerow(['pixels_per_metre','gap_m','initial_search_failures'])
        writer.writerows(rows)


if __name__=='__main__':
    main()
