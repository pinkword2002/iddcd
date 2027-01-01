# 计算核验与复算指南

[研究摘要](../README.md)　·　[统计与证据边界](methods.md)　·　[逐文件核验](../ledger/reproduction.json)　·　[命令入口](../run.py)

## 一　换一批训练者，是否改变判断

**暂未见可靠的额外预测收益。** E8 重新抽取整个人并重新拟合。在四个直接预测问题上，训练样本与评价样本同时变化时，增益的 95% 分位区间均跨过零。保留正向点估计，也保留不能排除的负值。单次预测损失用自然对数，基准减扩展，正值表示扩展有利。

| 端点 | 评价人数 | 原估计，纳特 | 只重抽测试者 | 同时重抽、重拟合 |
|---|---:|---:|---|---|
| E1a 四项活动选择 | 80 | +0.000315 | [−0.000068, 0.000691] | [−0.000362, 0.000711] |
| E1c 走神报告 | 33 | +0.002036 | [−0.007759, 0.012240] | [−0.020206, 0.010585] |
| E2c 两臂选择迁移 | 95 | +0.000496 | [−0.000349, 0.001393] | [−0.000552, 0.001470] |
| E6b 自由切换 | 100 | +0.000259 | [−0.000297, 0.000791] | [−0.000869, 0.001011] |

[E8 原方案](../protocols/uncertainty-lock.md)在看过首轮结果后确定。每项抽 1,024 份，原有训练和评价划分保持不变。只重抽测试者的区间与原 10,000 次抽样可能略有差异。E1a 按指令和样本用途分层。E1c 使同一个人的两次访问始终使用相同权重，每折在其他人的首次访问上训练，在该折的第二次访问上检验。其他两项把不同实验的个体视为独立，原资料不能全面核准跨实验重合。

| 端点 | 只变训练样本的区间 | 联合重抽均值减原始重拟合值 | 前 512 次联合区间 | 后 512 次联合区间 |
|---|---|---:|---|---|
| E1a | [−0.000092, 0.000443] | −0.000120 | [−0.000350, 0.000726] | [−0.000373, 0.000700] |
| E1c | [−0.014935, 0.005747] | −0.005424 | [−0.020176, 0.011620] | [−0.019999, 0.009536] |
| E2c | [−0.000063, 0.000862] | −0.000062 | [−0.000535, 0.001437] | [−0.000559, 0.001511] |
| E6b | [−0.000581, 0.000703] | −0.000102 | [−0.000862, 0.000987] | [−0.000872, 0.001015] |

走神报告最受训练样本影响，其联合重抽均值约为 −0.00339。重抽中有参与者被重复使用，不能将重抽均值直接当作校正后的新主估计。数值优化最大梯度绝对值小于 $3×10^{-9}$，无回退。全样本重拟合与初始差值的最大差约为 $6.62×10^{-8}$ 纳特。核对了按人加权拟合与显式复制样本的一致性。[完整结果](../results/E8.json) · [算法](../empirical/refit.py) · [权重核算](../tests/test_refit.py)

原始 13 项比较的任务介绍、资料许可和计分条件分别见[早期十项](external.md)与[补充三项](followup.md)。[来源表](../ledger/sources.json)有 19 个端点与文件的对应关系、18 份不同的源文件。E1c 和 E6a 使用同一份 ALBA 资料。E7 继续分析其中的时序。没有将参与者人数相加当成独立样本。

## 二　交付前做了哪些核对

| 范围 | 结果与解释 |
|---|---|
| 历史材料 | Alpha 1、3、4、5 的 447 项回归通过。Alpha 50、65–72 全量脚本重放。1.2 的 33 加 9 个损失值与存档一致 |
| 当前程序 | 20 项 Node 内核检查与 83 项 Python 检查。涉及延迟回执、未来信息、参数恢复、通路等效、区间端点、合成计分、漏答与文件清单。其中包括从逐世界记录核对[主要数字及表格](../tests/test_claims.py) |
| 从压缩副本复跑 | 181 份离线计算输出、22 份公开资料汇总，共 203 份。每份逐字节比对，详见[逐文件记录](../ledger/reproduction.json) |
| 由明细重算 | 167 份文件与发布数值匹配。该数包含复制的输入明细和原汇总，不能说成 167 次独立复现 |
| 浏览器界面 | [研究页](../results/view-ui.json)按 320、375、780、1344 像素宽度试用，包含 29 个时隙、九宫格、回执切换、换题、竞争与收费的四格对照、符号流、两张 Mermaid 图、检索与导出。[演示页](../results/lab-ui.json)按两种宽度检查完整和提前结束的会话，再用 Python 复核导出。无自动网络请求 |
| 结果目录中另外 3 份文件 | 两项界面测试的汇总和一次[实机计时](../results/profile.json)，合计 3 份。计时依硬件和负载变化 |

复算使用从压缩包解压的工作副本。先分批复核各组输出，又从包含全部数值实验的副本以 `all --jobs 3` 连续重做 181 份离线输出。公开资料使用另一份副本重算，已逐字节核对分析源程序和原料清单相同。修订 `recount` 入口后，在新副本按明细复核 167 份文件。[逐文件记录](../ledger/reproduction.json)列出每次入口、环境、参照输出与复算输出的校验值。本次换语言、换算法或换种子只能做内部核对。尚无外部团队的新样本复现。

## 三　零下载核对与安装

解压后进入 `IDDCD-3.0-Alpha-73-126`。在用 UTF-8 的终端运行。文件检查只用 Python 标准库。不要用 `python -O`，仿真使用数值断言。不要改写 `results` 保存的原始参照。每次指定新的空输出目录，或省略 `--out` 让程序自动新建。

```bash
python3 run.py check
python3 -B -m tools.package
```

本次用 Linux、Python 3.12.14、Node.js 24.22.3、NumPy 2.3.5、SciPy 1.17.0 和 pandas 2.2.3。读取原始 SPSS 档案另用 pyreadstat 1.3.2、narwhals 2.15.0。Node 运行核心只用内置模块。若机器缺少 Python 依赖，可在独立环境安装，安装过程可能需要访问软件仓库。

```bash
python3 -m venv ../iddcd-env
. ../iddcd-env/bin/activate
python3 -m pip install -r requirements.txt
node --version
python3 run.py test
python3 run.py smoke --items 1,13,35 --jobs 2
python3 run.py recount
```

`smoke` 每题只有 8 个开发世界，只检查入口。`recount` 从本包内明细复查 S1、S2、S4–S11、R3 和 A1，并核对 S9 两种实现的后验概率。S10、S11 还各自重跑两批中的首个世界，用于复核示例。重算不读取任何参与者的个人记录。

## 四　重做研究

```bash
python3 run.py all --jobs 2 --out ../iddcd-new-local
python3 run.py public --jobs 2 --cache ../iddcd-study-cache --out ../iddcd-new-public
```

第一条离线运行，需要较长时间。第二条默认只读已有资料。按[来源及版本校验值](../ledger/sources.json)准备独立缓存，或在核对来源与使用条件后明确使用下载选项。公共网站可能更换文件或失效，校验不符时程序停止。缓存应限制访问，放在研究包、输出目录和公开同步范围之外。不要把它放进压缩包。

```bash
python3 run.py public --jobs 2 --fetch --cache ../iddcd-study-cache --out ../iddcd-fetch-public
```

| 命令参数 | 单独执行的内容 |
|---|---|
| `simulate --items 1,6,13-18` | 从 01–42 选择题号。只有全 42 项重跑才会重新判定整组及 A1 |
| `system` | S2–S9，共同内核、干预分叉、持续运行、迁移、主动查询与回放 |
| `recovery`、`routes` | 分别运行 R1–R3 与 R4–R5，后者含等价范围构造 |
| `supplement` | R6 换题与改选、S10 匿名流学习、S11 保留关系与重学映射 |
| `lab`、`design` | 合成会话及计分、设计灵敏度。都不收集真人数据 |
| `replay`、`profile` | 重放旧版本、单独测量设备性能 |
| `refit` | 仅 E8，用到五份公开原文件，基准读自本包的汇总 |
| `view` | 另存自包含交互页，并检查输出是否与发布文件一致 |

运行入口会在正式计算后核对预期输出清单。`comparison.json` 保留完全相同、数值一致、计时排除、缺失和不一致的明细。JSON 数据的浮点容差为绝对 $10^{-9}$ 或相对 $10^{-8}$，离散字段及文件指纹要一致。旧版 Node 版本号单独记录。CSV 使用字节核对，不同平台的末位、换行和历史脚本输出可能造成差异。发现差异应先查看环境与原文件，再判断原因。一次复现不能重写预置基线。

```bash
python3 -B -m tools.record_runs --offline ../iddcd-new-local --public ../iddcd-new-public --recount ../iddcd-new-recount --out ../iddcd-new-verification.json
```

使用上一命令前，另运行 `python3 run.py recount --out ../iddcd-new-recount`。该命令组合适用于当前一体化入口。

## 五　可选的判定核对

[A2 原计算](design.md)给出宽松判据的通过率上限。追加核对从同一批虚拟研究重建每个有效个体的得分，补入自助区间，另核算恰好相等时两种门槛写法的影响。这两项是原设计的计算核对，单独记录在 `ledger` 中，不增加 203 份实验输出的计数。

```bash
python3 -B -m tools.audit_design --mode weights --jobs 2 --out ../iddcd-weighted.json
python3 -B -m tools.audit_design --mode direct --jobs 2 --out ../iddcd-resampled.json
python3 -B -m tools.audit_ties --audit ../iddcd-resampled.json --out ../iddcd-ties.json
```

每个命令都自动比较随包保存的计数，要求输出文件原先不存在。`weights` 用每次抽中每个人的频数加速，对接近零的区间下限还原原始抽样顺序。`direct` 直接使用演示分析的函数逐个做 10,000 次按人重抽，耗时较长。两种核算保持相同的任务随机种子，核对的是判定一致性。本轮两种方法均复核了 45,408 个区间，输出的判定计数文件逐字节相同。未单独保存每个区间的上下限。`audit_ties` 只检查点估计等于实质门槛的案例。[计算记录](../ledger/design-audit.json) · [严格判定记录](../ledger/design-ties.json) · [脚本摘要](../protocols/audit.sha256)

## 六　焦点竞争和计费的交叉核对

[A3](focus.md) 重用原有两批世界。先在相同费率下比较两种选择过程，再在相同选择过程下比较两种费率。产生 5,120 行配对记录，其中原条件 2,560 行与 S2 逐项一致。以下两个命令分别完整执行交叉核对、仅用已有明细重新计算区间。A2 判定与 A3 计费的追加核对独立存入 `ledger`，均未计入前述 203 份输出。程序会自动对照本包的计算结果。

```bash
python3 -B -m tools.audit_fee --jobs 2 --out ../iddcd-fee-replay
python3 -B -m tools.audit_fee --recount --out ../iddcd-fee-tables
```

[核对方案](../protocols/focus-audit.md) · [逐世界记录](../ledger/focus-ledger.tsv) · [统计结果](../ledger/focus-audit.json) · [文件摘要](../protocols/focus.sha256)

## 七　可选界面检查

不需要服务器。浏览器测试脚本使用本机 Chromium 和 Playwright。采用 Playwright 1.62.1、Chromium 156.0.8078.79，经本地内容注入加载单文件，未打开任何外部账号页面。可用环境变量 `CHROMIUM` 指定可执行文件。以下浏览器操作都是程序生成的测试会话，无需参与者。

```bash
node tests/view-ui.cjs ../iddcd-ui-check
node tests/lab-ui.cjs ../iddcd-lab-check
python3 -B -m lab.analysis --demo ../iddcd-lab-check/browser-*.json --out ../iddcd-lab-audit
```

程序的界面时间测试使用模拟时钟，不能校准真实屏幕刷新、视觉掩蔽强度或人的反应时间。正式研究还需[伦理和测量安排](../protocols/prospective.md)。
