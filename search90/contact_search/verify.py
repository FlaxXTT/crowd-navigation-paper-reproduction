"""Check motion, historically pinned headers, completed runs and numeric audit failures."""
import json
from pathlib import Path
from run import HOME_DIR,RAW,SCENES,ARMS,aggregate,sha

rows=aggregate()
failures=[r for r in rows if r['exit']]
assert len(rows)==72 and len(failures)==8 and all(r['model']=='slip' for r in failures)
archive=Path('search90/study/raw_video_aligned/20201203/raw')
matched={}
for s in SCENES:
    for a in ARMS:
        ours=RAW/'20201203/3000/control'/s/a
        old=archive/(s+'__'+a)
        hashes={f:sha(ours/f) for f in ('individuals.csv','frames.csv','events.csv','trace.csv')}
        assert all(v==sha(old/k) for k,v in hashes.items())
        matched[s+'__'+a]=hashes
for r in rows:
    receipt=RAW/str(r['seed'])/str(r['ticks'])/r['model']/r['scene']/r['arm']/'run.json'
    info=json.loads(receipt.read_text())
    assert info['source_sha']==sha(HOME_DIR/'build'/r['model']/'local.cpp')
    assert info['binary_sha']==sha(HOME_DIR/'build'/r['model']/'sim.exe')
    assert info['scene_sha']==sha(HOME_DIR/'inputs'/str(r['seed'])/'scenes'/(r['scene']+'.scene'))
(HOME_DIR/'verification.json').write_text(json.dumps(dict(total_runs=len(rows),complete=len(rows)-len(failures),
    slip_stopped=len(failures),matched_motion_sha256=matched),indent=2))
