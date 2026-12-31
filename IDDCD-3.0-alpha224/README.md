# IDDCD 3.0 Alpha 224 · 结构贡献与行动收益

**[新窗口接续入口](handoff/START-HERE.md)** · [完整交接书](handoff/IDDCD-3.0-Handoff-Alpha-225.md) · [下载轻量交接包](https://github.com/pinkword2002/iddcd/raw/refs/heads/research/iddcd-3.0-alpha224/downloads/IDDCD-3.0-Alpha-225-handoff.zip?download=1)

个体发现补给站改变了用途。一个规则建议暂时忽略相似站点的旧记录，另一个规则要求保留。第一个规则能预测变化，它是否真的改变了路线？改了路线后，个体能否更快缓解最紧迫的需要？

[简短研究记录](src/Alpha-224-notes.md) · [三层模型图](src/model224.md) · [五权与数学模型](src/policy224.md) · [核心源码](src/mind224.py) · [命令行入口](src/iddcd224.py) · [完整复现指引](src/README224.md)

## 本次发现

在固定候选与投票概率的干预试验中，相比直接逆概率计分，授权减负估计的均方根误差在 12 步下降 30.53%，在 48 步下降 39.51%。短期非零的 96 项中，43 项到第 192 步时方向反转。

主比较在 96 个世界中配对。撤去示范后，任一需要缺口达到 0.75 的时间占比为 224 的 17.336% 和 223 的 17.408%。差值 −0.072 个百分点，校正后 95% 区间 [−0.491, +0.350]。整机优势未获确认，日常策略保持 `shadow`。本轮使用合成环境、内部世界模型和本地示范程序。未调用在线大模型，没有作真人心理或 AGI 能力验证。

| 要核对的内容 | 记录 |
|---|---|
| 原始定义 | [六项核心设计](src/definitions/IDDCD-core-designs.md) · [六元交互理论](src/definitions/IDDCD-six-way-interaction.md) |
| 机制如何演化 | [222 竞争规则内化](src/Alpha-222-notes.md) · [223 五权与信用](src/Alpha-223-notes.md) · [224 等价授权与延迟评价](src/Alpha-224-notes.md) |
| 主要证据 | [试验预案](src/plan224.md) · [76 项比较](src/comparison224.md) · [长期分叉](src/horizon224.md) · [紧迫保护、协同与负迁移](src/decisions224.md) |
| 独立核验 | [反向审查](src/audit224.md) · [竞争模型](src/rival224.md) · [物理账本](src/physics224.json) · [权限重建](src/ledger224.json) |

## 选择合适的下载内容

| 目的 | 文件与操作 |
|---|---|
| 切换到新窗口 | [交接包，约 11.3 MiB](https://github.com/pinkword2002/iddcd/raw/refs/heads/research/iddcd-3.0-alpha224/downloads/IDDCD-3.0-Alpha-225-handoff.zip?download=1) · [摘要](../downloads/IDDCD-3.0-Alpha-225-handoff.sha256)。上传这一个包即可。先读 `handoff/START-HERE.md`。包内是已完成的 224 和 225 建议方案。 |
| 阅读及修改模型 | [模型源码 ZIP](https://github.com/pinkword2002/iddcd/raw/refs/heads/research/iddcd-3.0-alpha224/downloads/IDDCD-3.0-Alpha-224-model.zip?download=1) · [使用说明](src/model-guide224.md)。解压进入源码目录。 |
| 只运行示例 | [单文件程序](https://github.com/pinkword2002/iddcd/raw/refs/heads/research/iddcd-3.0-alpha224/downloads/IDDCD-3.0-Alpha-224.pyz?download=1)。运行 `python3 -BES IDDCD-3.0-Alpha-224.pyz example`。 |
| 查看同史分支 | [离线回放 HTML](https://github.com/pinkword2002/iddcd/raw/refs/heads/research/iddcd-3.0-alpha224/downloads/IDDCD-3.0-Alpha-224-replay.html?download=1)。下载后用浏览器打开。 |
| 核对全部原始轨迹 | [下载研究分支](https://github.com/pinkword2002/iddcd/archive/refs/heads/research/iddcd-3.0-alpha224.zip) 包含历史版本。也可以仅取本目录，用下面的还原命令。 |

## 离线运行与还原

在本目录运行，使用 Linux、CPython 3.12 和标准库。轻量包也可执行以下三条命令，不必解压大型归档。

~~~sh
python3 -BES src/verify224.py --core
python3 -BES src/iddcd224.py example --json
python3 -BES src/verify224.py --tests
~~~

**完整研究数据**需要本目录中的 `data/` 和 `src/`。原始 `runs223.jsonl.gz` 与 `runs224.jsonl.gz` 分为 3 卷和 8 卷。以下命令校验每个分卷，补齐这两个文件，核对 921 项原始研究文件，并执行快速复核。已有文件若不一致，会停止并保留原文件。快速复核不重新运行所有控制器。

~~~sh
python3 -BES restore224.py
python3 -BES src/verify224.py --quick
~~~

若还要重建与原始发布包相同的 ZIP 并核对四项下载摘要，可在包含 `downloads/` 的研究分支内，从当前目录继续执行。

~~~sh
python3 -BES restore224.py --zip
(cd ../downloads && sha256sum -c IDDCD-3.0-Alpha-224-SHA256SUMS.txt)
~~~

[原包校验值](../downloads/IDDCD-3.0-Alpha-224-SHA256SUMS.txt) · [分卷校验值](data/PARTS.sha256) · [研究文件清单](src/SHA256SUMS224)。研究 ZIP 含 921 项文件、一份研究清单和一份顶部说明。ZIP 压缩字节在其他压缩库版本下可能不同。上述原包校验以 Linux CPython 3.12.14 的实测结果为准。

**交接包**由 `python3 -BES make_handoff.py` 生成，保留运行、测试及回放所需的五份压缩数据，省去其余 24 份。解压后在包内执行 `python3 -BES make_handoff.py --check`。本版记录在 `src/README224.md`。封存的 `src/README.md` 作为历史输入保留。
