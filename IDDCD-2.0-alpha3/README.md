# IDDCD 2.0 Alpha 3 · 动力从哪里来，又走向哪里？

第四阶段第一组计算实验　2026-12-21

学生获得了想要的认可。此时还能否把剩余动力投入刚刚发现的数学问题？本版将需要缺失、需要激活、当前动力强度、定向促进、自动运行、实际投入和行动启动分开。可替代性作为工作假设，完全融合、独立积累及运行消耗均保留对照。

这是可运行的机制原型。全部数据来自人工环境，不能据此判定真实个体的需要、压抑、动机或心理健康状况。本版没有完成全部 IDDCD 心理功能，也未证明模型具有主观体验。

## 先体验

直接用浏览器打开同目录的 `IDDCD-2.0-alpha3.html`。页面包含脚本和统计数据，无需安装依赖、登录或联网。若文件预览不支持交互，请下载后在浏览器中打开。

1. **动力转向**　默认停在满足后第二步。把启动阈值从 0.46 改到 0.44。两条曲线不动，但两种模型都会启动探索。尝试切换等速双状态、改变来源、连续三步输入、清除剩余动力及断开全部联系。
2. **个体循环**　运行十步并暂存，关闭需要激活，再运行十步。恢复到同一时刻，保持激活重跑。对比当步生成输入、现有动力、行动和实际缺口。关闭激活不会自动满足需要。暂存保存在本页内存，刷新后丢失。
3. **批量检验**　查看固定历史下的逐步对照和不同个体独立行动后的结果。上面两个面板的交互不会改写已保存的实验数据。

## 核心结果

- 总生成输入固定为 0.8，45 个来源组合在可替代模型中有 1 条共同轨迹。加入用途限制后，有 45 条强度和定向促进的联合轨迹，单看行动只剩 3 种。这是对设定的检验。
- 在固定输入历史的 107,520 步中，106,630 步的四种动力公式至少给出两种不同强度。取消门槛后，行动选择全部相同。统一门槛 0.13 时，7,338 步在行动和静息间出现分歧。使用不同活动门槛后，首选活动也可能不同。
- 一个状态和两个按相同速度变化的分量，可以具有完全相同的总量轨迹。能相互替代不足以推定完全融合。

## 复跑

核心与命令行使用 Node.js 20 或更高版本，不需要 npm 安装。重建页面与自动复跑还需要 Python 3.10 或更高版本，无第三方数值依赖。命令在解压后的项目根目录执行。

```sh
node run.js probe common 1 redirect
node run.js probe mixed 1 redirect
node run.js probe stock 3 redirect
node run.js probe common 1 automatic
node run.js loop common 125 timed 2333 first.json
node run.js resume first.json 6 second.json
node --test tests/*.test.js
node tests/long.js
python3 reproduce.py
python3 build.py rebuilt.html
sha256sum -c SHA256SUMS
```

存档命令拒绝覆盖现有文件。只恢复本程序生成的可信存档。长期测试单独运行。可选网页测试 `python3 tests/page.py` 需要 Playwright 和本地 Chromium，可用环境变量 `CHROMIUM_BIN` 指定其路径。

## 阅读顺序

| 文件 | 内容 |
|---|---|
| [第三阶段结论](docs/STAGE3.md) | 第 161 至 165 题，已实现范围与仍待判定的问题 |
| [数学模型](docs/MODEL.md) | 生成、维持、方向、资源、反馈方程及假设边界 |
| [实验结果](docs/RESULTS.md) | 区分度、反例、全部场景的代价 |
| [本地设计](docs/PLAN.md) 与 [追加检查](docs/ADDENDUM.md) | 主比较与探索性分析的先后关系 |
| [Alpha 2 历史说明](docs/ALPHA2.md) | 旧版供应、行动、学习环境。参数更改以本版模型文档为准 |
| src/dynamics.js、src/agent.js | 共享动力内核和闭环适配 |
| src/probe.js、src/study3.js | 来源互换、脉冲实验与主比较 |
| src/replay.js、src/ablation.js | 同一历史逐步重算、各模型独立运行的门槛检验 |
| results/pairs.csv | 4,480 条环境、种子与模型组合的观察区间统计 |
| results/batch.json、probes.json、replay.json、ablation.json | 主结果、干预、复放与取消门槛对照 |
| tests、VERIFICATION.txt | 回归测试、浏览器检查与复跑记录 |

原 Alpha 1 的 loop.js 保持不变。Alpha 2 增加选择接口，最小差异见 docs/alpha2-adapter.diff。results/timed.json 和 results/branch.json 为上一版回归数据，仅供旧测试读取。上一版的原始交付文件保持不变。
