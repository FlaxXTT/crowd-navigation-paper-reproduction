"""Verify the run manifest, then rebuild registered tables and paired effects."""
import json
import os
import runpy
from pathlib import Path

from run import EXP, FIRST, HERE, HOLDOUT, LOGS, ROOT, digest, rel, save

os.environ.setdefault('MPLCONFIGDIR', str(HERE/'build'/'mpl'))
import numpy as np
import pandas as pd


def main():
    output = HERE/'tables'
    output.mkdir(exist_ok=True)
    original = ROOT/'runs/blind'
    funcs = runpy.run_path(str(EXP/'summarize.py'))
    provenance = json.loads((HERE/'provenance.json').read_text())
    cases = runpy.run_path(str(EXP/'run.py'))['CASES']
    paper = pd.read_csv(ROOT/'comparison/paper_tables.csv').set_index(['scene','variant'])
    receipt = json.loads((ROOT/'freeze/blind.json').read_text())['files']
    assert digest(HERE/'protocol_heading.md') == provenance['protocol']
    assert digest(HERE/'run.py') == provenance['runner']
    assert digest(ROOT/'freeze/blind.json') == provenance['freeze_receipt']
    assert digest(ROOT/'comparison/paper_tables.csv') == provenance['paper_tables']
    assert digest(EXP/'summarize.py') == provenance['summarizer'] == receipt['experiment/summarize.py']
    for arm, binary in provenance['builds'].items():
        for path, hashed in binary['inputs']['sources'].items():
            assert digest(ROOT/path) == hashed, path
        assert digest(ROOT/binary['inputs']['command'][-1]) == binary['sha256']
    for path,h in provenance['inputs'].items():
        assert digest(ROOT/path) == h
    replay = json.loads((HERE/'replay.json').read_text())
    assert replay['case']=='ut_one__std' and all(replay['byte_identical'].values())
    for name in LOGS[:-1]:
        assert digest(HERE/'raw'/str(FIRST)/'frozen'/replay['case']/name)==receipt[rel(original/'raw'/replay['case']/name)]
    verified = {(FIRST,'frozen','ut_one','std')}
    def read(seed,arm,s,v):
        d = HERE/'raw'/str(seed)/arm/(s+'__'+v)
        meta = json.loads((d/'run.json').read_text())
        scene = EXP/'scenes'/(s+'.scene') if seed==FIRST else HERE/'inputs'/str(seed)/'scenes'/(s+'.scene')
        assert meta['inputs'] == dict(seed=seed,arm=arm,scene=s,variant=v,input=provenance['inputs'][rel(scene)],binary=provenance['builds'][arm]['sha256'])
        for name in LOGS:
            assert digest(d/name) == meta['outputs'][name]
        run = funcs['load_run'](d)
        last = run.frames.iloc[-1]
        if s.startswith('ut_'):
            assert len(run.frames)==3000 and last.t == 300 and last.requests_due==900
            assert len(run.individuals)==last.admitted and run.individuals.arrived.sum()==last.arrived
        verified.add((seed,arm,s,v))
        return run
    main_runs = {(s,v):read(FIRST,'heading',s,v) for s,variants in cases.items() for v in variants}
    funcs['ut_tables'](main_runs,output)
    funcs['circle_table'](main_runs,output)
    funcs['demo_tables'](main_runs,output)
    def frozen_table(name):
        path = original/'tables'/name
        assert digest(path)==receipt[rel(path)]
        return pd.read_csv(path)
    cells = []
    first_tables = []
    for i,s in enumerate(funcs['UT'],1):
        name = f'table{i}_{s}.csv'
        groups = [('frozen',frozen_table(name)),('heading',pd.read_csv(output/name))]
        for arm,df in groups:
            frame = df.assign(arm=arm,seed=FIRST)
            first_tables.append(frame)
            if s=='ut_one':
                cells.extend(frame[frame.variant.ne('ca')].to_dict('records'))
    tables = pd.concat(first_tables,ignore_index=True)
    tables.to_csv(output/'original_seed_three_tables_both.csv',index=False)
    for name in ['circle','demo']:
        both = pd.concat([frozen_table(name+'.csv').assign(arm='frozen'),pd.read_csv(output/(name+'.csv')).assign(arm='heading')])
        both.to_csv(output/(name+'_both.csv'),index=False)
    for seed in HOLDOUT:
        for arm in ('frozen','heading'):
            for v in cases['ut_one']:
                if v=='ca':
                    continue
                run = read(seed,arm,'ut_one',v)
                data = funcs['describe_ut'](1,'ut_one',v,run,funcs['eligible'](run))
                cells.append(dict(seed=seed,arm=arm,**data))
    df = pd.DataFrame(cells)
    df.to_csv(output/'one_way_configurations.csv',index=False)
    pairs = []
    for (seed,arm),subset in df.groupby(['seed','arm'],sort=False):
        config = subset.set_index('variant')
        for v,control in funcs['CONTROLS'].items():
            actual = config.at[v,'Time_mean']-config.at[control,'Time_mean']
            target = paper.at[('ut_one',v),'Time_mean']-paper.at[('ut_one',control),'Time_mean']
            pairs.append(dict(seed=seed,arm=arm,variant=v,control=control,paper_s=target,observed_s=actual,
                              same=int(np.sign(actual)==np.sign(target)),abs_error_s=abs(actual-target)))
    effects = pd.DataFrame(pairs)
    effects.to_csv(output/'time_effects.csv',index=False)
    def score(q):
        return dict(comparisons=len(q),same=int(q.same.sum()),mae_s=float(q.abs_error_s.mean()))
    scores = [dict(seed=s,arm=a,**score(q)) for (s,a),q in effects.groupby(['seed','arm'],sort=False)]
    heldout = effects[effects.seed.ne(FIRST)]
    scores.extend(dict(seed='heldout',arm=a,**score(q)) for a,q in heldout.groupby('arm'))
    pd.DataFrame(scores).to_csv(output/'scores.csv',index=False)
    byv = heldout.groupby(['variant','control','arm'],sort=False,as_index=False).agg(
        paper_s=('paper_s','first'),mean_effect_s=('observed_s','mean'),same=('same','sum'),mae_s=('abs_error_s','mean'))
    byv.to_csv(output/'heldout_by_variant.csv',index=False)
    def rank(q):
        q = q.dropna(subset=['Time_mean'])
        best = q.loc[q.Time_mean.idxmin()]
        return dict(fastest=best.variant,fastest_s=float(best.Time_mean),
                    fewest_eligible=int(q.NrAgents.min()),most_eligible=int(q.NrAgents.max()))
    table_overview = []
    for (scene,arm), subset in tables.groupby(['scene','arm']):
        keyed = subset[subset.NrAgents.gt(0)].set_index('variant')
        common = keyed.index.intersection(paper.loc[scene].dropna(subset=['Time_mean']).index)
        table_overview.append(dict(scene=scene,arm=arm,**rank(subset[subset.NrAgents.gt(0)]),
                                   time_mean_mae_s=float((keyed.loc[common,'Time_mean']-paper.loc[scene].loc[common,'Time_mean']).abs().mean()),
                                   eligible_mae=float((subset.set_index('variant').NrAgents-paper.loc[scene].N).abs().mean()),
                                   time_rows=len(common),eligible_rows=len(subset)))
    assert len(verified)==92
    summary = dict(replay=replay,completed_new_runs=len(verified),scores=scores,first_seed_tables=table_overview,
                   heldout_closer=int((heldout.pivot(index=['seed','variant'],columns='arm',values='abs_error_s')
                                       .eval('heading < frozen')).sum()),
                   sha256={f.name:digest(f) for f in sorted(output.glob('*.csv'))},
                   analysis_source_sha256=digest(Path(__file__)))
    save(HERE/'summary.json',summary)


if __name__=='__main__':
    main()
