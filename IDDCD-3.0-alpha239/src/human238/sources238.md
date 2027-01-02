# 数据、许可与复算说明

## 公开来源

Song M, Bnaya Z, Ma WJ (2019). [Sources of suboptimality in a minimalistic explore-exploit task](https://doi.org/10.1038/s41562-018-0526-x). Nature Human Behaviour 3, 361–368.

- [原作者资料库](https://github.com/mingyus/explore-exploit/tree/15f94bc129fa92a83c1e543495d32d7be603af4f)随论文发布人类实验数据和程序。[清单](sources238.json)固定 Git 提交、447 个文件名、原始字节数、Git 对象号及 SHA-256。使用具名公开来源，不结合外部身份信息。
- [资料说明](https://github.com/mingyus/explore-exploit/blob/15f94bc129fa92a83c1e543495d32d7be603af4f/README.md)列出 6 列。E2、E3 实际含 7 列。只使用第 1、2、3、5、6 列的轮次、时限、天数、动作与得分，舍弃反应时及附加列。分析以原作者已存档的人类选择为限，不推断其筛选前样本。
- 任务的评分规则参照[实验程序](https://github.com/mingyus/explore-exploit/blob/15f94bc129fa92a83c1e543495d32d7be603af4f/experimental%20code/Exp1%20%28lab%29/static/js/task.js)及各批对应版本。竞争模型参考[动态规划](https://github.com/mingyus/explore-exploit/blob/15f94bc129fa92a83c1e543495d32d7be603af4f/analysis%20code/fun_deltaV.m)、[随机阈值](https://github.com/mingyus/explore-exploit/blob/15f94bc129fa92a83c1e543495d32d7be603af4f/analysis%20code/optimizefun_thresholdV.m)。比较方法及估计方式见[本地分析方案](plan238.md)。
- 上游[软件许可为 MIT](https://github.com/mingyus/explore-exploit/blob/15f94bc129fa92a83c1e543495d32d7be603af4f/LICENSE)，Copyright (c) 2018 Mingyu Song。这里独立编写程序。上游没有单列人类原始数据再分发条款，故本包不附 MAT 文件。研究者需要原始复核时请直接使用原作者的公开来源并遵守其适用条款。

## 默认脱网复算

在项目根目录用 Linux、CPython 3.12 运行。验证环境为 x86-64，Python 3.12.14，glibc 2.41。主程序和测试只用标准库。程序按封存摘要和浮点输出逐项核对，其他平台的数学库末位差异可能触发严格检查。

~~~sh
python3 -BES human238/test_people238.py
python3 -BES human238/assay238.py --verify
python3 -BES human238/assay238.py --refit
~~~

[汇总数据](aggregates238.json.gz)按实验分开。counts 为每种决策前状态的出现次数，positive 为设计矩阵的 Xᵀy。二者足够重拟合固定特征的逻辑回归。sequences 是每轮决策前最高分序列与探索总数的联合频数，不附所属参加者和轮次。其与静态线性项足够计算混合模型的整轮似然。deltas 存放逐项独立排序的人内差值，单位为 10⁻⁹，无跨项对应标识。敏感性统计单列。包内可复算系数、混合模型参数、损失、区间、判定、策略期望分。**验证原始选择如何进入每个配对及各人差分，需要另备上游文件。**

## 可选的原始复核

若已有作者包，令 SRC 指向包含 data 子目录的目录，跳过第一条获取命令。只有 fetch 会联网。可先把文件存好，后续均可脱网复核。主脚本与[第二套实现](independent238.py)不互相导入。后者在 NumPy 2.3.5、SciPy 1.17.0 下使用不同的 MAT 读取器、逐行似然、穷举配对、二项分布分位点和向前概率传播，检查系数的一阶最优条件、混合模型网格及所有关键预测。两套实现由同一研究代理完成，不属于第三方独立复制。

~~~sh
SRC=.runtime/people238/upstream
python3 -BES human238/source238.py fetch "$SRC"
python3 -BES human238/source238.py audit "$SRC"
python3 -BES human238/assay238.py --raw "$SRC"
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 python3 -B human238/independent238.py --raw "$SRC"
~~~

运行记录保留[协议指纹](lock238.json)、[模型与结果](results238.json)和[独立实现的复核凭据](independent238.json)。要从零重建，可在新的工作副本仅放置协议列出的 7 个文件和协议本身，依次给最后两条原始复核命令追加 --write。程序拒绝覆盖不同的已有结果。
