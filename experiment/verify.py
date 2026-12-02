"""Cross-check independent accounting and snapshot geometry in a completed run."""

import argparse
import json
from pathlib import Path

from matplotlib.path import Path as Polygon
import numpy as np
import pandas as pd

from run import CASES, HERE


def check(raw):
    rows = []
    for scene, variants in CASES.items():
        rings = json.loads((HERE/'scenes'/(scene+'.json')).read_text())['rings']
        for variant in variants:
            folder = raw/f'{scene}__{variant}'
            people = pd.read_csv(folder/'individuals.csv')
            frames = pd.read_csv(folder/'frames.csv')
            trace = pd.read_csv(folder/'trace.csv')
            events = pd.read_csv(folder/'events.csv')
            last = frames.iloc[-1]
            checks = dict(
                unique_individuals=people.id.is_unique,
                all_admissions_accounted=len(people)==last.admitted==last.n+last.arrived,
                arrivals_match=people.arrived.sum()==last.arrived,
                finite_people=np.isfinite(people.to_numpy()).all(),
                valid_exposures=((people.end>=people.added) & (people.slow>=0)
                                 & (people.slow<=people.end-people.added+1e-6) & (people.dist>=0)).all(),
                integrated_distance=np.isclose(people.dist.sum(),last.total_dist,atol=1e-4),
                complete_window=(last.t==300 if scene.startswith('ut_') else last.t<=180),
                fixed_step_grid=np.allclose(frames.t,np.arange(1,len(frames)+1)*0.1),
                valid_events=events.id.isin(people.id).all(),
                unique_snapshot_positions=not trace.duplicated(['t','id']).any(),
            )
            pts = trace[['x','y']].to_numpy()
            # Use tiny opposing radii with explicit ring orientation, allowing shared boundary points.
            outer = Polygon(rings[0]).contains_points(pts,radius=-1e-7)
            interior = np.zeros(len(pts),dtype=bool)
            for ring in rings[1:]:
                interior |= Polygon(ring).contains_points(pts,radius=-1e-7)
            rows.append(dict(scene=scene,variant=variant,checks={k:bool(v) for k,v in checks.items()},
                             sampled_centres_outside=int(np.count_nonzero(~outer|interior)),
                             admitted=int(last.admitted),pending_requests=int(last.requests_due-last.admitted),
                             wall_guard=int(last.wall_guard),path_fail=int(last.path_fail),
                             strict_empty=int(last.strict_empty)))
    return rows


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run',type=Path,default=Path('runs/blind'))
    dest = parser.parse_args().run
    rows = check(dest/'raw')
    (dest/'verification.json').write_text(json.dumps(rows,indent=2),encoding='utf-8')
    if not all(all(r['checks'].values()) for r in rows):
        raise SystemExit('Accounting check failed. See verification.json.')
    print('Checked',len(rows),'cases. Sampled positions outside free space:',
          sum(r['sampled_centres_outside'] for r in rows))
