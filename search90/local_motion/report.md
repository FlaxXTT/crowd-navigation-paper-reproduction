# 作者局部选速的单因素复核

在冻结几何、请求流和规划器上，仅将局部选速的两项角度换成 UMANS 2019 首发函数的浮点语义，单向 UTurn 的七个增强变体全部缩短平均旅行时间。最佳解释是直行候选因余弦舍入越界而被排除。把余弦夹回合法区间，Standard+2.0、Streams+2.0 的旅行时间效应随即恢复为正值。期刊论文的实际构建版本仍未知。此处使用发现种子 20201203，观察到的机制不能证明论文结果源于同一数值行为。[两种角度的核验](angle_audit/summary.json) · [源码差分](build/raw_angle/against_abs.diff)

## 一次只改一项

统一参考为冻结版加绝对值速度代价。下表截到 180 s，只比较同一输入和筛选窗下两个变体的合格者平均旅行时间差。负数表示增强变体更快。刊载的完整 300 s 效应分别为 −13.17、−11.14 s。冻结+abs 完整运行的标准组和 Streams 组共 16 份运动日志与独立复审归档逐字节相同。[预登记](protocol.md) · [逐次结果及人数](results.csv) · [逐变体差值](paired.csv) · [校验](verification.json)

|单因素|Standard+2.0 减 Standard，s|Streams+2.0 减 Streams，s|
|---|---:|---:|
|冻结+abs|+4.53|+2.31|
|只对人计算选速 TTC|+0.64|−0.09|
|采用首发版角度|−5.21|−3.79|
|跳过当前接触对象|−12.79|−4.33|
|采用首发版浮点圆盘 TTC|+4.51|+2.26|
|只给 Streams 按当前速度取前向半圆|+4.53|+1.98|

跳过已接触对象的单向 300 s 效应为 −15.43、−5.84 s。两份公开作者代码都向函数传入 false，因此这组只用于检验接触机制。接触让所有候选对同一对象的 TTC 为零，三个其他代价项仍参与排序。跳过接触后，原本被零时间遮住的其他预测碰撞可以改变排序。[2019 首发 GetCost](https://gitlab.inria.fr/OCSR/UMANS/-/blob/a4c3ec8cf11115865fbd46b65e3950856649a644/src/CostFunctions/VanToll.cpp) · [后期 GetCost](https://gitlab.inria.fr/OCSR/UMANS/-/blob/6ac29c7a195e0a0df2ad12963a6065c4bdb6cad4/src/Engine/CostFunctions/VanToll.cpp)

## 完整 300 s 确认

|场景与增强|冻结+abs 用时差，s|首发角度用时差，s|刊载用时差，s|首发角度合格人数变化|刊载合格人数变化|
|---|---:|---:|---:|---:|---:|
|单向 Standard+2.0|+3.84|−6.54|−13.17|+22|+52|
|单向 Streams+2.0|+1.89|−3.78|−11.14|+7|+51|
|双向 Standard+2.0|−2.63|−6.00|−9.59|+9|+495|
|双向 Streams+2.0|−0.64|−4.74|−8.37|+11|+139|

单向三个 Standard 增强、三个 Streams 增强、Complete 的效应依次为 −6.54、−7.00、−7.04、−3.78、−4.10、−3.99、−7.13 s，七项速度也都提高。三个 Streams 增强路程分别比各自基线多 0.36、0.17、0.31 m，刊载结果各少约 0.8 m。双向的 Standard 基线仍有 518 人合格，论文只有 37 人；Streams 基线也有 518 人合格，论文只有 26 人。此次角度移植重现部分相对增益，尚未重现双向基线大范围死锁。[复算结果](paired.csv) · [刊载数值转录](../../comparison/paper_tables.csv)

## 直行候选为何失效

以无墙无人的 45° 直道为例。两个完全同向的单位向量经原作者 float 表示后，点积为 0.9999999404，两个长度的乘积为 0.9999998808，两者相除并转为 float 得到 1.0000001192。2019 代码直接计算 acosf，半速与全速直行的角度及总分均为 NaN。相邻 ±12.857° 的全速候选得同一有限分 0.44880。原采样器仅用小于比较更新最优值，故 NaN 候选落选。把同一直道旋转到 0° 时，直行全速得零分。无人无墙十个固定方向中，10°、15°、45°、75°出现该行为。实际前速为零时，首发代码把零向量的余弦置零，角度为 π/2；后续代码对零长度和越界余弦直接给零角度。[原函数运行输出](angle_audit/native_fixtures.csv) · [首发角度](https://gitlab.inria.fr/OCSR/UMANS/-/blob/a4c3ec8cf11115865fbd46b65e3950856649a644/include/tools/vector2D.h) · [后期角度](https://gitlab.inria.fr/OCSR/UMANS/-/blob/6ac29c7a195e0a0df2ad12963a6065c4bdb6cad4/src/Engine/tools/vector2D.h)

|单向 300 s|避碰人帧|两档直行同时失效|占比|其中当帧已有接触|
|---|---:|---:|---:|---:|
|Standard|566153|168633|29.79%|17194|
|Standard+2.0|524726|156211|29.77%|1642|
|Streams|577921|143451|24.82%|7812|
|Streams+2.0|555436|139706|25.15%|3984|

在这四场的 66,727,080 个候选上，移植实现的两个角度与直接包含 2019 原头文件所得结果逐一相等（NaN 按两边同为 NaN 判等）。探针运行的个体、帧、轨迹和事件日志与无探针版本逐字节一致。此前保存的实际四帧中，8.4 s、23.2 s 两个直行候选也在独立编译的完整 2019 GetCost 中输出 NaN。上述直行失效频率只统计候选不可比较，不能直接解释为同等比例的代理会因而更换最终选速。[全帧计数](angle_audit/summary.json) · [四帧原函数记录](../../route_audit/open_local/candidates.csv)

仅把浮点余弦夹到 [−1,1] 内，其余源码一致，完整单向两组用时差就由 −6.54、−3.78 变为 +2.82、+1.66 s。两组不同的运动结果来自本次模拟对直行候选数值失效的处理。即便原作者启用了同一代码，在不同编译器、采样向量、方向顺序或平台上也不保证相同的候选和轨迹。[夹紧实验和命令](angle_audit/summary.json)

## 原代码与场景配置的边界

- 2019 首碰遍历动圆盘列表，直接处理候选速度减邻居上帧速度。已相切时取零。分离但同速时，零相对速度进入二次方程退化支路，返回负零，本次原函数单测观察到满额 5 m 碰撞惩罚。位于前方 2 m 的静止邻居，使半速和全速分别在 3.0、1.5 s 首碰，对应自身行程均为 1.5 m。后期实现还处理墙段，并在评分时对距离作范围过滤。[原首碰实现](https://gitlab.inria.fr/OCSR/UMANS/-/blob/a4c3ec8cf11115865fbd46b65e3950856649a644/src/core/costFunction.cpp) · [解析夹具](angle_audit/native_fixtures.csv)
- 首发默认的规则采样先遍历速度，再从负端按序遍历角度。冻结采样以中央为先，交替取两侧。这里延续冻结顺序，仅移植角度函数。后期示例策略给 19 个方向、两档速度、5 m 邻域；未指定的碰撞行程上限默认 8 m。期刊附录 A.5 则给 15 个方向、两档、5 m 碰撞行程上限。半径查询也与期刊的可视、前方最近十人和接触者并集有别。本文的对照固定为期刊 15 个方向与 5 m 行程。上述差异使整套 UMANS 的配置不能直接代表期刊构建。[采样与参数溯源](../../independent_audit/open_sources.md)
- 2015 Streams 原始技术报告 §5 用 180° 半圆的面积占比计算密度，对最近五人按与自己实际速度夹角严格小于 90° 筛选。期刊后续简化了激励因子，去掉停留时间，内部动机取零。用实际速度重建 Streams 视野只让 +2.0 的短程时间差从 +2.31 变为 +1.98 s。这个变化不能解释观察到的时间效应翻转。[Streams 原始方法](https://ics-archive.science.uu.nl/research/techreps/repo/CS-2015/2015-005.pdf)

## 复算

在工作区根目录运行；复算命令和本次运行使用相同的源码变换、种子、完整场景与相对路径。

```powershell
python search90/local_motion/run.py --build
python search90/local_motion/run.py --names raw_angle --arms std std20 std05 std01s streams streams20 streams05 streams01s complete --scenes ut_one ut_two --ticks 3000
python search90/local_motion/run.py --names control --scenes ut_one ut_two --ticks 3000
python search90/local_motion/run.py --names ignore_zero --ticks 3000
python search90/local_motion/angle_audit.py
python search90/local_motion/effects.py
```
