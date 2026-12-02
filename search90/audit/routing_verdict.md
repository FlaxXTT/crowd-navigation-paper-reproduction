# 首次改道原因与额外路程：独立二审

本裁决只核已有证据，不重跑实验，不读取保留种子。后续候选为 `doors_friction/video3/aligned`。历史 UTurn 个案与所选候选的 Demo 个案分别裁决，不能交换数值。

## 历史 UTurn 个案

采纳有范围限制的结论。ID 10 在 5.4 s 首次接受 C 层路径替换，当时通道序列相同；23.2 s 是此人的首次换通道，不能称全场第一次重规划。前者由邻人 1、6 的侧判定冲突触发。后者的现场中，邻人 1 限制直行，获选半速左偏 25.714° 的速度 #6 将柱 5 的策略从 R 改为 L；仅保留/删除柱 5 约束的查询分别恢复新/旧通道，支持该约束对当次通道选择的因果解释。侧判定窗缩短 0.020 s 即变成 X，显示边界敏感性；不能把它当作者实现的逐帧事实。

额外路程应分别报告：同点旧剩余计划换新计划为 +1.311307466 m；同点有约束与无约束重搜为 +1.313618644 m；两正式策略在相同截面 −12 至 −30 的实际路程差为 +0.900514790 m，但交点坐标不同。只拒绝 23.2 s 这一帧的全程差为 +0.312642518 m，拒绝臂下一帧就接受同一通道，因此仅支持提早一帧接受的反馈效应。整套增强策略对 Standard 全程反而为 −0.336869583 m，不能写成这次改道多走的因果量。

证据：`route_audit/replay/event_54.json`、`event_232.json`、`target_probes.json`、`verification.json`，`route_audit/open_geometry/checked_232.json`、`route_audit/measurements/walked.json` 和 `physical_crossings.csv`；既有补完裁决中的口径与这些归档一致。上述值属于历史冻结模型，不能移植为 doors_friction 的 UTurn 测量。

## 所选候选 Demo

冻结旧规划器在 3.8 s 正确产生小柱 o2 的 L→R 静态冲突，却返回空路。西侧路径满足约 0.5 m 净空；既有逐段检查和有向图可达性把失败定位为梯形代表点导致额外截线交叉，而非真实通道不存在。此处的“第一次请求”与旧模型 10.3 s 的“第一次接受”必须区别。

所选 doors_friction 增加门户到门户回退；既有候选输出确认 3.8 s 的替换已接受，位置 (4.234024042, 10.60970254) m，随后 8.1、10.1、12.1 s 再接受。故“首次改道因规划器空路而拒绝”只适用于修复前模型；在所选候选中，首次接受由该静态绕柱冲突触发。后续共 25 次替换，不能沿用旧模型 55 次或称仅四次。

证据：`search90/demo_decision/报告.md`、`first_rejected/edges.csv`、`cell53_doors.csv`、`fixture/joint.csv`，`search90/deep/doors_friction/planning.cpp` 的 `via_doors` 回退，`search90/behavior_checks/doors_friction.json` 的 `demo_events`，以及发现种子 20201203 的 `raw/demo__std20/receipt.json`（执行文件哈希对应候选 manifest）。

所选候选首次改道的“额外路程”尚无同点旧/新完整计划及对应单次干预量测，裁决为未知。不能把历史 UTurn 的 +1.3113 m 或旧 Demo 的路线长度移用；到达、换路次数或圈位吻合不证明额外路程。
