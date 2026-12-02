"""Create the local, offline comparison page directly from the ablation tables."""
import base64
import csv
import io
from pathlib import Path
from statistics import mean
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

HERE=Path(__file__).resolve().parent
DEST=HERE/'results'


def read(name):
    with (DEST/name).open(encoding='utf-8',newline='') as s:return list(csv.DictReader(s))


def main():
    rows=[r for r in read('paired_effects.csv') if r['seed']!='20201203']
    variants={'std20':'Standard+2.0','std05':'Standard+0.5','std01s':'Standard+0.1+Strict',
              'streams20':'Streams+2.0','streams05':'Streams+0.5','streams01s':'Streams+0.1+Strict','complete':'Complete+Strict'}
    fig,ax=plt.subplots(figsize=(8.7,4.7))
    for j,(name,color,mark,offset) in enumerate([('paper','#272e32','D',0),('frozen','#879282','s',-.2),
                           ('combined','#00778b','o',0),('combined_abs','#bb5524','^',.2)]):
        for i,v in enumerate(variants):
            group=[r for r in rows if r['variant']==v and r['arm']==('frozen' if name=='paper' else name)]
            vals=[float(r['paper_s' if name=='paper' else 'effect_s']) for r in group]
            x=mean(vals)
            if name!='paper':ax.plot([min(vals),max(vals)],[i+offset]*2,color=color,lw=1.5)
            ax.scatter(x,i+offset,marker=mark,color=color,s=24,label=['Paper','Frozen','Revised','Revised + abs'][j] if i==0 else None)
    ax.axvline(0,color='#464d4e',lw=.9)
    ax.set(yticks=range(7),yticklabels=list(variants.values()),xlabel='Mean travel time: enhanced minus baseline (s)')
    ax.invert_yaxis();ax.spines[['top','right','left']].set_visible(False)
    ax.grid(axis='x',color='#d7dedc',lw=.4)
    ax.legend(loc='lower center',bbox_to_anchor=(.5,1),ncol=4,frameon=False)
    fig.tight_layout()
    file=DEST/'time_effects.png';fig.savefig(file,dpi=175);plt.close(fig)
    uri=base64.b64encode(file.read_bytes()).decode()
    names={'frozen':'冻结基线','heading':'仅修视向','contact':'仅修墙面接触','planner':'仅修规划连接','combined':'三项合并','frozen_abs':'旧架构 + 绝对值','combined_abs':'三项合并 + 绝对值'}
    table=''.join(f"<tr><td>{names[r['arm']]}</td><td>{r['matches']}/{r['n']}</td><td>{float(r['effect_mae_s']):.2f}</td><td>+{float(r['min_effect_s']):.2f} 至 +{float(r['max_effect_s']):.2f}</td></tr>" for r in read('heldout.csv'))
    page=f'''<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>人群导航 · 代码修订对照</title>
<style>body{{max-width:960px;margin:auto;padding:24px;background:#f6f6ef;color:#193336;font:16px/1.65 system-ui,sans-serif}}h1,h2{{font-family:Georgia,SimSun,serif}}section{{background:white;border:1px solid #d5ddd7;border-radius:9px;padding:16px 20px;margin:16px 0}}img{{width:100%;height:auto}}table{{border-collapse:collapse;width:100%;font-variant-numeric:tabular-nums}}td,th{{text-align:left;padding:6px;border-bottom:1px solid #d7dfd9}}a{{color:#08645c}}small{{color:#4d605b}}.scroll{{overflow:auto}}@media(max-width:600px){{body{{padding:10px}}td,th{{font-size:13px}}}}</style>
<h1>人群导航 · 代码修订对照</h1>
<section><h2>修正了什么</h2><table><tr><th>环节</th><th>冻结实现</th><th>修订实现</th></tr>
<tr><td>视向松弛</td><td>持续反向，视线仍朝东</td><td>保留无接触速度的记忆，第二步转向西</td></tr>
<tr><td>墙角接触</td><td>同一角落，重排顶点会交换受力轴</td><td>两处独立接触合力 (100,100) N，重复顶点只计一次</td></tr>
<tr><td>中轴端点</td><td>合法的 2.5 m 直线被判无路</td><td>联合搜索同批合法连接，返回 2.5 m 路径</td></tr></table></section>
<section><h2>科学结论仍为部分复现</h2><img src="data:image/png;base64,{uri}" alt="论文七个用时效应均为负，冻结与修订的本地各效应仍为正"><p>负值表示增强后节省时间。点为三条保留请求流的等权均值，线为种子间最小到最大范围。黑点是论文刊载均值之差。</p>
<div class="scroll"><table><tr><th>版本</th><th>同向</th><th>效应 MAE (s)</th><th>本地效应范围 (s)</th></tr>{table}</table></div>
<small>单向 UTurn，种子 61001–61003。按实际在 50 s 后加入且在 300 s 前到达者计算。效应 MAE 是七个“增强减对应基线”差值相对论文的绝对误差，三个种子等权。</small></section>
<section><h2>差距留在哪里</h2><p>保留输入中，合并版 Standard+2.0 与 Standard 的共同合格请求平均因路程增加多用 15.01 s；单位路程用时下降抵消 1.06 s，净增 13.95 s。这是算术分解，作者端的路线、输入及构建未确认。</p><p>原种子未引导 Circle，Standard+0.5 从冻结版的 75/80 变为合并版 74/80。Demo 主角在两版均仅于 Standard+2.0 到达，都是 90.4 s。</p></section>
<a href="README.md">报告与复算命令</a>　<a href="results/paired_effects.csv">逐种子效应</a>　<a href="results/common_requests.csv">共同请求分解</a>　<a href="../人群导航论文复现报告.html">首次复现图谱</a></html>'''
    (HERE/'优化复核.html').write_text(page,encoding='utf-8')


if __name__=='__main__':main()
