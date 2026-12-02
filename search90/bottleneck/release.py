"""Find whether changes to the FIFO can affect the observed 120-second snapshots."""
from pathlib import Path
import sys
DIR=Path(__file__).resolve().parent
sys.path.insert(0,str(DIR.parent))
from trial import csv_out,table
from cohorts import BASE,SEEDS


def analyze():
    rows=[]
    for seed in SEEDS:
        for scene in ('ut_one','ut_two','ut_guide'):
            for variant in ('std','std20'):
                directory=BASE/str(seed)/'raw'/(scene+'__'+variant)
                frames=table(directory/'frames.csv')
                backlog=[(float(r['t']),int(r['requests_due'])-int(r['admitted'])) for r in frames]
                if min(n for _,n in backlog)<0:raise ValueError(directory)
                rows.append(dict(seed=seed,scene=scene,variant=variant,delayed_frames=sum(n>0 for _,n in backlog),
                    first_delayed_frame=next((t for t,n in backlog if n),None),max_backlog=max(n for _,n in backlog),
                    delayed_through_120=sum(n>0 and t<=120 for t,n in backlog)))
    csv_out(DIR/'release_backlog.csv',rows)


if __name__=='__main__':analyze()
