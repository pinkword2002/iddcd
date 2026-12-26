# IDDCD 3.0 Alpha 5 · 经验能改善换组时机吗？

主体能保留很多已学构件，每次只能取出一组。连续失败后，它该留在早期组再试一次，还是把剩下的机会交给近期组？

Alpha 5 从相同的早期组开始，给两组主体相同的预算、停止条件和复核机会。两组都记录经验。学习组用经验决定何时换组，固定组始终给两侧各 0.5 的权重。还可以在每题开始前复制主体，只在这道题里改变权重，观察同一段经历会导向什么选择。

**经验的作用随条件变化。** 在 64 对新轨迹中，混合任务每题预算 50 时，学习组通过 902 / 1,024 项，固定组通过 874 项。四层链预算 34 时，学习组通过 338 / 1,024 项，固定组通过 365 项。主实验中，混合任务表现最好的仍是固定每 25 次换组的旧策略。默认运行方式保持原样。

[研究记录与两条模拟轨迹](RESEARCH.md) · [主实验协议](research/weight-protocol.json) · [主数据](research/weight.json) · [补充复核](research/recheck.json) · [核心接口](REFERENCE.md) · [版本来源](PROVENANCE.md)

## 在一分钟内看见差别

完整工程解压后，在浏览器打开 `dist/IDDCD-3.0-alpha.5.html`。页面可离线使用。选择实验、比较方式和种子，再点选任意一题，即可看到两侧的权重、首次换组时机和结果。底部九格可切换链长与容量。页面只展示已记录的数据。

用 Node.js 18.17 或更高版本可直接运行，无需安装第三方依赖。在本目录执行以下命令。

~~~sh
node examples/weight.cjs
node --test
node research/weight.cjs --quick
~~~

只下载单文件时，可运行 `node IDDCD-3.0-alpha.5.cjs`，也可用 require 加载其核心接口。完整工程的单文件在 dist 目录内。

### 一次机会的代价

演示先学会 AA、AB、BA、BB、ABAB 和 AAA。A 表示加一，B 表示翻倍，从左到右执行。每道题、每个策略都从同一份六构件快照开始，预算 34，换组费 2。学到的近期权重约为 0.4627，使主体在早期组多试一次。

| 隐藏目标 | 固定 0.5 | 学习权重 |
|---|---|---|
| BBB | 第 15 次后换组，花费 33，未确认 | 未换组，花费 18，输入 7 得到 56 |
| ABA | 第 15 次后换组，花费 34，输入 7 得到 17 | 第 16 次后换组，花费 33，未确认 |

这两道题经过挑选，用于展示相反的结果。正式实验从四个构件开始，按种子生成整条序列，所有目标都会呈现。

## 在自己的环境中比较

~~~js
const { Core } = require('./index.cjs')
function create(timingWeight) {
  const c = new Core({
    needs: [{ d: 1, l: .06, tonic: .06, sensitivity: 0, dose: .2 }],
    edges: [{ id: 'response', discover: true, threshold: .01 }],
    discovery: {
      seed: 4, window: 'rotate', timing: 'budget',
      budget: 34, switchCost: 2, failureGain: 0, stepCost: .01,
      slots: 4, timingWeight
    }
  })
  c.step()
  return c
}
const learned = create(null)
const neutral = create(.5)
console.log(learned.quote('response', 't0'), neutral.quote('response', 't0'))
~~~

初始预测相同。只有确认的组合用到了某侧独有的构件，主体才获得区分两侧的经验证据。完整的评分、回执和分支操作见 [示例](examples/weight.cjs) 和 [判题循环](examples/budget.cjs)。

| discovery 参数 | 默认值 | 用法 |
|---|---|---|
| slots | 4 | 每次至多取出的已学构件数，允许 2 到 6 的整数。基本操作 A、B 另计 |
| timingWeight | null | 在预算策略中使用学习估计。给定 0 到 1 的数可固定近期组权重，须设 timing 为 budget、failureGain 为 0 |
| timing | fixed | 显式设 budget 才按余额换组。要求开启计费、复用和排除式搜索，且能在两侧间切换 |
| window | adaptive | 本研究设 rotate，让两组均从早期开始。单独固定权重不会固定起点 |
| budget | null | 默认关闭计费。开启后每对路径和情境分别记账，不自动续费 |

快照格式为 `iddcd-3.0-alpha.5`，只接受本版可信快照。环境状态和评分函数需单独保留。更多设置见 [接口说明](REFERENCE.md)、[Alpha 4 预算指南](GUIDE-ALPHA4.md) 和 [Alpha 3 检索指南](GUIDE-ALPHA3.md)。

## 完整复现

~~~sh
node research/weight.cjs > weight-copy.json
node research/recheck.cjs > recheck-copy.json
cmp weight-copy.json research/weight.json
cmp recheck-copy.json research/recheck.json
npm run build
node dist/IDDCD-3.0-alpha.5.cjs
~~~

前两条命令在本机重新运行实验，结果写到新文件。cmp 可在 Linux 或 macOS 逐字节比较。主实验可用 `--mixed`、`--chain` 或 `--series` 选择环境。两个脚本均支持 `--quick`，使用不同的两对种子检查流程。构建命令从随包源码与存档生成单文件和离线页。

该模型研究合成环境中的单主体行为，尚未用人类数据校准，不能用于推断个人心理状态。
