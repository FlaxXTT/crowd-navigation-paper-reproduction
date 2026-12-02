# 接触力与双向 UTurn

同一视频标定场景和发现种子 20201203 下，把 80 kg 智能体的法向刚度从 2000 改为 **5000 N/m**，双向 Standard 基线合格人数从 516 降至 475，平均慢行从 1.81 s 增至 3.89 s；原文分别为 37 人、13.30 s。双向 Streams 基线从 529 降至 510 人，慢行从 0.96 s 增至 1.88 s；原文为 26 人、19.67 s。单纯改变接触刚度加重了拥堵，尚未产生论文报告的大范围死锁。[原表](../../comparison/paper_tables.csv) · [逐格输出](results.csv)

**刚度有同期一手依据。** 在 2020 年 2 月 13 日，作者的开发分支已经同时具备 k=5000、人墙接触、含墙首碰、绝对速度差和未经越界保护的角度。该角度的具体算术与 2019 年首发版有别。2 月 19 日源代码修复了潜在 NaN。2 月两个原函数都做了独立 300 s 实验。完整时间线和主线合并日期见[同期源码与实跑](history.md)。

## 模型来源与积分

- 1995 年文献 [19] 为行人间距离定义带方向的势函数，墙的斥力由距边界的距离势梯度给出。论文的运动恢复项与目标期刊类似。它没有给出现行代码的 2000 或 5000 N/m 穿入弹簧参数，也没有给出后来的滑动摩擦常数。[Helbing 与 Molnár 1995，式 2–5](https://arxiv.org/pdf/cond-mat/9805244)
- 2000 年文献式 2、3 在盘重叠量 h>0 时另加法向身体力 kh，以及与切向相对速度 (v_j−v_i)·t 成正比的滑动摩擦力 κh((v_j−v_i)·t)t；墙取静止速度。文中 k=120000 N/m，κ=240000 kg/(m·s)，另一个 2000 **N** 参数属于指数社会斥力的强度。三个量单位和作用各异。作者说明当时按速度增量自适应缩短步长，默认最大 0.01 s。[2000 年公式及参数](https://arxiv.org/pdf/cond-mat/0009448) · [原作者积分说明](https://coss.ethz.ch/publications/supporting/escape-panic.html)
- 2020 年 4 月 23 日 UMANS 官方快照按盘穿入量和墙最近点穿入量分别求法向力，默认 5000 N/m、固定质量 80 kg。该策略没有切向摩擦。策略内先把最优速度松弛为加速度，对加速度与无接触速度作限幅，再加接触速度增量 F·dt/80，用新速度更新位置。该时点示例 XML 使用 19 个方向、两档和 0.25 s 松弛时间。期刊冻结式在 0.1 s 步长、0.25 s 松弛、80 kg 下直接更新，没有移植这两个限幅。[2020 年策略](sources/2020/src/Engine/core/policy.cpp) · [刚度声明](sources/2020/src/Engine/core/policy.h) · [积分](sources/2020/src/Engine/core/agent.cpp)
- 后期 UMANS 6ac29c7 把默认接触系数改写为 5000/80，并把默认质量改为 1。最终接触加速度仍由接触力除模拟质量取得；恢复到本地 80 kg 时与 5000 N/m 等效。作者同年另一篇关于高密度流的研究在式 14–15 也明确给出正穿入时的人、墙法向弹簧，并将 1995 年的主动避碰和 2000 年的机械接触区分开。[后期系数](sources/later/src/Engine/core/policy.h) · [三个归档快照的文件与哈希](sources/manifest.json) · [van Toll 等 2020，§5.2](https://www.sce.carleton.ca/faculty/wainer/papers/MIG2020-DenseCrowdsSPH%20-%20van%20Toll%20et%20al%20-%20Author%20version.pdf)

## 先登记后筛查

所有行均使用同一视频几何、请求流、2019 首发角度移植与绝对值速度项。180 s 筛查只在同一截尾时点比较。表中流量为双向两组最后 60 s 实际到达的人数，快慢为 +2.0 减基线的平均合格旅行时间。[登记](protocol.md) · [短程与全程结果](results.csv)

|单因素|单向时间差 Standard / Streams，s|双向时间差 Standard / Streams，s|双向末 60 s，Standard → +2.0|双向末 60 s，Streams → +2.0|
|---|---:|---:|---:|---:|
|冻结 2000 N/m|−4.02 / −2.82|−6.55 / −2.84|170 → 174|179 → 175|
|同期 5000 N/m|−10.34 / −4.20|−12.38 / −5.07|162 → 170|166 → 177|
|忽略已接触且正在分离的人盘 TTC|−10.23 / −3.92|−12.15 / −4.36|156 → 176|173 → 176|
|TTC 中令所有邻人静止|+5.03 / −0.34|+1.64 / −1.40|169 → 167|169 → 167|
|加入 2000 年文献的切向摩擦|8 场均数值失稳|—|—|—|

分离条件采用当前距离导数的符号，检查本候选速度与邻人当前速度之差。历史 GetCost 设置 ignoreCurrentCollisions=false，所有当前接触均返回零。把所有邻人冻结在当前圆心以计算未来的 TTC，是与作者相对速度代码不同的几何解释。此举反转 Standard 增强效应，未提供改进。切向摩擦在冻结的 0.1 s 步长下，首次越过预定 8 m/s 停止阈值的速度为 9.26–135.43 m/s，8 格均排除。对相同质量的两盘，单独显式更新该摩擦项的切向相对速度放大因子为 1−2κh·dt/m；穿入大于 3.33 mm 时其绝对值已超过 1。本实验只评价此力项与当前积分器的组合。[失败格与首个异常样本](raw/20201203/1800/slip) · [变换代码](run.py)

## 300 s 完整对照

|场景 / 指标|2000 N/m|5000 N/m|原论文|
|---|---:|---:|---:|
|单向 Standard +2.0 用时差，s|−5.12|−10.88|−13.17|
|单向 Streams +2.0 用时差，s|−1.13|−3.26|−11.14|
|双向 Standard +2.0 用时差，s|−6.87|−13.88|−9.59|
|双向 Streams +2.0 用时差，s|−2.69|−6.28|−8.37|
|双向 Standard 合格人数，基线 → +2.0|516 → 537|475 → 533|37 → 532|
|双向 Streams 合格人数，基线 → +2.0|529 → 530|510 → 531|26 → 165|

5000 N/m 把单向 Standard 的用时收益拉近了原文，却令双向 Standard 的用时收益超过刊载值。双向最后一分钟，5000 N/m 的两基线仍各有 168、179 人到达。包含本轮历史原函数验证，共 72 个运行，64 个走到登记终点，8 个滑动摩擦反事实按数值阈值终止。带数值审计的 2000 N/m 对照与主实验的 32 份运动 CSV 逐字节相同。[校验](verification.json)

复算从工作区根目录运行。源码挂载为 run.py 中的 transform(local_source, model)，同期原函数另用 february.py 中的 transform。全程数据仅使用发现种子。

```powershell
python search90/contact_search/sources.py
python search90/contact_search/run.py --build
python search90/contact_search/run.py --names control k5000 --ticks 3000
python search90/contact_search/history.py
python search90/contact_search/scan_history.py
python search90/contact_search/february.py
python search90/contact_search/verify.py
```
