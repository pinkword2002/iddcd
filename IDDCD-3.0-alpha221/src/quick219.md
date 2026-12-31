# IDDCD 3.0 Alpha 219　轻量复现

从种子生成轨迹，检查原始实验单个世界的摘要，再还原行动、证据与五类需要的变化。使用 Linux 与 CPython 3.12，原实验为 3.12.14。原生运行不需要其他依赖、网络或 API 密钥。

## 选一个例子

在解压后的目录执行以下任一命令。默认演示提前获证但缺口加重的例子。

~~~sh
python3 -B replay219.py
python3 -B replay219.py --example help
python3 -B replay219.py --example tradeoff
python3 -B replay219.py --example unchanged
python3 -B replay219.py --compare
~~~

前四项重跑种子 2192000 的 switch 世界，每次均生成 1,536 步及全部完整机会的双分支。例子按原预案选取首例。站点为执行前所在位置，双键落空也能得到线索。正收益表示主动核验比暂缓的平均缺口小。未选路径仅在离线评价器中出现。

最后一项重跑种子 2191000 的 patch 世界，检查 14 种策略、14,336 个动作以及费用和预算。只展示单个世界，不能据此判断整体优劣。

## 启动研究策略

~~~sh
python3 -B run219.py demo --mode adaptive219 --scene patch --seed 2194621 --until 512
~~~

命令行默认 shadow。指定 adaptive219 可运行收益预测、目标比较与自主授权。demo 在中点关闭并恢复，输出中点和终点状态。加 --trace 可查看逐步记录。这里的需要、行为和世界均为合成变量。

[六项核心设计](IDDCD-core-designs.md)与[六元交互理论](IDDCD-six-way-interaction.md)保持原文。轻量版保留原生运行和上述复现所需源码、模型权重及样例摘要。完整样本、统计区间、独立审查、训练脚本及可选 SDK 复核见完整研究包。可执行 sha256sum -c SHA256SUMS 核对轻量包内文件。
