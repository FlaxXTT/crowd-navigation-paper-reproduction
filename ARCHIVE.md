# 完整实验归档

公开归档保留复现实验和研究记录。论文 PDF 请从[期刊 DOI](https://doi.org/10.1016/j.cag.2020.04.003)获取。如需运行依赖原文文件的复算程序，将合法取得的对应版本放到恢复目录并命名为 `paper.pdf`。冻结清单仍保留原输入的 SHA-256，用于核对版本。

[Release reproduction-v1](https://github.com/FlaxXTT/crowd-navigation-paper-reproduction/releases/tag/reproduction-v1) 含原始工作区的全部论文复现目录。每次优化的源码、配置、输出、负面实验、二审、图表、输入资料、冻结包、可执行文件和历史 HTML 都可以还原。仓库主分支提供较轻的浏览版本。

在同一个目录下载所有 `reproduction-*.zip`、`archives.json` 和 `files.csv`。ZIP 可分别查看，恢复脚本会在解压前检查全部分卷的 SHA-256，并在写出时逐文件检查路径、大小和 SHA-256。

```powershell
gh release download reproduction-v1 --repo FlaxXTT/crowd-navigation-paper-reproduction --dir ./assets
python -B restore_archive.py ./assets ./restored
```

在恢复出的目录中，按 [复算入口](search90/README.md) 核对冻结与评分，并生成完整的交互报告。HTML 在本地浏览器中打开可放大图像。归档内第三方源代码和论文图表沿用其原署名及许可。
