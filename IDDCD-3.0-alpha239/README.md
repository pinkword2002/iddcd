# IDDCD 3.0 · Alpha 228–239

**[简短研究记录](src/Alpha-239-notes.md)** · [数学模型与结构图](src/mechanisms239.md) · [十二阶段路线](src/road239.md) · [复现实验](src/README239.md) · [Alpha 240 交接](src/handoff240.md)

[研究包 ZIP](https://github.com/pinkword2002/iddcd/raw/refs/heads/research/iddcd-3.0-alpha239/downloads/IDDCD-3.0-Alpha-239-research.zip?download=1) · [模型源码 ZIP](https://github.com/pinkword2002/iddcd/raw/refs/heads/research/iddcd-3.0-alpha239/downloads/IDDCD-3.0-Alpha-239-model.zip?download=1) · [单文件程序](https://github.com/pinkword2002/iddcd/raw/refs/heads/research/iddcd-3.0-alpha239/downloads/IDDCD-3.0-Alpha-239.pyz?download=1) · [完整轨迹与还原方法](https://github.com/pinkword2002/iddcd/tree/research/iddcd-3.0-alpha239-data/downloads/IDDCD-3.0-Alpha-239-data)

## 运行一个例子

已在 Linux 和 CPython 3.12 下核对。公开包可离线运行，不需要模型权重或 API 密钥。单文件程序下载后直接运行。

~~~bash
python3 -BIS IDDCD-3.0-Alpha-239.pyz example
~~~

从仓库根目录运行下面的命令，可以检查研究文件并复现同一个合成世界。若下载的是研究包，请直接在解压后的 `IDDCD-3.0-Alpha-239-research` 目录运行后三行。

~~~bash
cd IDDCD-3.0-alpha239/src
sha256sum --quiet -c SHA256SUMS
python3 -BES iddcd239.py example
python3 -BES verify239.py --quick
~~~

快速核对使用已存的统计秩。屏幕上的 `gate False` 表示候选未通过研究门槛。校验成功表明复核结果与存档相符。

## 查阅源码和证据

|研究问题|入口|
|---|---|
|需要怎样驱动行为，经验什么时候影响决策？|[主体](src/mind239.py) · [运行内核](src/kernel239.py) · [命令入口](src/iddcd239.py) · [使用说明](src/MODEL239.md)|
|六项核心设计与六元交互如何保留？|[核心设计](src/definitions/IDDCD-core-designs.md) · [六元交互理论](src/definitions/IDDCD-six-way-interaction.md) · [对话与信任反转](src/social236.md)|
|预测更准能否改善行动？|[整机对照](src/comparison239.md) · [改道收益](src/windows239.md) · [独立压力审查](src/audit239/README.md) · [补充竞争](src/transport239_note.md)|
|结果能推广多远？|[外部任务](src/external237/README.md) · [公开行为资料一](src/human238/README.md) · [公开行为资料二](src/human238/echo238.md)|

主试六组共 832 个不同世界编号、2,016 个情境，实际执行 64,265,216 步。优效比较通过 12/22 项，主试保护通过 270/270 项。独立压力实验中有 8 项相对 `partial` 明确超限。Alpha 239 仍为研究候选。日常运行默认 `shadow`，示例使用 `adaptive239`。

## 选择复核范围

- [三个下载文件的 SHA-256](../downloads/IDDCD-3.0-Alpha-239.sha256) 可核对源码包、研究包与单文件程序。`src/` 与研究包解压内容一致。
- 研究包已有紧凑记录。完整重放还需[数据分支的 16 卷](https://github.com/pinkword2002/iddcd/tree/research/iddcd-3.0-alpha239-data/downloads/IDDCD-3.0-Alpha-239-data)，用 [join239.py](join239.py) 在本地校验并还原原始 ZIP。分卷包含六组模拟记录。
- 人类行为研究只附公开资料的派生数据。[Song 等](src/human238/sources238.md)和 [Feng 等](src/human238/echo238.md)的资料来源与许可分别见对应说明。整机主试未调用在线大模型。
