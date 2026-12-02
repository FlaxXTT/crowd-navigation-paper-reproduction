"""Build one offline HTML reading copy; full-resolution original plates are embedded."""
import argparse
import base64
import csv
import io
import json
import ast
from pathlib import Path
from PIL import Image
from jinja2 import Environment,FileSystemLoader,select_autoescape
from ci import HERE,ROOT,RERUN,read,run
from plate_data import clips,codes
from draw_tables import draw as draw_tables

OUT=ROOT/'人群导航论文复现报告.html'
VARIANTS={
    'ca':['CA-Only','直接朝目标行进，仅做避碰。没有全局路径与 Streams 调整。'],
    'std':['Standard','有全局路径及路径跟随，跳过 Streams。计算策略，关闭冲突检测。'],
    'std20':['Standard+2.0','Standard 加入避碰层冲突检查。两次重规划至少相隔 2 s，Strict 关闭。'],
    'std05':['Standard+0.5','避碰层检查，重规划冷却 0.5 s，Strict 关闭。'],
    'std01s':['Standard+0.1+Strict','避碰层检查每 0.1 s 可重规划；若未接受替代路径，Strict 要求选与上层相容的速度。'],
    'streams':['Streams','跟随之后用邻人流速调整偏好速度，关闭策略冲突检查。'],
    'streams20':['Streams+2.0','调整层与跟随层比较绕行决定，冷却 2 s，Strict 关闭。'],
    'streams05':['Streams+0.5','调整层检查，冷却 0.5 s，Strict 关闭。'],
    'streams01s':['Streams+0.1+Strict','调整层检查，冷却 0.1 s，Strict 开启。在该层的速度回退为原首选速度。'],
    'complete':['Complete+Strict','调整层和避碰层均检查，冷却 0.1 s，两层均启用 Strict。'],
}


def uri(path,thumb=False):
    if thumb:
        with Image.open(path) as image:
            im=image.convert('RGB');im.thumbnail((600,260))
            buf=io.BytesIO();im.save(buf,'WEBP',quality=82,method=4)
            data=buf.getvalue();kind='webp'
    else:
        data=path.read_bytes();kind=path.suffix[1:].lower()
    return 'data:image/'+kind+';base64,'+base64.b64encode(data).decode('ascii')


def loadcsv(path):
    with path.open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))


def build(preview=False):
    ci=run()
    atlas=read(HERE/'atlas/atlas.json')['items']
    cropped=clips()
    draw_tables()
    method_notes={n['id']:n for n in read(HERE/'method_plates/manifest.json')['items']}
    result_notes=read(HERE/'contrast/notes.json')
    for a in atlas:
        path=HERE/'atlas'/a['image'];a['full']=uri(path)
        crop=cropped/a['image'];a['display']=uri(crop) if crop.exists() else None
        if a['kind']=='figure':
            folder='method_plates' if a['number']<=5 else 'matched'
            a['rerun']=uri(HERE/folder/a['image'])
            a['comparison']=(method_notes if a['number']<=5 else result_notes)[a['id']]
        elif a['number']<=3:a['rerun']=uri(HERE/'matched_tables'/a['image'])
    paper={(r['scene'],r['variant']):r for r in loadcsv(ROOT/'comparison/paper_tables.csv')}
    rows=[]
    for p in sorted((RERUN/'tables').glob('table[123]_*.csv')):
        for r in loadcsv(p):
            row={k:r[k] for k in ('scene','variant')};orig=paper[r['scene'],r['variant']]
            row['N']=[int(orig['N']),int(r['NrAgents']),None,None]
            for m in ('Time','Dist','AvgSpeed','SlowTime'):
                row[m]=[float(s[m+t]) if s[m+t] else None for t in ('_mean','_sd') for s in (orig,r)]
            rows.append(row)
    code=codes()
    for key,name,file in [
        ('history6','历史消融 · 结果','comparison/supplement/results/demo.csv'),
        ('history9','历史延时 · 结果','independent_audit/diagnostics/circle_window/results/summary.csv')]:
        code[key]=dict(name=name,file=file,line=1,body=(ROOT/file).read_text(encoding='utf-8').rstrip())
    for module,functions in [('matched/draw.py',['fig6','uturn','fig9','fig10']),
                             ('draw_tables.py',['draw']),('contrast/make_figures.py',['table1','speed_cost','crowd_flow']),
                             ('method_plates/redraw.py',['fig1','fig2','fig3','fig4','fig5'])]:
        src=(HERE/module).read_text(encoding='utf8')
        nodes={f.name:f for f in ast.parse(src).body if isinstance(f,ast.FunctionDef)}
        for name in functions:
            f=nodes[name];code[module+'@'+name]=dict(name='绘图 · '+name,file='workbench_run/'+module,
                line=f.lineno,body='\n'.join(src.splitlines()[f.lineno-1:f.end_lineno]))
    diag=read(HERE/'contrast/manifest.json')['figures']
    for f in diag:f['src']=uri(HERE/'contrast'/f['image'])
    audpath=HERE/'review/published.json'
    if audpath.exists():
        published=read(audpath);audit=published['rows'];decisions=published['decisions']
    elif preview:
        audit=[['报告证据质审','预览稿，最终裁决尚未装入。']];decisions=[]
    else:raise ValueError('Missing final review decision')
    bundle=dict(atlas=atlas,rows=rows,variants=VARIANTS,methods=read(HERE/'methods.json'),audit=audit,ci=ci,
                observations=read(HERE/'matched/manifest.json')['figures'],
                demo=loadcsv(RERUN/'tables/demo.csv'),
                code=code,diagnostics=diag,timing=read(HERE/'rerun/evidence.json')['timing_measured_subtotal_us_range'])
    env=Environment(loader=FileSystemLoader(HERE),autoescape=select_autoescape(['html']))
    result=env.get_template('report_template.html').render(
        ci=ci,workflow=read(HERE/'workflow/workflow.json'),decisions=decisions,routeimg=uri(ROOT/'route_audit/路线对照.png'),
        js=(HERE/'report.js').read_text(encoding='utf-8'),css=(HERE/'report.css').read_text(encoding='utf-8'),
        payload=json.dumps(bundle,separators=(',',':'),ensure_ascii=False,allow_nan=False).replace('<','\\u003c'))
    output=HERE/'报告预览.html' if preview else OUT
    output.write_text(result,encoding='utf-8')
    print(output,output.stat().st_size)
    return output


if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--preview',action='store_true')
    build(ap.parse_args().preview)
