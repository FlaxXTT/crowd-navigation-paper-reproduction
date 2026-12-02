# 盲实验运行入口

在项目根目录用 Python 生成场景、编译仿真器并汇总。已核验的环境为 Windows、Python 3.14.5、GCC 13.2（MinGW-w64），NumPy 2.4.6、pandas 3.0.3、SciPy 1.17.1、Matplotlib 3.10.9。用于中轴计算的 Boost 头文件及许可证在 `experiment/vendor/`。本机为 Intel Core i7-14650HX，16 个物理核心、24 个逻辑处理器。每个仿真实例使用一个工作线程。

```powershell
python experiment/scenes.py
python experiment/run.py --output runs/replay/raw --jobs 10
python experiment/summarize.py --input runs/replay/raw --output runs/replay
python experiment/verify.py --run runs/replay
python tools/freeze.py verify
```

前四条在独立目录重算，最后一条核验原始盲态交付。运行相同配置的运动结果可比较，墙钟计时会随硬件负载改变。若中断，重新执行同一运行命令会核对已完成目录中的输入和输出哈希，从缺少的条件继续。未完成的临时目录以随机后缀命名，汇总脚本按正式配置名读取。

单案例可用 `python experiment/run.py --scene circle --variant std --output runs/single/raw`。短时的集成诊断可另加 `--ticks 100`。完整登记见同目录 `design.md`，模块细节见 `planning.md`、`local.md` 和 `metrics.md`。原始日志含被删失个体、请求积压、逐帧诊断、到达时刻和接受的重规划事件。每个配置的 `run.json` 保存编译命令、输入与输出校验值。
