# IDDCD 3.0 Alpha 222　离线模型源码

**看一个实际分叉。** 在本目录运行以下命令。开发与复验环境为 Linux、CPython 3.12，原生路径只需标准库和系统 SQLite。无需账号、服务端、联网或模型权重。

~~~sh
python3 -B example222.py
python3 -B example222.py --graph
~~~

演示使用主实验的首个配对世界。第 1,024 步断开教师并清空示范。随后复制主体，一份保留外源衍生节点的投票，另一份禁用这些投票。两份使用同一实际回执直到首次动作或代价分叉。第 1,165 步，前者选择移动 3，后者选择移动 2。只结算前者。单次分叉说明结构影响了行为，跨世界收益见研究记录。

## 读源码

| 入口 | 内容 |
|---|---|
| [mind222.py](mind222.py) | 主体与行动循环。看 `_navigate` 和 `receive` |
| [network222.py](network222.py) | 生成、分化、协同、融合、授权、撤权、淘汰和移植 |
| [rival222.py](rival222.py) | 独立比较模型及只读的示范判断接口 |
| [kernel222.py](kernel222.py) | 运行账本、恢复、外部回执接口 |
| [model222.md](model222.md) | 数学定义、[Mermaid 源码](runtime222.mmd)与边界 |
| [guard222.py](guard222.py) | 单独研究的共同回执与融合分支约束 |

[六项核心设计](definitions/IDDCD-core-designs.md)和[六元交互理论](definitions/IDDCD-six-way-interaction.md)按原文保存。继承的历史代码中，`prev212.py` 提供需要、技能、六元分析和合成环境，`world213.py` 提供内部世界模型，`models214.py` 保留预测器竞争，215–221 提供记忆、主动核验、动态调度、紧迫需要保护和局部经验修正。默认实验使用存档文本线索、内部世界模型和本地记忆排序，不启动在线大模型、外部世界模型、全套 RAG 或三项 SDK。

## 只传表达式，重新验权

~~~sh
python3 -B example222.py --export learned.json
python3 -B example222.py --import learned.json
~~~

第一条用新文件名导出断开时已获权的外源表达式。第二条启动新个体，不加载教师。导入时只带条件与方向，接收者要用自己的成功回执重新验证。示例复用同一环境，迁移结论以独立世界对照为准。融合表达式能导出并不表示每支已经获权。

## 通过运行内核使用

~~~sh
python3 -B run222.py demo --scene wide48 --seed 32200076 --until 1200 --mode adaptive222
python3 -B run222.py run --dir state222 --scene mixed --seed 32200076 --until 1200 --mode adaptive222
python3 -B run222.py run --dir state222 --scene mixed --seed 32200076 --until 1500 --mode adaptive222
python3 -B -m unittest test_network222 test_rival222 test_guard222
~~~

`--until` 是绝对步数。`demo` 会演示一次重新打开。加 `--trace` 可看逐步的 `six`、`trace221`、`trace222` 和回执。普通场景的随机流不同于主实验。`run222.py` 和 `Live222` 默认 `shadow`。显式指定 `adaptive222` 才启用本研究候选。`native222` 只用亲验，`adaptive221` 运行上版。每个模式、版本、个体和环境配置使用单独目录。`Individual222` 和 `Kernel222` 直接实例化时默认研究模式。

~~~python
from mind222 import Individual222
from world221 import World221

agent = Individual222(stream=42)
env = World221(32200076, "wide48")
for step in range(1200):
    action = agent.decide(env.public, env.gaps)
    receipt = env.step(action, agent.last["tokens"])
    agent.receive(receipt)
print(agent.report222())
print(agent.network222.graph())
~~~

`teacher_calls` 指示范批次，`teacher_labels` 指站点判断次数，`external_votes` 指被选入比较的外源节点所覆盖的站点次数，`external_pivotal` 指加入这些节点改变了暂停判断的次数。它们都不能直接当成改变的动作数。失效经验仍可被重新验证。记录来源和反事实动作需使用外部评估程序。
