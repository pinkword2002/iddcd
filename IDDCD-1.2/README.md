# IDDCD 1.2｜内在驱动的动态认知发展模型

2026-12-19 · 独立研究候选版 · 简体中文

本版研究三个可分开检验的问题。个体是否愿意付出成本开始尝试？已经参加之后会选择哪项活动？有限的练习能否带来可迁移的新能力？第一和第三个问题有机制模拟，第二个问题有对外部人类数据的预测检验。人的主观体验、生本能、死本能、自我实现和自我超越均未得到整体实证验证。

**最快体验**　直接用浏览器打开 `IDDCD-1.2.html`。不需要联网或安装 Python。第一部分可模拟需要归零和激活测量有偏时的后果。第二部分默认个体在第 19 轮得到可报告的关系，第 24 轮通过内部复核，32 轮总计练习 19 次。切换“关闭报告”和“容量减至一项”有助于看清两者的区别。页面不包含真实参与者轨迹。

## 项目结论

- **启动**　真实需要的测量方式会改变结论。存在一个纯介导模型，与混合驱动逐次给出完全相同的预测。当前保留三条竞争路线，默认混合权重 0.5 是工程选值。
- **学习**　在一组有限的双线索任务上，20 次练习后，主动挑题和随机挑题通过封存测试的比例为 79.75% 和 70.70%。额外计算换来了 9.05 个百分点，同时增大误认随机规律的机会。
- **对外使用**　在另 5,120 条纯随机序列中，32 次内曾放行过规则的个体从 262 降到 23。若真实规则存在且反馈有 15% 噪声，同一时点的全对率也会从 69.28% 降至 35.35%。高代价应用可单独启用严格门槛。
- **预测**　分析 400 人 100,000 次自由选择。在 80 人留出组，动态模型的平均对数损失从进步基线的 0.130349 降到 0.129965。筛选偏好极端的记录后，差异区间跨过零。探索性复核中，灵活计次加结果不确定性的简化模型优于全套动态变量。
- **版本判断**　保留主动选题和独立证据检查。把多层意识、压抑存量、关系满足等保留为可替换假说。不能从模拟行为单独推断意识或内在发展动力。本目录独立保存 1.2，旧版本保留在仓库原有位置。

## 从哪里开始阅读

| 文件 | 用途 |
|---|---|
| [MODEL.md](docs/MODEL.md) | 理论与计算变量对应、逐轮更新、原理论中尚未落实的部分 |
| [RESEARCH.md](docs/RESEARCH.md) | 实验设计、完整结果解读、失效条件、参考文献 |
| [NEXT.md](docs/NEXT.md) | 针对启动假说的下一项可反驳研究设计 |
| [PROTOCOL.md](docs/PROTOCOL.md)、[AMENDMENT.md](docs/AMENDMENT.md) | 初始计划与验证集后的补充 |
| [REVISION.md](docs/REVISION.md)、[ROBUST.md](docs/ROBUST.md)、[IDENTIFICATION.md](docs/IDENTIFICATION.md) | 负对照、门槛修正、启动恢复实验的本地记录 |
| [VERIFICATION.txt](VERIFICATION.txt) | 运行环境、测试与复算核对 |
| `base11/` | 1.1 D 原包内容，保留其早期模型、报告、测试和计算基线 |
| `iddcd12/`、`tests/`、`results/` | 新版源码、单元测试、23 个结果文件 |

## 运行

建议使用 Python 3.11 或更高版本。复核环境为 Python 3.12.16、NumPy 2.3.5、SciPy 1.17.0，单线程 BLAS。在解压后的 IDDCD-1.2 目录下运行。Windows 可将 python3 改成 py。程序在运行主分析前会校验数据源。请保留 Python 的断言检查。

```bash
python3 -m pip install -r requirements.txt
python3 run.py
python3 run.py --seed 121935 --silent
python3 run.py --seed 121935 --slots 1
python3 run.py --direct 0 --policy random --response 0.25
python3 run.py forecast
python3 run.py test
python3 run.py verify --out results
```

默认演示显示意向、实际结果、压力存量、练习数和内部确认。`--direct` 取 0 表示经需要介导，取 1 表示直接探索。`--block` 关闭前意识编译，`--no-access` 关闭进入可察觉工作区，`--silent` 关闭报告，`--slots` 指每阶段容量，取 0 至 3。默认示例的内部规则在 128 道封存题上全对，但稳健证据只有约 21.74，低于 100，严格使用模式回退到简单策略，只答对一半。默认演示未在中途翻转环境，批量联合实验在第 16 轮后翻转回应概率。

**可单独运行的实验**

```bash
python3 run.py design --out recovery_run
python3 run.py sim --out simulation_run
python3 run.py report --out offline_page
```

其中 design 只运行启动恢复实验，sim 还会运行所有模拟。report 以包内已保存的结果重新生成离线页。测试 HTML 的可选命令是 `python3 check_ui.py`，需要 Playwright 和本地 Chromium，可通过 CHROMIUM_BIN 指定浏览器可执行文件。核心 Python 测试不依赖浏览器。

**复算外部研究**

数据来自 [Ten 等人的公开研究](https://doi.org/10.1038/s41467-021-26196-w) 和 [原始数据固定版本](https://github.com/flowersteam/Humans-monitor-LP/blob/6be80b8dc06041c6c064c60f9e159d44caa883c6/data/raw/raw_data.zip)。研究包不分发原始压缩档。fetch 是唯一需要联网的数据命令，下载至 private/raw_data.zip。若已下载过，可直接指定 --archive 文件位置。

```bash
python3 run.py fetch
python3 run.py all --out replication
python3 run.py verify --out replication
```

```bash
python3 run.py human --archive /path/to/raw_data.zip --out behavior_run
python3 run.py all --archive /path/to/raw_data.zip --out replication_2
python3 run.py verify --out replication_2
```

源归档 SHA-256 为 `ad104eabb98831ba695434a97b72fd4b300c928dbeb289641c9b8a2af01cb163`。只读取两张主表。个体编号仅用于组内聚合和切分。拟合与五折需要数分钟和足够内存。每条实验命令都应使用新的输出目录。verify 要求完整 all 结果，先从分组记录重算关键指标，再比较全部 23 个文件的 SHA-256。跨系统浮点舍入、求解器版本、换行符差异均可能导致散列不一致，应先比较指标。

**单步预测接口**

`python3 run.py forecast --history history.json --group 0` 接收 JSON 数组，每项为 [活动序号, 是否答对]，活动从 0 到 3，结果为 0 或 1。前 60 项须每种活动恰好 15 项，此后可提供 0 至 249 次已发生选择。0 表示原任务 IG 组，1 表示 EG 组。省略 history 时使用合成示例。输出 A1 至 A4 的下一次选择概率。推断只适用于同一任务，不适合个体评价或心理诊断。

`results/use_weights.json` 是用全部 400 人重拟合的探索性模型。`results/choice_weights.json` 记录留出检验时的训练权重。两份用途不同。新权重的命名槽位复用了旧设计矩阵，其含义由 slots 映射明确给出。

## 复查路径

- `dynamics.py`、`community.py`、`access.py`、`mechanisms.py` 负责心理状态、联动环境、信息通道与关系反例。
- `rules.py`、`study.py`、`guard.py`、`identify.py` 负责主动学习、迁移、分步证据控制和机制恢复。
- `state.py`、`empirical.py`、`switch.py`、`robustness.py`、`challenge.py`、`inference.py` 负责反馈、数据读取、拟合、竞争解释及单步预测。
- `SHA256SUMS` 为交付时全包文件清单，`result_hashes.json` 为实验输出基准。原始数据及临时文件不在发布包中。

## 自愿启动任务

独立打开 [IDDCD-Start.html](pilot/IDDCD-Start.html) 可以试跑最多 27 张卡片。它在显示信息价值和操作成本之前记录自评，把跳过、开始、放弃和结束分开。页面离线运行，导出与清除均由使用者决定。该原型尚无人类数据。记录规范和研究边界见 [NEXT.md](docs/NEXT.md)。

```bash
python3 run.py pilot --out card_demo
python3 run.py pilot --history card_exports --out card_local
```

第一条验证合成数据，第二条适用于本地试跑导出的文件夹。`pilot/example/summary.json` 为单独的合成软件检查，不计入主复算的 23 个结果文件。`python3 pilot/check_pilot.py` 可选检查浏览器端导出与读取的一致性。
