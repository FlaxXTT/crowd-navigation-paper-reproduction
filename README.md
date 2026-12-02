# 人群导航的拓扑策略 · 独立复现

复现 Wouter van Toll 和 Julien Pettré 的 *Synchronizing navigation algorithms for crowd simulation via topological strategies*。新增绕行策略后，单向、双向通行和环境引导的主要趋势得到支持；对向拥堵的严重程度、Demo 的改道序列和部分数值仍有差距。[原论文](https://doi.org/10.1016/j.cag.2020.04.003) · [独立复现报告 HTML](search90/阶段报告.html) · [完整归档与恢复方法](ARCHIVE.md)

| 论文观察 | 独立复现 |
|---|---|
| 单向增强变体用时降低 | 三个保留种子共 21/21 个比较同向。Standard+2.0 原文节省 13.17 秒，本地节省 12.42–13.59 秒。 |
| 双向重规划和环境引导改善通行 | 两项均在三个保留种子重现。基础 Standard 原文只有 37 人合格，本地为 113–128 人，拥堵程度有差距。 |
| Circle 的策略增强和引导 | 七个增强配置各 80 人全员抵达。引导配置中 80 人沿同一方向绕行，无人进入柱间十字通道。 |
| Demo 的主角结局 | 三种配置结局一致；增强版接受 25 次路径替换，原文为 4 次。 |
| 四线程成本 | 九组中有八组的前两大开销顺序与论文一致。原硬件绝对耗时及最大人数未验证。 |

## 核心方法

| 步骤 | 实现 |
|---|---|
| 全局路径 | 解析通道与定向截线。A* 选路径后用漏斗收紧。约束搜索失连时，直接检查同一梯形内门户之间的连线。[规划](search90/deep/doors_friction/planning.cpp) · [门户回退](search90/door_graph.inc) |
| 路径跟随 | 在上一参考点和吸引点之间更新参考点，并沿路径取前方 5 m 内首个受可见性限制的位置。[实现](experiment/planning.md) |
| 流速调整 | Streams 根据可见邻居的速度、局部密度和夹角，在个人偏好与感知流之间插值。[公式和假设](experiment/local.md) |
| 局部避碰 | 在半圆中枚举 15 个方向、两档速度，使用同期公开的作者代码计算首次碰撞与候选代价。[历史核](search90/historical_kernel/report.md) |
| 策略协调 | 将路径与速度转为逐障碍的左绕、右绕或未定。冲突时请求受约束的新路径。复现版的切向接触系数来自解盲后的试验。[策略定义](blind/method.md) · [接触对照](search90/friction_range/报告.md) |
| 场景与统计 | 用作者补充视频校准 UTurn、双圈 Circle 和 Demo。UTurn 只统计 50 秒后入场、300 秒前到达的行人。[场景溯源](search90/inputs/视频溯源.md) · [逐种子数据](search90/acceptance/summary.csv) |

## 图与对照

左右分别为论文图和复现图，点击可展开原尺寸。作者图出处为该论文图 6–10。

### 图 7 · 单向 UTurn

| 论文 | 复现 |
|---|---|
| ![图 7 原图](figures/07-paper.png) | ![图 7 复现](figures/07-reproduced.png) |

120 秒快照。三组依次为只做避碰、Standard、Standard+2.0。

### 图 8 · 双向 UTurn 与引导

| 论文 | 复现 |
|---|---|
| ![图 8 原图](figures/08-paper.png) | ![图 8 复现](figures/08-reproduced.png) |

增强组与引导组呈现分流，基础组仍有过多行人绕过堵点。[拥堵尾部、通道和接触试验](search90/bottleneck/results.md)

### 图 6 · 单智能体改道

| 论文 | 复现 |
|---|---|
| ![图 6 原图](figures/06-paper.png) | ![图 6 复现](figures/06-reproduced.png) |

复现中主角在 3.8 秒首次成功改道。该次改道实际多走的路程仍缺少同状态的实走证据。[独立二审](search90/audit/routing_verdict.md)

### 图 9 · Circle

| 论文 | 复现 |
|---|---|
| ![图 9 原图](figures/09-paper.png) | ![图 9 复现](figures/09-reproduced.png) |

增强与引导配置的轨迹和到达结果。[逐人核对](search90/behavior_checks/报告.md) · [独行者折返的干预](search90/orbit/results.md)

### 图 10 · 四线程耗时

| 论文 | 复现 |
|---|---|
| ![图 10 原图](figures/10-paper.png) | ![图 10 复现](figures/10-reproduced.png) |

各步骤相对开销可比较，绝对时间对应不同硬件。[计时与重复运行](search90/selected_performance/doors_friction/report.md)

## 各轮优化与复算

| 阶段 | 记录 |
|---|---|
| 盲态冻结、复审、解盲 | [掩码](blind/method.md) · [冻结清单](freeze/blind.json) · [审计](audit/README.md) · [原始差异](comparison/report.md) |
| 视向、墙面接触、起终点接入 | [工程修订及消融](optimization_review/README.md) · [首次改道追踪](route_audit/报告.md) |
| 视频输入、同期历史避碰核与接触力 | [视频标定](search90/inputs/视频溯源.md) · [作者历史](search90/contact_search/history.md) · [阻尼筛选](search90/friction_range/报告.md) |
| 门户规划修复、冻结统一候选 | [失连反例](search90/demo_decision/报告.md) · [模型选择](search90/selection.md) · [保留种子清单](search90/locked/selection_81001_81003.json) |
| 慢速指令、局部密度及目标后的碰撞 | [速度传递](search90/speed_transfer/results.md) · [密度](search90/density_speed/results.md) · [折返](search90/orbit/results.md) |
| 上游堵塞、长耗时尾部和隐式接触 | [双向排查](search90/bottleneck/results.md) |

仓库可浏览方法、报告和主要表格。完整 Release 含每轮原始运行、被筛掉的候选、原件、归档二进制及各文件的 SHA-256。恢复到空目录后，可用同一工作区布局运行源码和评分程序。[完整复现目录](ARCHIVE.md) · [复算、全部机制研究索引](search90/README.md) · [独立的 Workbench 工具仓库](https://github.com/FlaxXTT/paper-reproduction-workbench)

此前通过插件制作的本论文图版也保存在仓库中。[Workbench 图版实例](Workbench插件交付/已有论文图版示例.html)
