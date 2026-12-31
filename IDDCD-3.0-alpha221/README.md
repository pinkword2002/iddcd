# IDDCD 3.0 Alpha 221

研究一个会变化的补给环境。个体根据五项需要的缺口自主选择行动。发现一个站的补给用途改变后，它要判断变化的范围与剩余时间，决定能否沿用其他站的旧经验，或是否值得先去核验。

**[下载模型源码 ZIP](https://github.com/pinkword2002/iddcd/raw/refs/heads/research/iddcd-3.0-alpha221/downloads/IDDCD-3.0-Alpha-221-model.zip?download=1)** · [下载单文件运行包](https://github.com/pinkword2002/iddcd/raw/refs/heads/research/iddcd-3.0-alpha221/downloads/IDDCD-3.0-Alpha-221.pyz?download=1) · [下载整个研究分支](https://github.com/pinkword2002/iddcd/archive/refs/heads/research/iddcd-3.0-alpha221.zip) · [两个运行包的 SHA-256](../downloads/IDDCD-3.0-Alpha-221.sha256)

## 先试运行

只需要可编辑的模型时，下载约 1.6 MB 的模型源码 ZIP，解压后在含 `example221.py` 的目录中执行 `python3 -B example221.py`。原生模式使用标准库和包内源码，无需联网或密钥。以下命令使用 Linux 和 CPython 3.12 验证。

已经下载整个分支时，进入 `IDDCD-3.0-alpha221` 目录。运行演示、核对留存结果、执行自动化测试。

~~~sh
python3 -B src/example221.py
python3 -B src/verify221.py --quick
python3 -B src/verify221.py --tests
~~~

[示例入口](src/example221.py) · [运行内核](src/kernel221.py) · [决策与经验修正](src/mind221.py) · [变化范围与时长](src/belief221.py) · [模拟环境](src/world221.py) · [命令与复核步骤](src/README221.md)

命令行与 `Live221` 保持默认 `shadow`。示例用 `adaptive221`。`src/README.md` 为旧版校验保留，本版使用 [src/README221.md](src/README221.md)。

## 研究结果

4.32 亿步主试验包含 37,152 条策略轨迹，统计单位为环境种子。下表给出任一需要缺口达到 0.75 的时间占比，越低越好。

| 环境 | Alpha 221 | Alpha 220 | 简单警示 |
|---|---:|---:|---:|
| 八种换位情境 | 5.85% | 7.96% | 6.45% |
| 五种旧环境 | 22.77% | 22.63% | 23.42% |
| 三种长程环境 | 3.91% | 5.46% | 4.23% |

主试验有 425/431 项判据达标，包含容限和严格改善两类。事后按换位范围合并，八站同时换位贡献了约 99% 的高危步数净减少量。两站换位时，221 的高危时间反而增加。多组关系同时变化的独立审查中，风险判据通过 25/60 项，12 组重开保护比较均未同时满足三项要求。保留研究候选。模拟结果不能用于判断真人心理状态、意识体验或是否达到通用人工智能。

[简短研究记录](src/Alpha-221-notes.md) · [完整对照表](src/tables221.md) · [独立反向审查](src/audit221.md) · [竞争模型](src/rival221.md) · [独立统计复算](src/independent_stats221.md) · [机器可读结果](src/results221.json)

[六项核心设计](src/definitions/IDDCD-core-designs.md) · [六元交互理论](src/definitions/IDDCD-six-way-interaction.md) · [三层结构与公式](src/model221.md) · [Mermaid 源文件](src/runtime221.mmd)

![Alpha 221 实测功能、单独联调的组件与未启用的接口](src/runtime221.png)

## 离线还原完整研究工程

`src/` 是通过校验的回放版，含全部代码、逐种子统计、研究记录和辅助实验。三份主试验逐步行动档案另存入 `data/` 的 28 个二进制分卷。它们按原始字节切分，无需 Git LFS。下载整个研究分支并解压，保留目录结构。在本说明所在目录选择下列命令之一。

~~~sh
python3 -B restore221.py --out ../reconstructed
python3 -B restore221.py --out ../reconstructed --zip
~~~

第一条生成 `../reconstructed/IDDCD-3.0-Alpha-221/`。第二条生成约 300 MB 的原始研究 ZIP。脚本校验每个分卷、完整清单及 638 份原始文件，拒绝覆盖已有目标。生成 ZIP 时建议留出 1.5 GB 临时空间。原始 ZIP 的 SHA-256 为 `951c3cd84a1fb1aa847500ec68875ff61488a2b22809aec2a6b54c0bd6061f83`。不同压缩库产生的 ZIP 字节可能不同，文件内容以 [原版清单](data/SHA256SUMS221) 为准。

需要从头核对全部主试验行动时，在已还原的完整工程目录运行 `python3 -B verify221.py --physical --jobs 4`。这一步耗时较长。只查看结论或运行演示无需复算全部行动。

[还原脚本](restore221.py) · [分卷校验表](data/PARTS.sha256) · [正式试验预案](src/plan221.md) · [回放版校验表](src/SHA256SUMS221)
