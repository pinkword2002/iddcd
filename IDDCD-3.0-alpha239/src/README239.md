# IDDCD 3.0 · Alpha 228–239 复现入口

[简短结论](Alpha-239-notes.md) · [交接](handoff240.md) · [十二阶段路线](road239.md) · [数学与结构图](mechanisms239.md) · [模型使用](MODEL239.md)

## 最短路径

在 Linux、CPython 3.12 的干净目录中操作。用到 Python 标准库、SQLite、进程池与文件锁。全部已存试验可以脱网核对。无需 API 密钥。模型主体为 [Individual239](mind239.py)，持久化内核为 [Kernel239](kernel239.py)，命令入口为 [iddcd239.py](iddcd239.py)。日常 demo 和 run 默认 shadow，研究示例用 adaptive239。

|手上的文件|可以做什么|
|---|---|
|单文件 `.pyz`|用 `python3 -BIS IDDCD-3.0-Alpha-239.pyz example` 运行固定开发例|
|模型源码包 `-model.zip`|解压后运行 `python3 -BES iddcd239.py example`，也可接入本地程序|
|研究包 `-research.zip`|含模型、实验、定义、方案、简短记录与紧凑数据。下列命令在解压后的研究目录执行|
|轨迹包 `-data.zip`|补充六组完整记录，供物理重放、独立审查和冷启动核对|

~~~bash
python3 -BES verify239.py --core
python3 -BES verify239.py --quick
python3 -BES case239.py --seed 33910000 --scene pair
~~~

第一条检查候选、九组实验和两项人类研究的输入。第二条核对归档、配对差值、均值、分位秩与门槛的关系，使用已保存的秩。第三条从出生开始重跑一个正式世界的全部策略，另外对该世界中候选历程的合格改道分别退回原规则一步，再自主运行 191 步。复算结果与紧凑记录匹配后才展示。未满 192 步的尾部单独计数。单个世界不能代表总体。其它编号范围见[整机方案](plan239.md)。

## 复核层次

- `python3 -BES verify239.py --tests` 执行单元与回归测试、[统计盲审合成检验](methods239.md)、[独立开发反例](review239/preflight.md)、[231 示范归纳](design231.md)、语言判读、两项人类数据分析、[实时接入回放](live234/notes.md)及外部任务开发用例。回放使用记录的回复。历史 Qwen 任务的 108 题与本轮 120 题不同。
- `python3 -BES verify239.py --stats --workers 2` 从研究包内的逐世界数据重新计算整机各族分位数、[一次改道](fork239_plan.md)和[对话](social236_plan.md)对照，并交叉检查[到站与重排](arrival239_plan.md)的实际记录。整机和对话分别用多项式乘积和独立整数递推两种途径核对。另按[书面校准口径](adjudication239.md)执行固定网格复算。此项可能耗时较长。
- 如需完整轨迹，在同一上级目录分别解压研究包、轨迹包。先在各自根目录执行 `sha256sum -c SHA256SUMS`。回到研究目录执行下面的命令，保留各包的原清单。也可直接在已有这些数据的完整项目目录执行后两条。

~~~bash
cp -n ../IDDCD-3.0-Alpha-239-data/*.jsonl.gz ./
cp -n ../IDDCD-3.0-Alpha-239-data/external237/actions.gz external237/
cp -n ../IDDCD-3.0-Alpha-239-data/audit239/panel.jsonl.gz audit239/
python3 -BES verify239.py --data --workers 2
python3 -BES verify239.py --cold --workers 2
~~~

另可在叠加轨迹包后执行 `python3 -BES weights236.py`，核对[对话实验](social236.md)中的反转前后权重及严重缺口时间相同、动作却不同的样本。此项是事后描述。

`--data` 核对已收行动、费用、物理后果、关键权限、预报、外部任务与独立压力实验，包含[未观察输入干预](audit239/direct.py)。[对话复核](cross236.py)还会从行动记录重建消息来源、比对反转前的轨迹，并用[故障测试](fault236.py)确认能检出六种人为改错。测试只改内存副本。`--cold` 从出生重跑预先指定的样本，并对[中断处两端的四个世界](resume236.py)做事后核对。校验成功只说明可复现，试验可以未达标。

## 整套重算

另选全新目录，仅解压研究包，不叠加轨迹包。保留已有方案、版本锁和汇总作参照。模拟需要数十个单核小时，可调整并发量。主组按情境写入 `.runtime`，用同一命令续跑。不同 Python、zlib、平台的字节或浮点差异可能触发严格比对，遇到差异请另存对照，不要覆盖基准。

~~~bash
python3 -BES bench239.py run --workers 4
python3 -BES bench239.py bundle
python3 -BES check239.py --workers 2
python3 -BES stats239.py compact
python3 -BES fork239.py run --workers 2
python3 -BES fork239.py read
python3 -BES arrival239.py run --source bundle --workers 2
python3 -BES arrival239.py cross
python3 -BES dialogue236.py study --workers 2
python3 -BES -m external237.run study
python3 -BES -m audit239.run --run
python3 -BES transport239.py run --workers 2
python3 -BES transport239.py verify --source bundle --workers 2
python3 -BES transport239.py score --workers 2
python3 -BES verify239.py --stats --workers 2
python3 -BES verify239.py --data --workers 2
python3 -BES verify239.py --cold --workers 2
~~~

- [补充竞争](transport239_plan.md)会在原定主试和长程中重跑压力审查表现突出的 partial。它是在看到压力结果之后选定的探索性对照，单列 30 项，原判据不变。
- [外部迁移](external237/README.md)和[压力审查](audit239/protocol.md)用独立方案、同一底层模拟器。模拟工单只借用真实单车数据的时间结构。不能据此声称在真实业务部署过。
- 人类资料只附复算所需的派生数据，未重发原始个人记录。原始公开数据的链接、许可、去重和重新提取见 [Song 等](human238/sources238.md)及 [Feng 等](human238/echo238.md)。它们检验局部行为假设。
- 本包不含模型权重，也不会在试验中联网。外接语言处理只在专项中测试。研究代码与记录包含旧版依赖及定义，历史文档中的其它旧版材料需从原工程查阅。归档散列可发现文件变化，不能提供第三方时间戳或证明独立复现。
