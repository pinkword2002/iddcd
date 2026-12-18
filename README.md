# IDDCD · 内在驱动的动态认知发展模型

Intrinsic-Driven Dynamic Cognitive Development Model

个体追求什么，怎样理解反馈，过去的经历又如何改变下一次选择？本仓库用可复现的模拟实验研究需要、情绪、行动与能力发展之间的关系。

**[阅读数学模型与设计原理](docs/mathematical-models.zh-CN.md)**

从需要激活、压抑和记忆的计算开始，查看意识、三我状态、自我实现与自我超越的建模思路。文中标明了各公式的实现范围，并提供[可复算的双目标示例](docs/mathematical-models.zh-CN.md#check)。

## 研究版本

| 版本 | 研究内容 | 复现入口 |
| --- | --- | --- |
| [IDDCD 1.0](IDDCD-1.0/README.md) | M1 和 P01–P19，反馈、选择、练习与迁移 | 在该目录运行 `python3 reproduce.py --check` |
| [IDDCD 1.1 B](IDDCD-1.1-B/README.md) | 需要激活、跨目标反馈、共享存量与历史记忆的对照 | 在该目录运行 `python3 run.py` |

各版本的环境和安装方式见对应说明。也可以下载 [1.1 B 离线交互页](IDDCD-1.1-B/IDDCD-1.1-B.html)，在浏览器中改变激活与接受程度，观察下一轮的状态。

本项目使用程序生成的数据。数学公式与实验结果用于检验模型的假设和局限，尚未经过真实人群验证。
