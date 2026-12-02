"""Compare only structurally comparable Figure 10 fields and audit every archived motion file."""
import argparse
import json
import statistics
from measure import P,ROOT,VARIANTS,MOTION,CANDIDATES,csv_read,csv_out,save,sha

def summarize(candidate):
    d=P/candidate
    published={r['variant']:r for r in csv_read(P.parent/'performance/paper_totals_estimated.csv')}
    ref=ROOT/'search90/study'/(candidate+'_video3_aligned')/'20201203/raw'
    papers=[];checks=[];blocks=[]
    local=csv_read(d/'measurements.csv')
    for row in local:
        arm=row['variant'];rep=int(row['rep'])
        path=d/'runs'/f'4t_r{rep}'/arm
        rec=json.loads((path/'record.json').read_text())
        for k in MOTION:
            assert rec['motion_hashes'][k]==sha(path/k)==sha(ref/('ut_one__'+arm)/k)
        f=csv_read(path/'performance_frames.csv')
        assert [int(x['tick']) for x in f]==list(range(500,3000))
        assert all(x['team']=='4' for x in f)
        for j in range(5):
            b=f[500*j:500*j+500]
            blocks.append(dict(variant=arm,rep=rep,start_s=50+50*j,end_s=100+50*j,us_agent_frame=statistics.mean(float(x['stages_us'])/int(x['n']) for x in b)))
        checks.append(dict(variant=arm,rep=rep,frames=len(f),matched_csv=len(MOTION),ordered_events=len(csv_read(path/'events.csv')),damping_frames=len(csv_read(path/'damping.csv'))))
        if rep!=1:continue
        pp=published[arm]
        papers.append(dict(variant=arm,paper_us_estimate=pp['vector_total_us'],local_us=row['substeps_us_agent_frame'],
            local_wall_ms=row['complete_ms_frame'],mean_population=row['mean_n'],peak_population=max(int(x['n']) for x in f),
            ranked_three=row['top3'],paper_ranked_three=pp['top3'],share_394_local=row['paper_top3_share'],share_394_paper=pp['share_394'],
            frames_over_budget=sum(float(x['wall_us'])>1e5 for x in f),other_sims=row['other_simulator_samples']))
    papers.sort(key=lambda x:VARIANTS.index(x['variant']))
    csv_out(d/'figure10.csv',papers);csv_out(d/'verification.csv',checks);csv_out(d/'blocks.csv',blocks)
    save(d/'audit.json',dict(candidate=candidate,discovery_seed=20201203,reference_dir=str(ref.relative_to(ROOT)),
        verified_csv=len(MOTION)*len(checks),verified_runs=len(checks),primary_rows=len(papers),
        matched_top_two=sum(x['ranked_three'].split()[:2]==x['paper_ranked_three'].split()[:2] for x in papers),
        matched_top_three=sum(x['ranked_three']==x['paper_ranked_three'] for x in papers),
        matched_stage_set=sum(set(x['ranked_three'].split())==set(x['paper_ranked_three'].split()) for x in papers),
        cross_cpu_timing_scored=False))

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--candidate',choices=CANDIDATES,default='h60a')
    summarize(p.parse_args().candidate)
