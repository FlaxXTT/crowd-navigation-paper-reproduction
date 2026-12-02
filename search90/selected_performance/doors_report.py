"""Produce the doors_friction discovery-set report from verified measurements."""
import json
from measure import P,VARIANTS,csv_read,save
from compare import summarize

d=P/'doors_friction'
summarize('doors_friction')
audit=json.loads((d/'audit.json').read_text())
assert audit['primary_rows']==9 and audit['verified_runs']==13
rows=csv_read(d/'figure10.csv')
measurements=csv_read(d/'measurements.csv')
def vals(key):return [float(r[key]) for r in rows]
def range_of(key):
    xs=vals(key)
    return f'{min(xs):.2f}–{max(xs):.2f}'
def seq(arm,key,percent=False):
    group=sorted((r for r in measurements if r['variant']==arm),key=lambda r:int(r['rep']))
    return '、'.join(f"{float(r[key])*(100 if percent else 1):.2f}" for r in group)

complete=next(r for r in rows if r['variant']=='complete')
rubric=dict(
    protocol_scope='search90/protocol.md, performance section',
    methods=dict(weight=2,measured='12 separately timed real operations, per-frame normalization and 4 actual OpenMP threads; CPUs and OS recorded',status='measurement conditions documented; algorithms and CPUs differ'),
    nine_absolute_values=dict(weight=4,comparable_rows=0,total_rows=9,status='unknown on original CPU; no cross-CPU absolute credit'),
    stage_ranking_share=dict(weight=2,top_two=audit['matched_top_two'],top_three=audit['matched_top_three'],rows=9,complete_local_share=float(complete['share_394_local']),complete_paper_share=float(complete['share_394_paper']),status='partial empirical agreement'),
    frame_and_scale=dict(weight=2,measured_frame_ms=[min(vals('local_wall_ms')),max(vals('local_wall_ms'))],observed_peak_agents=max(vals('peak_population')),frames_over_budget=sum(vals('frames_over_budget')),tested_5500_6000=False,status='local full-frame budget verified at observed population; extrapolation unverified'),
    independent_score=None,reason='protocol assigns joint weights without fractional split for ordering versus share or for full frame versus extrapolation')
save(d/'rubric.json',rubric)
lines=[
'# 最终候选 doors_friction 的四线程性能',
'',
f"最终候选的九种单向 UTurn 变体已在发现种子 20201203 上全部跑满 300 s。九次主测和四次重复的 **{audit['verified_csv']} 份 CSV** 与正式程序逐字节一致，覆盖运动轨迹、逐人、逐帧、接受事件及摩擦诊断。各次测量均在 50–300 s 记录 2500 帧的实际线程数并核验为 4。[运动和事件核验](verification.csv) · [构建溯源](build/manifest.json)",
'',
f"九行中，原文前两大开销（可见区域步骤 3、避碰步骤 9）的次序有 **{audit['matched_top_two']}/9** 行一致；原文前三项 3、9、4 的完整次序有 **{audit['matched_top_three']}/9** 行一致。Complete 的这三项合计占本机 **{100*float(complete['share_394_local']):.1f}%**，原图估读 **{100*float(complete['share_394_paper']):.1f}%**。[逐行对照](figure10.csv) · [原图 108 个分层估读](../../performance/paper_stages_estimated.csv)",
'','|变体|本机 μs/人帧|原图估读 μs/人帧|本机全帧均值 ms|本机步骤排名|本机 3、9、4 占比|','|---|---:|---:|---:|---|---:|']
for r in rows:
    lines.append(f"|{r['variant']}|{float(r['local_us']):.2f}|{float(r['paper_us_estimate']):.2f}|{float(r['local_wall_ms']):.2f}|{r['ranked_three'].replace(' ','、')}|{100*float(r['share_394_local']):.1f}%|")
lines.extend(['',
f"Standard 三次总耗时为 {seq('std','substeps_us_agent_frame')} μs/人帧；Complete 为 {seq('complete','substeps_us_agent_frame')} μs/人帧。同一二进制、同一输入也存在墙钟波动。表中显示第一次完整测量，各次完整结果与五段 50 s 时间块均保留。[全部测量](measurements.csv) · [分块统计](blocks.csv)",
'','## 原约定的性能分项','',
'|子项|权重|该候选的证据与边界|','|---|---:|---|',
'|十二步、四线程与机器条件|2|十二项均由实际计算计时，统计单位、窗口、现场人数归一顺序、线程数以及双方硬件/系统均记录。步骤 2 定位本地导航网格并复用于重规划，步骤 3 用角度扫描构造完整可见区域供步骤 4 使用。历史程序使用网格遍历。|',
'|九组总耗时与原图 ±10%|4|九行本机绝对值均已测得。作者使用 Windows 10、i7-7920HQ，本地为 Windows 11、i7-14650HX，缺同机原实现或跨机校准，绝对时间不作得分依据。|',
f"|开销前三及占比|2|前二 {audit['matched_top_two']}/9、前三 {audit['matched_top_three']}/9；Complete 中 3、9、4 的占比与原图相差 {abs(100*(float(complete['share_394_paper'])-float(complete['share_394_local']))):.1f} 个百分点。此项只支持部分对应。|",
f"|全帧耗时与实时规模|2|本机 {range_of('mean_population')} 人平均在场、观察峰值 {int(max(vals('peak_population')))} 人。九行全帧均值 {range_of('local_wall_ms')} ms；22500 个主测帧中 {int(sum(vals('frames_over_budget')))} 帧超过 100 ms。作者预计的 5500–6000 人未经同条件实测，规模项保留未知。|",
'',
'原约定没有进一步规定“前三排序／占比”和“全帧／规模”内部如何拆分分值。本报告保留各项事实，不引入新的部分给分细则。[机器记录](machine.json) · [机器可读分项](rubric.json) · [原验收约定](../../protocol.md)',
'','## 复跑','',
'在工作区根目录运行。正式运动对照固定使用 doors_friction / video3 / aligned 的 20201203 输入；计时只同时启动一个仿真进程。门图规划、完整历史局部核、切向摩擦系数 60000、接触链接组装与隐式求解顺序来自正式候选。每帧的约束重规划事件按代理次序记录，验收对照包含事件行及阻尼诊断。候选的源文件、原可执行文件及测量分支均有 SHA-256 记录。',
'','```powershell','python search90/selected_performance/measure.py --candidate doors_friction --repeat','python search90/selected_performance/doors_report.py','```',''])
(d/'report.md').write_text('\n'.join(lines),encoding='utf8')
