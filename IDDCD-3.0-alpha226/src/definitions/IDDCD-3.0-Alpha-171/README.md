# IDDCD 3.0 Alpha 171

[简短结论](Alpha-171-notes.md) · [行动对照和方向辨识](explore.html) · [逐项结果](evidence171.md) · [公开规划记录](human-plan171.md) · [识别边界与算法](model171.md) · [六项保留设计](IDDCD-core-designs.md) · [六元交互](IDDCD-six-way-interaction.md)

本轮检验能否分开判断读数方向、动作作用和效用的变化。实验原型保持 170 旧内核。新模型作为可选提案。对旧版的默认替换要看[既定门槛](protocol171.md)。六元角色由任务设计者提供有限来源证据，脚本不测量人的意识。

## 证据范围

[三层意识与校准位置图](levels171.png)的 Mermaid 源码保留在 [模型说明](model171.md)。直接打开 PNG 或离线交互页即可查看，无需安装绘图工具。

|要核查的问题|资料和方法|
|---|---|
|何时可能找出反转来源|[精确反例与模型](model171.md)和[三次以内的停止规则](threshold171.md)|
|修复方向后能否做得更好|[主研究](protocol171.md)及[同世界的成本重放](fees-plan171.md)|
|已运行的智能体如何处理变化|[跨版本回执](warm-plan171.md)和[固定风险额度的筛选](permit-plan171.md)|
|何时会漏报或误改|[异常信号](triage-plan171.md)、[来源错配](source-plan171.md)和[旧题重放](replay-plan171.md)|
|六元换位后，能否还原有来源的指代|[六元位置](role-plan171.md)及[未施测的人工题](field-plan171.md)|
|其他数据是否也能校准|[问卷与数字](external-plan171.md)中的人工重编码|
|人们何时继续查询|[公开规划实验](human-plan171.md)、[时钟异常](human-correction171.md)和[同人匹配](matched-plan171.md)|

主研究含 96 个新世界。连续运行 64、六元位置 64、旧题新增 96、来源错配 96、异常提示 96、改选筛选 64 个，共 576 个不同编号的新世界。各组都来自同一模拟器系列，分别作答。成本重放复用主世界，旧题还复用了 48 个历史世界。重复执行不增加样本量。

## 运行

使用 CPython 3.12 标准库。单文件可复制到独立目录执行。完整 ZIP 可直接作为 Python 程序运行，也可先解压。均无需网络、密钥或额外模块。演示只输出到终端。以下示例假定当前目录含两个交付文件。

```bash
python3 IDDCD-3.0-Alpha-171.py
python3 IDDCD-3.0-Alpha-171.py proof
python3 IDDCD-3.0-Alpha-171.py agent --scene partial --mode recover --slots 96
python3 IDDCD-3.0-Alpha-171.py continuous --scene paired --slots 64
python3 IDDCD-3.0-Alpha-171.py roles --seed 17105001
python3 IDDCD-3.0-Alpha-171.py replay --seed 17107001
python3 IDDCD-3.0-Alpha-171.py alpha170 demo
```

`demo` 用 24 次机会快速演示。`agent` 给出所选动作、每一次使用的机会、待回执、五项缺口及通路计数。`continuous` 在运行 56 次行动之后才更换世界和模型。`--scene` 支持如下主条件。另有 `block`、`polarity_reward`、`placebo`、`decoy`、`noise`、`unseen` 供自行探查，不计入主结果。

|参数|模拟条件|
|---|---|
|stable|不改变|
|partial / polarity|仅半数读数或全部读数反向|
|motor|三个目标组的操作方向反转|
|paired|随机半数读数和操作方向均反转|
|reward / combined|效用变化，或同时半数读数反向|
|masked|操作和同一批完整组的读数同时反转|

研究脚本的 `demo`、`agent` 和 `review` 默认演示受检候选 `recover`。本轮建议保留旧版控制，复现时使用 `agent --mode carry`。`fresh` 用近期资料重训，`passive` 利用位移推断方向，`unaligned` 在原始读数上加入事后状态模型。`whole` 和 `correct` 仅修正输入。`--budget 0` 禁止取参照。`--mismatch` 故意配错对象，演示风险。[完整方法表](protocol171.md)

## 用匿名记录复核

```bash
python3 IDDCD-3.0-Alpha-171.py sample --seed 319 --scene paired > session.json
python3 IDDCD-3.0-Alpha-171.py review < session.json
python3 IDDCD-3.0-Alpha-171.py review --budget 0 < session.json
python3 IDDCD-3.0-Alpha-171.py review --source-audit < session.json
```

每条记录只含同宽的 `x`、`after`、操作 `action` 和所选操作的 `result`。读数是整数 −1、0、1，0 为缺测。操作是 0—8，0 为重试。各窗口宽度相同，至少 2、至多 64。分配须独立且均匀随机，脚本只能核对表面支持，不能验证实际随机化。将自由选择日志直接当成随机试验可能导致错误归因。

|输入|含义|
|---|---|
|old_pairs|旧版无成败的配对观察，result 缺省或 null|
|old_labeled|另一个旧窗口的有标签配对观察，result 是 0 或 1|
|motif|来自独立来源的三项迁移参数 params 和正整数来源记录数 sources。参见 base170.py 中 Motif140.acquire|
|recent|当前窗口的有标签配对观察，每一操作至少 8 条。各个窗口总长均至少 32 条|
|references|可选，最多三对 [旧读数, 新读数]，每对必须来自同一、保持原状的对象|
|queries|可选，需要评估的操作前向量|

`review` 不接收隐藏状态、未选动作结果、场景名或变更时点。输出的 `repairs` 和 `unknown` 是从零开始的通道号。组编号另列于 `groups`，不表示心理角色。`findings.movement` 只包含校正后仍反向的作用组。`response_flags` 是关联筛查。`--source-audit` 另用三对已归档读数检验一致性，费用独立标记，不自动改变本次策略。`suggestions` 是候选估计，未通过行动控制。

也可以从应用中直接调用单文件。以下示例读取上一步生成的匿名会话。

```python
import json
import runpy

iddcd = runpy.run_path("IDDCD-3.0-Alpha-171.py")
with open("session.json", encoding="utf-8") as file:
    data = json.load(file)
report = iddcd["fit171"](data, mode="recover", budget=3)
print(report["repairs"], report["unknown"])

review, refs, queries = iddcd["parse171"](data)
read_pair = iddcd["ReferenceSource171"](refs)
actor = iddcd["Agent171"].prepare(71, review, "recover", read_pair, len(refs))
print(read_pair.paid, actor.encode(queries[0]))
```

接入两键运行时，展示端用 `actor.encode` 生成摘要所需读数，`actor.step(notice, pre)` 的 `pre` 仍传原读数。输入的一致性由旧控制器检查。需要跨窗口保留经验时，使用 `Continuous171`，只在两键均已完成时调用 `update_window`。见 `loop171.py` 与 `continuity171.py`。

## 独立人工任务

```bash
python3 IDDCD-3.0-Alpha-171.py field --form six --number 1
python3 IDDCD-3.0-Alpha-171.py field --form list --number 1 --show
python3 IDDCD-3.0-Alpha-171.py value
```

[前瞻方案与计分](field-plan171.md)仅供后续审查。`score` 需要真正独立获得或自行构造的格式正确的 48 题答案。本包没有收集答卷。

## 复算与查验

在[方向反例的扩展](threshold171.md)中，`threshold` 按剩余机会、单次可靠性、共同来源错误率和还原题比例比较是否值得复测。输出精确分数。这个命令仅在完整包和独立补充脚本中提供，结果不改变控制器。

```bash
python3 IDDCD-3.0-Alpha-171.zip threshold --horizon 96 --reliability 0.85 --shared 0.20 --share 0.10
python3 IDDCD-3.0-Alpha-171.zip results
python3 IDDCD-3.0-Alpha-171.zip verify
python3 IDDCD-3.0-Alpha-171.zip audit
python3 IDDCD-3.0-Alpha-171.zip tests
python3 IDDCD-3.0-Alpha-171.zip export my-copy.py
python3 IDDCD-3.0-Alpha-171.zip rerun formal --seed 17101001
python3 IDDCD-3.0-Alpha-171.zip rerun fees --seed 17101001
python3 IDDCD-3.0-Alpha-171.zip rerun warm --seed 17103001
python3 IDDCD-3.0-Alpha-171.zip rerun roles --seed 17105001
python3 IDDCD-3.0-Alpha-171.zip rerun replay --seed 17107001
python3 IDDCD-3.0-Alpha-171.zip rerun pairing --seed 17109001
python3 IDDCD-3.0-Alpha-171.zip rerun triage --seed 17111001
python3 IDDCD-3.0-Alpha-171.zip rerun permit --seed 17113001
```

- `verify` 校验 SHA-256、各轮方案和代码、合并脚本及逐行指标，从归档记录复算模拟结果、外部计分和表格。公开的人类规划任务只保存群体汇总，离线核对样本数、胜负、判据与表格。个人配对和整人区间的重算另需原始资料。`verify --quick` 略过指标复算。校验值用于识别内容差异，不能证明第三方见证的时间顺序。
- `audit` 用[另一份算法实现](audit171.py)重算主实验六项对照、两批胜负和全部区间。也可解压后只保留 `audit171.py`、`formal.jsonl.gz` 和 `results171.json`，直接运行 `python3 audit171.py`。它仅读取评价记录，不能替代独立实验室重做数据生成与测量。
- `human.jsonl.gz` 每个实验一条汇总。按[人类规划资料说明](human-plan171.md)取得六个公开源文件，使用 `python3 IDDCD-3.0-Alpha-171.zip rerun human --data 上级资料目录`。该命令包括[时间校验修正](human-correction171.md)及[补充的匹配分析](matched-plan171.md)。单独执行 `human171.py` 只含原比较与时间检查。
- `rerun` 从随机种子重新生成世界、更新模型和执行动作，再与包内逐字节核对。去掉 `--seed` 并指定 `--out 新目录 --jobs 4` 可重跑该组全部世界。请用独立空目录。中断后复用同一目录会继续缺失的记录。全量运行计算量大，推荐先查单世界。建议使用相同的 CPython 3.12.14 与 Linux 环境复算，其他平台的数学库末位数值可能不同。
- 每组 `.jsonl.gz` 是每世界一行。`formal` 含主试验，`fees` 在相同世界重放复测费用，`warm` 含已运行智能体，`permit` 含[改选请求的优先级](permit-plan171.md)，`roles` 含六元位置与换号，`pairing` 含错配对象，`triage` 含独立的关联提示复核，`replay` 含原题的旧样本和新样本。`previous171` 是原始 170 校准记录。`external` 仅含两组外部资料的匿名汇总。`results171.json` 包含统计结果，`replication171.json` 记录复跑清单。复跑相同世界不增加样本量。
- [外部数据说明](external-plan171.md)列有来源。下列链接已固定到与本次输入文件内容相同的 Git 提交。将 [bfi.csv](https://github.com/vincentarelbundock/Rdatasets/blob/1dcc2bf5f955cc1224a3e1307256e1fe86b68dae/csv/psych/bfi.csv) 和 scikit-learn 1.8.0 的 [digits.csv.gz](https://github.com/scikit-learn/scikit-learn/blob/646da0f072a8afef6a980aa427a710311e67eb9d/sklearn/datasets/data/digits.csv.gz) 两个原始文件放到一个资料目录，然后执行 `python3 IDDCD-3.0-Alpha-171.zip rerun external --data 资料目录`。`outside171.py` 先核对问卷原始字节和解压后数字表的指纹。[计分键出处](https://github.com/cran/psychTools/blob/7dc591f8ac11c0ef1764cf853f3065aa60653d09/man/bfi.Rd)供单独检查。未随包分发个体记录。
- 解压后，`python3 assemble171.py > ../copy171.py` 可重建单文件，`python3 parity171.py` 逐项比较模块化接口和独立脚本。`study171.py`、`results171.py` 和 `archive171.py` 负责执行、计分与一致性检查。`release171.py` 只用于本地收集与打包。
