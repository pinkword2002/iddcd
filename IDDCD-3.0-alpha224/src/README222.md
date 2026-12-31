# IDDCD 3.0 Alpha 222

[简短研究记录](Alpha-222-notes.md) · [模型与结构图](model222.md) · [运行示例](model-guide222.md) · [主实验预案](plan222.md)

本目录基于 Alpha 221 的 `9e2e400`。旧版文件按原始摘要校验。请以本页为新入口，`README.md` 属于历史封存输入。研究包包含 222 的完整实验和动作记录，以及复现所需的旧代码、定义和指定数据。旧版本其他实验的大型轨迹需在相应版本中查看。

## 先看模型

在本目录使用 Linux 和 CPython 3.12。原生路径只需 Python 标准库和 SQLite。无需联网、账号或下载模型。`example222.py` 使用事先分配的第一个配对世界，不挑最优案例。

~~~sh
python3 -B example222.py
python3 -B example222.py --graph
python3 -B run222.py demo --mode adaptive222 --scene wide48 --seed 32200076 --until 1200
~~~

`example222.py --export 新文件.json` 导出撤源时的表达式。`--import 文件.json` 将它交给新的无教师主体，重新取得信用。若拿到的是单文件版本，在文件所在目录执行 `python3 IDDCD-3.0-Alpha-222.pyz example`。

## 复核保存的结果

~~~sh
python3 -B verify222.py --quick
python3 -B verify222.py --tests
python3 -B verify222.py --stats
python3 -B verify222.py --physical --workers 3
python3 -B mechanism222.py --workers 3
python3 -B node222.py --workers 3
~~~

- `--quick` 校验受试者、预案、文件摘要、动作档案和汇总之间的对应关系。`--tests` 运行本版单元与集成测试。`--stats` 复算理论反例、规则识别和主统计，另用整数步数核对严格不等号，并对移植组复算完整重抽分布与逐一剔除世界的敏感性。
- `--physical` 逐步复算主试验的物理结果、暂停记录的时间与分类、行动和核验费用，按预案复跑各组首个世界。也核对独立审查、外部竞争者和三项整机补充试验。检查暂停记录合规与重新运行产生它的策略是两项工作。
- `mechanism222.py` 复跑每条完整候选轨迹及真示范移植轨迹，逐站核对暂停集合，检查投票摘要、三层六通路和六元记录。在首次行动或词元代价分叉前复制同一主体，只对一次决策关闭外源衍生投票。副本不结算。该项为主预案后的机制归因补充。
- `node222.py` 在复杂关系和移植组的首次行动分叉点，依次去掉一个外源节点，或只保留该外源节点。每次都保留亲验节点和完整历史。详见[节点实验](node222.md)。
- `verify222.py --all` 包括上述复核。若要原样重算 2,576 条主试验轨迹中的每个对照，再运行 `python3 -B check222.py --policy all --workers 3`。实测 CPU 时间受硬件和并发影响，`cost222.py` 核对归档的测量和中位数，`--run --out 新文件.json` 在本机重测。

## 独立目录重跑

下例写入新目录。主实验按世界和情境分块保存，重发相同命令可恢复。每个附加实验使用自己封存的种子和程序。整套运行涉及上千万步，快速查阅无需重跑全量。

~~~sh
mkdir -p .runtime/repeat222
python3 -B bench222.py run --workers 3 --folder .runtime/repeat222/parts --out .runtime/repeat222/runs222.jsonl.gz
python3 -B stats222.py --data .runtime/repeat222/runs222.jsonl.gz
python3 -B check222.py --data .runtime/repeat222/runs222.jsonl.gz --workers 3
python3 -B audit222.py --run --root .runtime/repeat222 --workers 3
python3 -B audit_check222.py --root .runtime/repeat222
python3 -B rival_study222.py --out .runtime/repeat222
python3 -B guard_study222.py run --workers 3 --root .runtime/repeat222
python3 -B lineage222.py run --workers 3 --out .runtime/repeat222
python3 -B matched222.py run --workers 3 --out .runtime/repeat222
~~~

## 查找证据

| 问题 | 脚本与记录 |
|---|---|
| 竞争机制怎样进入个体 | [行动循环](mind222.py) · [心理结构网络](network222.py) · [持久化](kernel222.py) |
| 为什么示范吻合仍会造成损失 | [有限反例](theory222.md) · [精确穷举](theory222.py) |
| 何时能重建简单规律 | [识别及反转](ident222.md) · [双条件提案](joint222.md) |
| 外部模型本身的强弱 | [单独对照](rival222.md) · [独立实现](rival222.py) |
| 撤源后是否降低缺口 | [主试验](bench222.py) · [统计](results222.json) · [精确复核](integer222.json) |
| 站点判断有没有改变实际行动 | [同史干预](mechanism222.py) · [分叉统计](mechanism222.json) |
| 新组合、晚期撤票与失效边界 | [独立审查](audit222.md) · [独立重放](audit_check222.py) · [特征混叠](audit_alias222.py) |
| 移植优势对世界选择、规则数和考察时间是否敏感 | [逐一剔除](transfer_audit222.md) · [等量移植与新样本重复](matched222.md) · [脚本](matched222.py) |
| 如何处理重复证据和外源分支 | [共同回执](guard222.md) · [只允许本地分化后投票](lineage222.md) |

当前正式候选是 `adaptive222`。命令行与实况端点的默认模式保留 `shadow`。`guard222.py`、`joint222.py`、`lineage222.py` 仅供探索性研究。三项整机补充中，限制重复证据和限制子规则投票各有单独的研究实现。等量移植复用主版本，采用新世界。不同保护程序与主版本没有混用。所有实验使用模拟或构造样本。研究记录不将统计单位换算为人数。
