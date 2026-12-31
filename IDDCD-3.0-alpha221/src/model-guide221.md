# IDDCD 3.0 Alpha 221　模型源码

这是离线研究候选。可直接读写 Python 源码。已在 Linux 和 Python 3.12 测试，原生模式只需标准库及 SQLite。无需账号、模型权重、联网或 API 密钥。外接 SDK 为可选功能。研究环境是合成世界，未接入在线大模型。

## 先跑一次

解压后，在本说明所在目录打开终端。

~~~sh
python3 -B example221.py
python3 -B example221.py --scene wide48 --seed 32100055 --steps 12 --all
python3 -B -m unittest test_runtime221
~~~

第一条命令运行新策略。固定例子结算 376 步，记录 12 次用途矛盾，提议核验 2 次、实际启动 0 次。显示的是一次具体运行。多个矛盾可能属于同一事件。

## 这次测试了什么

[模型实际运行结构图](runtime221.png) · [可编辑 Mermaid 文件](runtime221.mmd) · [研究记录](Alpha-221-notes.md) · [对照结果](tables221.md)

内部世界模型从回执学习，预测站点风险和行动后果。文字线索来自规则和离线记录。记忆按需调用 Mem0 的排序代码。主试验未调用在线大模型、外部预训练世界模型或完整 RAG。LangGraph、Letta Code 和 Mem0 SDK 的中断恢复在完整研究包中另行验证。

执行 `python3 -B interfaces221.py` 可比较 1.5B、0.5B 两种预录文本表以及关闭预录线索的配置。这里检验接口和状态恢复，不评价语言模型的通用能力。

## 在自己的 Python 代码中使用

~~~python
from example221 import run_demo

def observe(event):
    if event["trace221"]["probe"]:
        print(event["seq"], event["action"], event["six"], event["receipt"]["intake"])

result = run_demo(steps=376, on_step=observe)
print(result["settled"], result["progress221"])
~~~

每次 `run_demo` 都新建临时个体。要在关闭后继续运行同一个体，使用下列命令。第二次在原有进度上增加 256 步。`--until` 表示绝对步数。

~~~sh
python3 -B run221.py run --dir .runtime/my-agent --mode adaptive221 --scene renewal --seed 32100055 --until 256
python3 -B run221.py run --dir .runtime/my-agent --mode adaptive221 --scene renewal --seed 32100055 --until 512
python3 -B run221.py demo --mode adaptive221 --scene wide48 --seed 32100055 --until 376 --trace
~~~

更换版本、环境或策略时另用一个空目录。命令行与外部接口 `Live221` 默认使用 `shadow`。直接构造 `Kernel221` 与示例选用 `adaptive221`。用 `--mode adaptive220` 可对照前一版本。

## 从哪读起

| 源码 | 作用 |
|---|---|
| [example221.py](example221.py) | 逐步演示和回调 |
| [kernel221.py](kernel221.py) | 运行内核、回执、中断恢复和版本边界 |
| [mind221.py](mind221.py) | 需要驱动的决策、临时撤权、核验和紧迫加分 |
| [belief221.py](belief221.py) | 变化范围、剩余时长、站点间证据联系 |
| [params221.py](params221.py) | 研究候选的固定参数 |
| [world221.py](world221.py) | 合成世界与可见信息的边界 |
| [model221.md](model221.md) | 结构图、数学模型和已知局限 |
| [六项核心设计](definitions/IDDCD-core-designs.md) · [六元交互理论](definitions/IDDCD-six-way-interaction.md) | 保留的定义原文 |

旧版模块是继承链的一部分，复制单个入口文件不足以运行。这个精简包保留运行依赖、定义、内核测试和简短结果。文档中的实验脚本、SDK 联调、全量轨迹和复核命令供完整研究包使用。候选尚未通过替换条件，不能由运行示例推断人类心理效度或通用智能。
