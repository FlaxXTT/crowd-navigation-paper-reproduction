"""Collect matched per-stage estimates, contiguous 50-s timing windows, and semantic checks."""
import json
import statistics
from measure import P,VARIANTS,csv_read,csv_out,save,MOTION,sha

local=csv_read(P/'measurements.csv')
published={r['variant']:r for r in csv_read(P/'paper_totals_estimated.csv')}
cells=[];blocks=[];audit=[]
for row in local:
    arm=row['variant'];team=int(row['threads']);rep=int(row['rep'])
    path=P/'runs'/f'{team}t_r{rep}'/arm
    meta=json.loads((path/'record.json').read_text())
    for name in MOTION:
        assert sha(path/name)==meta['motion_hashes'][name]
    archive=P.parents[1]/meta['original_reference']
    assert all(sha(archive/k)==meta['motion_hashes'][k] for k in MOTION)
    audit.append(dict(variant=arm,threads=team,rep=rep,verified_motion_csv=4,event_rows=len(csv_read(path/'events.csv'))))
    frame=csv_read(path/'performance_frames.csv')
    for block in range(5):
        f=frame[block*500:(block+1)*500]
        assert len(f)==500
        blocks.append(dict(variant=arm,threads=team,rep=rep,start_s=50+block*50,end_s=100+block*50,
            us_agent_frame=statistics.mean(float(x['stages_us'])/int(x['n']) for x in f),
            wall_ms=statistics.mean(float(x['wall_us']) for x in f)/1000))
    if team==4 and rep==1:
        p=published[arm]; t=float(row['substeps_us_agent_frame']);a=float(p['vector_total_us'])
        cells.append(dict(variant=arm,n_mean=row['mean_n'],paper_estimated_us=a,local_us=t,local_ratio=t/a,
            within_nominal_10_percent=abs(t-a)<=.1*a,local_wall_ms=row['complete_ms_frame'],top3=row['top3'],
            published_top3=p['top3'],local_share_394=row['paper_top3_share'],paper_share_394=p['share_394'],
            frames_over_100ms=sum(float(f['wall_us'])>1e5 for f in frame)))
csv_out(P/'comparison.csv',cells);csv_out(P/'blocks_50s.csv',blocks);csv_out(P/'motion_verification.csv',audit)
summary=dict(matched_cases=len(audit),exact_motion_files=sum(x['verified_motion_csv'] for x in audit),
    source_document_sha256=sha(P.parents[1]/'paper.pdf'),paper_bars=108,performance_cases=len(cells),
    nominal_band=sum(c['within_nominal_10_percent'] for c in cells),ordered_top_three=sum(c['top3']==c['published_top3'] for c in cells))
save(P/'verification.json',summary)
