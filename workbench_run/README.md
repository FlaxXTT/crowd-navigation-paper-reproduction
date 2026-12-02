# 工作台流程迁移与独立复跑

打开[单文件 HTML 图谱](../人群导航论文复现报告.html)。实验图 6–10 从本轮原始记录按原面板顺序重绘；表 1–3 以原列序重排全部 30 行；方法图 1–5 为独立原理重绘；表 4 是原文符号与实现的对应。三张诊断图、十个方法入口和代码片段均内嵌。完整原图可点击放大。
 
图版依据与脚本：[实验图重绘](matched/manifest.json)、[方法图与示意输入](method_plates/manifest.json)、[差异图及其原始数值](contrast/manifest.json)、[原列序组表](draw_tables.py)、[改版二审](visual_review/ruling.json)。在项目根目录运行 `python -B workbench_run/build_report.py` 会重新组表、嵌入图版并覆盖主 HTML。原始冻结记录不参与改写。

本机采用固定版本 [paper-reproduction-workbench](https://github.com/FlaxXTT/paper-reproduction-workbench/tree/0a662ebd37afb3817afee8f37c3f9f10e619e90d) 的流程。上游源快照、行号及本地改动见 [source.md](workflow/source.md)。本轮对既有冻结实现全新编译运行，既往的盲重建、解盲试验及本轮重执行分别标记。工作台桌面应用与托管的 GitHub Actions 未启动，本地实际执行了 CI 命令和浏览器核验。

**实验与验收**　[本轮独立执行协议](rerun/protocol.md)、[逐配置运行与哈希](rerun/evidence.json)、[新产物清单](rerun/new_freeze.json)、[硬条件](limits.json) 和 [CI 实测](ci_result.json)。从头再做一次使用 `python -B workbench_run/rerun/replay.py --trial your-new-run`，指定新的试验名。默认 CI 针对本轮报告所用输出。

**三道 CI 命令**　从项目根目录运行：

```powershell
python -B workbench_run/ci.py evidence
python -B workbench_run/ci.py science
python -B workbench_run/ci.py delivery
```

第一项核对固定输入、归档、配置与原始运动输出；第二项据两份逐人数据算 9 个预设方向检验，不通过时退出码为 1；第三项核验失败报告是否准确交付。最后一项通过不会更改第二项。仓库工作流定义见 [reproduction-report.yml](../.github/workflows/reproduction-report.yml)。

**复核与构建**　角色、模型选择和轮次见 [rounds.json](review/rounds.json)，主流程使用 [二审裁决](review/ruling.json) 与 [一次交付复核](review/release.json)。下列命令可在保留本次证据的工作区重建最终交付，构建需要 Jinja2、Pillow；浏览器检查使用 Playwright 和本机 Chromium 浏览器。

```powershell
python -B workbench_run/publish_audit.py
python -B workbench_run/build_report.py
python -B workbench_run/browser_check.py 人群导航论文复现报告.html
python -B workbench_run/ci.py delivery
```
