# 拓扑策略人群导航复现

[交互图表及验收结果](阶段报告.html) · [220 个完整条件的逐种子汇总](acceptance/summary.csv) · [每项指标的命中数](acceptance/numeric_by_metric.csv)

**独立复现研究已完成，论文结果部分重现。** 在三个保留种子上，单向七项时间比较全部同向，双向策略增强和引导的通行收益均重现。七个增强 Circle 条件全员到达。双向 Standard 合格到达人数仍为 113–128 人，原文为 37 人；Demo 路径替换次数也有实际差异。代码、输入、逐人输出和图表均可核查。

本目录记录解盲后的研究。原方法盲复现在 `runs/blind` 与 `freeze` 中。前期自定的逐数字严格检查仍作为差异诊断。按该口径，保留组得分 58.29–60.12，13 分不确定；三张数值表均低于前期的 74/82 门槛。[验收口径](protocol.md) · [选择记录](selection.md) · [代码、证据与输入散列](locked/selection_81001_81003.json)

| 问题 | 可重复核对的证据 |
|---|---|
| 怎么恢复场景 | [补充影片及量测](inputs/视频溯源.md)，[Demo 几何与初态生成器](demo_geometry/recover.py) |
| 哪些避碰行为出自公开代码 | [同期公开源码及对照](historical_kernel/report.md)，[两种角函数的版本时间线](contact_search/history.md) |
| 哪项参数来自本次研究 | [切向摩擦强度的配对试验](friction_range/报告.md)，[硬圆盘约束不收敛的条件](nonpenetration/报告.md) |
| 首次改道为何失败，改了哪段代码 | [现场断边与解析可行路径](demo_decision/报告.md)，[门户回退实现](door_graph.inc)，[独立二审](audit/routing_verdict.md) |
| 拥堵与分流怎样核对 | [图 7–8 像素及速度量测](flow_evidence/报告.md)，[图 6 和图 9 逐轨迹校验](behavior_checks/报告.md) |
| 哪些新假设没通过筛选 | [触墙保留切向速度](wall_response/report.md)，[Streams 静止邻居、历史夹角和速度视锥](stream_perception/results.md) |
| 四线程性能能否对照 | [65 份逐字节核验与图 10](selected_performance/doors_friction/report.md) |
| 引导与单向的慢行差距是否来自同一层 | [执行速度、指令速度与正常行走速率可行区间](speed_transfer/results.md) |
| 二审发现的有限墙段误判如何修复 | [解析夹具与双向 300 s 实测](interfaces_audit/results.md) |
| 作者同期运动更新能否解释双向通量 | [动力限幅与视向的单因素测试](motion_policy/results.md) |
| 引导场景提高局部密度后会怎样 | [六个组合、两组 300 s 逐表成绩](density_speed/results.md) |
| 当前接触和退化首碰能否解释堵塞 | [解析修复和双向通量](pair_contact/results.md) |
| 为何只剩最后一人仍绕圈 | [从同一帧切换选速后的轨迹](orbit/same_state.png) · [两名行人的干预记录](orbit/intervention.csv) |
| 双向堵点中哪些人通过太晚 | [个体分布与接触机制试验](bottleneck/results.md) · [末次过柱侧和行走时间](bottleneck/passage_people.csv) |

图 6 和图 9 的输入在不同种子间固定，性能取自发现组的同一算法。独立随机重复仅适用于 UTurn。220 个条件含 88 个发现条件和 132 个保留条件，并非 220 次随机重复。数值表逐格残差、显著性和轨迹核对保存在 `study/doors_friction_video3_aligned/<seed>/score/`。

## 从已有档案复算

在工作区根目录运行下列命令。第一项重新核对首次冻结，第二项核对所选版本的 220 个原始收据并汇总机器评分、方法二审和同候选性能证据，最后一项生成 HTML。

```powershell
python -B tools/freeze.py verify
python -B search90/acceptance.py
python -B search90/report.py
```

要从逐人数据重算任意种子的机器评分，可使用下例。二审所核实的方法与真实性能流程共 8 分，由上面的 `acceptance.py` 在机器分之上按已登记分项归并。

```powershell
$runFolder = 'search90/study/doors_friction_video3_aligned/81001'
python -B search90/rescore.py "$runFolder/raw" "$runFolder/score"
```

发现阶段候选采用各自的快照、编译命令和收据。归档结果以对应收据的二进制散列为准。重新编译可能改变 Windows 可执行文件散列。保留组限定为同一个已锁定的二进制及同一套输入生成和评分规则。

交付复查用已锁定二进制重新执行保留种子 81001 的双向 Standard、Standard+2、引导 Circle 与 Demo，20 份轨迹、路径事件、逐人、逐帧和阻尼记录与归档逐字节一致。[重放散列](delivery_verification/verified.csv)
