# 单因素视向试验

运行脚本只从本目录的 `snapshot/` 构建修订臂。封存臂从工作区的 `experiment/` 构建，编译前逐项核对冻结校验清单。注册时的协议副本为 `protocol_heading.md`。两个二进制文件均沿用原印刷速度项。复算入口为

```powershell
python -B optimization_review/bench/run.py --jobs 12
python -B optimization_review/bench/analyze.py
```

第一次调用构建程序、运行视向夹具、生成三个保留请求流，运行首次种子修订版全部 37 格、首次种子封存版单向 Standard 重放，以及三个保留种子的 54 格。同一输出目录重跑会校验现有正式结果并补齐缺项。全新实跑可将本目录的两个 Python 文件、`snapshot/`、`protocol_heading.md` 和 `heading_checks.cpp` 复制到 `optimization_review/` 下的另一空子目录，再运行该子目录脚本。Win64 依赖与项目的实验入口一致。归档的实际输入、输出和构建命令分别在 `inputs/`、`raw/` 和 `provenance.json`。

第二次调用校验所有输入、源码和输出记录，通过盲态汇总函数重建首次种子的三表、84 项个体层面检验、Circle 和 Demo 面板。每个 UTurn 配置使用入场时刻大于 50 s、到达时刻小于 300 s 的普通到达者。七个时间效应等于增强版本均时减去对应基线均时。取论文表一同口径效应作参考，按七项等权计算种子内绝对误差均值；保留种子总分对 21 个种子–配置对等权。

| 文件 | 内容 |
|---|---|
| `summary.json` | 重放核验、逐种子方向/误差、首次种子三表摘要及导出校验值 |
| `heading_checks.json` | 对本目录快照的反向、零向量、接触独立性与真实感知视场夹具结果 |
| `tables/time_effects.csv` | 七个效应逐种子、逐臂对论文的方向与绝对误差 |
| `tables/heldout_by_variant.csv` | 每个增强版本在三个保留种子的平均效应 |
| `tables/original_seed_three_tables_both.csv` | 三场景 × 十配置 × 双臂的个体层面统计 |
| `tables/circle_both.csv`、`tables/demo_both.csv` | 面板级到达数、到达时刻及主角改路事件计数 |
