"""Score fresh discovery outputs and verify controls without carrying over method or performance credit."""
import argparse
from pathlib import Path
import shutil
import sys

DIR=Path(__file__).resolve().parent
sys.path.insert(0,str(DIR.parent))
from trial import HERE,ROOT,csv_out,save,sha,stats,table
from score import score
from study import CASES

BASE=HERE/'study/doors_friction_video3_aligned'


def compare(root,mode,archive=None):
    overview=[];cells=[];ceilings=[]
    for seed in ('20201203','71001'):
        old=BASE/seed
        folder=(archive if archive else root/'runs/3000')/mode/seed
        scenes=folder/'inputs/scenes'
        if not scenes.exists():
            shutil.copytree(old/'inputs/scenes',scenes)
        for p in (old/'inputs/scenes').iterdir():
            if p.is_file() and sha(p)!=sha(scenes/p.name):raise ValueError(f'Wrong input at {p}')
        results=score(folder/'raw',folder/'score')
        same=0;changed=0
        for receipt in (folder/'raw').glob('*/receipt.json'):
            case=receipt.parent.name
            files=('events.csv','trace.csv','individuals.csv','frames.csv','damping.csv')
            unchanged=all(sha(old/'raw'/case/f)==sha(receipt.parent/f) for f in files)
            if unchanged:same+=1
            else:changed+=1
            if root==DIR and case.split('__')[1] in ('ca','std','std20','std05','std01s') and not unchanged:
                raise ValueError(f'Density affects non-Streams control: {case}')
        if same+changed!=44:raise ValueError('Missing cases')
        prev={(r['scene'],r['variant'],r['field']):r for r in table(old/'score/numeric.csv')}
        for r in table(folder/'score/numeric.csv'):
            before=prev[r['scene'],r['variant'],r['field']]
            cells.append(dict(seed=seed,scene=r['scene'],variant=r['variant'],field=r['field'],
                 target=r['paper'],baseline=before['local'],local=r['local'],before=before['passed'],after=r['passed']))
        for scene,hits in results['numbers'].items():
            stable=[r for (s,v,k),r in prev.items() if s==scene and v in ('ca','std','std20','std05','std01s')]
            ceiling=82-len(stable)+sum(r['passed']=='True' for r in stable)
            ceilings.append(dict(seed=seed,scene=scene,unchanged_fields=len(stable),max_density_only=ceiling,min_required=74))
        overview.append(dict(seed=seed,unchanged_conditions=same,changed_conditions=changed,**results['numbers'],
                             machine_points=results['verified_points'],**results['gates']))
    csv_out(root/'comparison.csv',overview)
    csv_out(root/'cells.csv',cells)
    if root==DIR:csv_out(root/'density_only_ceiling.csv',ceilings)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('mode',default='visible_nominal',nargs='?')
    p.add_argument('--root',type=Path,default=DIR)
    p.add_argument('--archive',type=Path)
    a=p.parse_args();compare(a.root.resolve(),a.mode,a.archive)
