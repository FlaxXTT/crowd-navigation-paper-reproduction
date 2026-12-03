# 人群导航的拓扑策略 · 独立复现

[自动化论文复现 Workbench](https://github.com/FlaxXTT/paper-reproduction-workbench)

复现 Wouter van Toll 和 Julien Pettré 的 *Synchronizing navigation algorithms for crowd simulation via topological strategies*。新增绕行策略后，单向、双向通行和环境引导的主要趋势得到支持；对向拥堵的严重程度、Demo 的改道序列和部分数值仍有差距。[原文 DOI 10.1016/j.cag.2020.04.003](https://doi.org/10.1016/j.cag.2020.04.003) · [独立复现报告 HTML](search90/阶段报告.html) · [各轮优化结果](#各轮优化结果) · [完整归档与恢复方法](ARCHIVE.md)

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

## 各轮优化结果

每行采用该轮自己的对照和观察窗口。用时差为增强版减基础版，负值表示提速。采用状态以锁定的正式复现为准。短测显示的变化只用于该轮筛查。[锁定模型与保留种子](search90/selection.md) · [完整实验档案](ARCHIVE.md)

| 优化轮次 | 改了什么 | 优化前后 | 最终采用 | 代码与结果 |
|---|---|---|---|---|
| 视向更新 | 保留松弛后的视向速度，感知时再归一化 | 三个种子单向效应平均绝对误差 20.33 → 20.45 s，同向数 0/21 → 0/21 | 未进入锁定模型 | [代码](optimization_review/src/model.hpp) · [数据](optimization_review/results/effects_score.csv) · [对照图](optimization_review/results/time_effects.png) |
| 墙角接触去重 | 保留两个独立墙面法向力，合并重复接触点 | 夹具中的角点力从单轴 100 N 变为两轴各 100 N。单向效应误差 20.33 → 20.33 s | 夹具修复保留，未进入锁定模型 | [代码](optimization_review/src/local.cpp) · [数据](optimization_review/local_review.md) · [对照图](optimization_review/results/time_effects.png) |
| 全局起终点接入 | 在同一次 A* 中计入起终点连接代价 | 2.5 m 直道夹具从无解变为可走。单向效应误差 20.33 → 20.18 s | 夹具修复保留，联合端点 A* 未进入锁定模型 | [代码](optimization_review/src/planning.cpp) · [数据](optimization_review/planning_review.md) · [对照图](optimization_review/results/time_effects.png) |
| 三项工程修复合并 | 合并视向、墙力和端点接入 | 相同印刷代价下，单向效应误差 20.33 → 20.23 s，同向数仍为 0/21 | 未采用合并版本 | [代码](optimization_review/run.py) · [数据](optimization_review/results/effects_score.csv) · [对照图](optimization_review/results/time_effects.png) |
| 速度差的符号 | 单独将印刷式的有符号速度差换为公开代码的绝对值 | 冻结架构单向效应误差 20.33 → 14.24 s，同向数仍为 0/21 | 采用绝对值，最终随历史内核接入 | [代码](search90/historical_kernel/upstream/bodies.inc) · [数据](optimization_review/results/effects_score.csv) · [对照图](optimization_review/results/time_effects.png) |
| 早期几何与入口试验 | 比较不同缩放和发放位置 | 300 s 单向 Standard+2.0 用时差，原布局 +3.84 s，半米网格假设 +4.52 s，端部线段假设 +2.09 s | 采用其后有视频依据的场景版本 | [代码](search90/input_model.py) · [数据](search90/geometry/screen_3000_20201203-71001.csv) · [对照图](figures/optimization/06.svg) |
| 规划净空与吸引点 | 试验更大净空、圆盘可达吸引点及实体墙端点 | 300 s 单向 Standard+2.0 用时差 +3.84 s → +5.48 s（更大净空）、+5.51 s（圆盘可达） | 未采用 | [代码](search90/navigation/run.py) · [数据](search90/navigation/arms.csv) · [对照图](figures/optimization/07.svg) |
| 角函数、首碰与枚举 | 筛查早期浮点角度、候选次序、余弦夹紧及当前接触 | 180 s 单向 Standard+2.0 用时差 +4.53 → −5.21 s（首发角度）；同一枚举筛查中 float → clamp 为 −7.20 → +3.34 s | 采用后续历史内核；首发版与夹紧版未采用 | [代码](search90/sampler.py) · [数据](search90/sampler/scores_20201203_1800.csv) · [对照图](figures/optimization/08.svg) |
| 视频标定输入 | 复测 UTurn 外轮廓与入口、Circle 双圈和 Demo 周期配角 | Circle 初态从单圈 80 人改为内外各 40 人。图 7 基础版与增强版的铺开宽度分别从臂宽的 29.6%、68.7% 变为 52.0%、68.6%（视频标定分支） | 采用视频标定输入 | [代码](search90/inputs/uturn_inputs.py) · [数据](search90/inputs/%E8%A7%86%E9%A2%91%E6%BA%AF%E6%BA%90.md) · [对照图](search90/flow_evidence/direction_maps.png) |
| 同期历史避碰内核 | 接入原 C++ 候选采样、碰撞和代价函数 | 回到历史核后，300 s 单向增强比基线快 11.25 s（Standard）和 2.44 s（Streams）；双向基线仍有 477、488 人合格 | 采用，另保留本地规划与接触实现 | [代码](search90/historical_kernel/build/local.cpp) · [数据](search90/historical_kernel/results_3000.csv) · [对照图](figures/optimization/10.svg) |
| 速度代价的参考量 | 只把代价基准从调整速度改成标称速率，采样半径保持不变 | 300 s 单向 Streams 80.15 → 71.92 s，Streams+2.0 77.71 → 68.21 s | 保持历史内核的调整速度参考 | [代码](search90/historical_kernel/nominal.py) · [数据](search90/historical_kernel/report.md) · [对照图](figures/optimization/11.svg) |
| Circle 到达后是否留作圆盘 | 比较移除已到达者和保留其物理占位 | 占位后 Standard 末次到达 36.1 → 159.7 s，Standard+0.5 的抵达人数 80 → 78 | 保留到达即移除 | [代码](search90/inputs/circle_retain.py) · [数据](search90/inputs/circle_retention.csv) · [对照图](figures/optimization/12.svg) |
| Demo 配角定期入场 | 按视频每 1.5 秒补充移动配角 | 早期角函数分支中，Standard+2.0 主角到达 36.3 → 39.5 s，路径替换 6 → 9 次 | 采用周期入场；锁定版同时校准场景几何 | [代码](search90/inputs/demo_inputs.py) · [数据](search90/inputs/raw_angle_demo.csv) · [对照图](figures/optimization/13.svg) |
| 法向刚度 | Circle 同人数帧以近邻间距比较 2,000 与 5,000 N/m | 最近邻距离中位数 0.330 → 0.376 m；原视频约 0.464 m。三个分位数平均绝对差 0.122 → 0.064 m；在另一组受控双向 Standard 中，合格数 516 → 475 人，慢行 1.81 → 3.89 s | 采用 5,000 N/m | [代码](search90/packing/calibrate.py) · [数据](search90/contact_search/report.md) · [对照图](figures/optimization/14.svg) |
| 圆盘硬不穿透 | 在接触力之外增加法向分离投影 | 300 s 双向 Standard 合格数 495 → 374；增强版 529 → 531。多个 Circle 条件未通过收敛检查 | 未采用 | [代码](search90/nonpenetration/project.hpp) · [数据](search90/nonpenetration/results.csv) · [对照图](figures/optimization/15.svg) |
| 人际与墙面的切向阻尼 | 试 0、1.5 万、6 万、12 万、24 万及限幅版本 | 0 → 6 万时，图 8 空间误差 23.3 → 6.2 个百分点；双向基础版末 60 秒到达 147 → 20 人，增强版 173 → 125 人 | 采用 6 万，属于复现选定的参数 | [代码](search90/friction_range/build.py) · [数据](search90/friction_range/ranking.csv) · [对照图](figures/optimization/16.svg) |
| 门户之间的约束回退 | 按实际门户连线补全窄梯形通道 | Demo 首次真正接受改道 10.3 → 3.8 s，提前 6.5 s。最终仍有 25 次路径替换，原文为 4 次 | 采用 | [代码](search90/door_graph.inc) · [数据](search90/audit/routing_verdict.md) · [对照图](search90/demo_decision/slit_fixture.png) |
| 同通道改道的冷却策略 | 试验只有剩余通道序列改变才替换路径 | 保留旧路径的变体把 Demo 替换次数 25 → 3；最终采用的模型仍为 25 次 | 未采用该冷却变体 | [代码](search90/deep/doors_friction-keep/planning.cpp) · [数据](search90/behavior_checks/discovery.csv) · [对照图](figures/optimization/18.svg) |
| 统一候选与保留组 | 合用视频输入、历史选速、切向阻尼和门户回退 | 早期基准七个单向效果在三种子上同向 0/21，锁定候选在另一组三个保留种子为 21/21。两批各自验证，不能当同种子消融 | 采用为正式复现 | [代码](search90/study.py) · [数据](search90/acceptance/summary.csv) · [对照图](figures/optimization/19.svg) |
| 四线程计时 | 分开计时 12 步并复核轨迹和事件 | 加入计时后 65 份运动和事件记录逐字节一致；9 组中 8 组的前两大开销顺序与论文一致 | 采用为计时分支 | [代码](search90/selected_performance/doors_friction/build/sim.cpp) · [数据](search90/selected_performance/doors_friction/figure10.csv) · [对照图](figures/10-reproduced.png) |
| 沿墙滑动 | 触墙时保留可行的切向速度 | 双向 Standard 末 60 秒到达人数相对清零守卫为 −10、−2；Streams 为 +24、−13（两个发现种子） | 未采用 | [代码](search90/wall_response/slide.hpp) · [数据](search90/wall_response/pairs.csv) · [对照图](figures/optimization/21.svg) |
| Streams 邻人选择 | 试静止邻人、历史夹角及按实际速度取视锥 | 仅加入静止邻人，单向基础版慢行相对对照 +0.257、−0.129 s；其余两种也在两个种子间反号 | 未采用 | [代码](search90/stream_perception/run.py) · [数据](search90/stream_perception/results.md) · [对照图](figures/optimization/22.svg) |
| 采样半径接入流速 | 使用 Streams 调整后的速度模缩放避碰采样半径 | 180 s 单向慢行 1.57 → 7.49、1.90 → 7.50 s；引导慢行 0.45 → 0.41、0.33 → 0.52 s（两个种子） | 未采用，引导结果随种子反号 | [代码](search90/speed_transfer/run.py) · [数据](search90/speed_transfer/results_1800.csv) · [对照图](figures/optimization/23.svg) |
| 同期运动更新 | 拆分加速度和速度限幅、视向公式，再检查舍入敏感性 | 两项同时改后，双向两基线末分钟合计到达相对对照 +13、+75 人，堵塞更弱 | 未采用 | [代码](search90/motion_policy/run.py) · [数据](search90/motion_policy/screen.csv) · [对照图](figures/optimization/24.svg) |
| 有限墙段首次碰撞 | 按有限墙段内真正的圆盘接触点计算时间 | 解析夹具 1.3173 → 1.0000 s。300 s 双向 Standard 合格数 133 → 86、141 → 114；四变体数值命中 11 → 3、5 → 6 | 修复保留为独立分支，未进入锁定模型 | [代码](search90/interfaces_audit/wall_interior.inc) · [数据](search90/interfaces_audit/wall_cells.csv) · [对照图](figures/optimization/25.svg) |
| 两盘退化根与已有接触 | 修相切重根与分离同速，并测试忽略当前接触 | 仅修退化根，两个种子的末分钟通量均无变化；剔除相离接触后 Standard 为 −21、+37，Streams 为 +63、+43 人 | 未进入锁定模型 | [代码](search90/pair_contact/run.py) · [数据](search90/pair_contact/gates.csv) · [对照图](figures/optimization/26.svg) |
| Streams 局部密度 | 按墙后遮挡缩小可见面积，再测试近邻分子 | 300 s 引导 Streams 用时 64.92 → 75.89、64.41 → 72.73 s，原文 74.24 s；单向同向数 7 → 6，Circle Complete 80 → 79 人 | 未采用，保留引导场景的机制证据 | [代码](search90/density_speed/run.py) · [数据](search90/density_speed/comparison.csv) · [对照图](figures/optimization/27.svg) |
| 取消到达后的碰撞惩罚 | 候选先进入目标盘时取消终点后的碰撞惩罚 | 同状态下两名独行者由观察至 180 s 仍未到达，改为干预后 1.3、9.7 s 到达。密度候选 Circle Complete 79 → 80 人；完整单向仍 6/7 同向 | 未进入锁定模型 | [代码](search90/orbit/goal_time.hpp) · [数据](search90/orbit/intervention.csv) · [对照图](search90/orbit/same_state.png) |
| 分离人际和墙面阻尼 | 逐一关掉一类接触的切向项 | 只留墙面阻尼后，双向 Standard 末分钟到达比双开的对照多 92、106 人 | 保持两者均启用 | [代码](search90/bottleneck/contact_roles.py) · [数据](search90/bottleneck/contact_gates.csv) · [对照图](figures/optimization/29.svg) |
| 人际干摩擦 | 用有静摩擦的库仑冲量替代线性切向力 | 双向 Standard 300 s 合格数 133 → 110、141 → 189；旅时至少 180 s 的人数 31 → 20、27 → 26 | 未采用 | [代码](search90/bottleneck/static_friction.inc) · [数据](search90/bottleneck/certified_tail.csv) · [对照图](figures/optimization/30.svg) |
| 隐式单边法向弹簧 | 按预测帧末侵入量求法向冲量 | 5,000 N/m 时，240 s 双向增强版合格人数相对对照少 140、85 人；20,000 N/m 时基础版旅时至少 120 s 的人数多 31、26 | 未采用 | [代码](search90/bottleneck/normal.inc) · [数据](search90/bottleneck/normal_gates.csv) · [对照图](figures/optimization/31.svg) |
| 运动状态单精度 | 位置或全运动状态按 float 写回 | 仅位置改为 float，图 8 下游颜色占比误差相对对照 +10.36、−5.89 个百分点；两种子改善方向相反 | 未采用 | [代码](search90/bottleneck/precision.py) · [数据](search90/bottleneck/precision_gates.csv) · [对照图](figures/optimization/32.svg) |
| 入场速度与积压 | 核对 FIFO，另令行人以标称速度入场 | 120 s 前均无入场积压。基础版下游着色 21.5% → 21.1%、27.4% → 23.2%；原图约 4.4% | 未采用新的入场速度，FIFO 保留 | [代码](search90/bottleneck/precision.py) · [数据](search90/bottleneck/launch_spatial_120.csv) · [对照图](figures/optimization/33.svg) |

仓库可浏览方法、报告和主要表格。完整 Release 含每轮原始运行、被筛掉的候选、原件、归档二进制及各文件的 SHA-256。恢复到空目录后，可用同一工作区布局运行源码和评分程序。[完整复现目录](ARCHIVE.md) · [复算、全部机制研究索引](search90/README.md) · [独立的 Workbench 工具仓库](https://github.com/FlaxXTT/paper-reproduction-workbench)

此前通过插件制作的本论文图版也保存在仓库中。[Workbench 图版实例](Workbench插件交付/已有论文图版示例.html)
