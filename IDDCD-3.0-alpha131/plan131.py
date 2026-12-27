"""Alpha 131 无奖励的虚拟项目实验。按研究编号重建完整日程，四组不共用人。

所有模型剂量是待校准的名义标签，不用于替代受试者的缺口、激活或动力。
一次准备只在最后读出一次。纸面方案与离线演练共用同一张表。
"""
from __future__ import annotations
import csv
from itertools import product
from random import Random

from drive131 import require
from ident131 import LABELS, histories

ROLES = ("measure", "calibrate", "allocation", "binary")
BLOCKS = dict(measure=4, calibrate=2, allocation=4, binary=4)
PROBES = ("felt", "recall", "focus", "rt_target", "rt_other", "tap")
CAL = tuple(f"lag{i:02d}" for i in range(12))+("blank", "mid", "triple", "wash", "wash0")
SIGNS = (-1, 1)                         # 1 表示箭头向左或目标在左边
ORDERS = ("spaced", "packed")
CARDS = ("live", "archive")
STEP_MS = 450
REST_MS = STEP_MS*24
SOURCES = ("plan", "synthetic", "rehearsal", "candidate")
DESIGN = ("schema","role","pid","index","block","probe","card","order",
          "sign","hint","icon","series")
READ = ("source","value","rt_ms","jitter_ms","hidden")
FIELDS = DESIGN+READ
SCHEMA = "131a"


def calibration_cards(key):
    if key.startswith("lag"):
        t = int(key[3:])
        return (0,)*(11-t)+(75,)+(0,)*t
    return dict(blank=(0,)*12, mid=(0,)*11+(66,), triple=(0,)*9+(75,)*3,
                wash=(75,)+(0,)*24, wash0=(0,)*25)[key]


def plan(role, pid):
    """确定性伪随机，整区组平衡。方向分配至读出才显示，按人/组/区组换序。"""
    require(role in ROLES and type(pid) is int and 0 < pid <= 999999, "role or pid")
    rows = []
    seed = 131_000_000+pid*59+ROLES.index(role)
    for block in range(1, BLOCKS[role]+1):
        rng = Random(seed*17+block)
        items = []
        if role == "measure":
            for gap, hint, probe in product((25,75), ("on","off"), PROBES):
                # 箭头方向在同一探测条件下正反各半，图标另行轮换。
                sign = 1 if (block+gap//50+int(hint=="on")+pid+PROBES.index(probe)) % 2 else -1
                items.append((probe, "live", "-", sign, hint, (gap,gap,gap)))
        elif role == "calibrate":
            for key, sign in product(CAL, SIGNS):
                items.append((key, "live", "-", sign, "-", calibration_cards(key)))
        else:
            for key, card, order, sign in product(LABELS, CARDS, ORDERS, SIGNS):
                sequence = histories(key)[ORDERS.index(order)]
                items.append((key,card,order,sign,"-",tuple(round(x*100) for x in sequence)))
        # 同一读出的进行中/归档、分散/集中、左右八格在同一区组用同一图形，
        # 校准各时延也共用同一图形。区组间轮换，避免图形偏好与次序混淆。
        tagged = [(item, (i+(block-1)//2+pid) % 2 if role == "measure"
                   else ((i//8 if role!="calibrate" else 0)+block+pid)%2)
                  for i,item in enumerate(items)]
        rng.shuffle(tagged)
        for (probe,card,order,sign,hint,seq),icon in tagged:
            design = (SCHEMA,role,pid,len(rows)+1,block,probe,card,order,sign,
                      hint,icon,".".join(map(str,seq)))
            row = dict(zip(DESIGN,map(str,design)))
            row.update(dict.fromkeys(READ,""))
            row["source"] = "plan"
            rows.append(row)
    return rows


def limits(row):
    if row["probe"] in ("rt_target", "rt_other"):
        return 150, 1800, 1
    if row["probe"] == "tap":
        return 1800, 2250, 12
    if row["role"] == "binary":
        return 150, 4000, 1
    return 200, 7000, 100


def write_csv(handle, rows):
    writer = csv.DictWriter(handle, fieldnames=FIELDS, lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)


def read_csv(handle):
    reader = csv.DictReader(handle)
    require(reader.fieldnames == list(FIELDS), "unexpected CSV columns")
    yield from reader


def readout(row):
    """None=该次不纳入。数据损坏或取值越界会报错，不自动更正为零。"""
    if row["value"] == "":
        require(row["rt_ms"] == "", "empty value has response time")
        for k in ("jitter_ms", "hidden"):
            require(row[k] == "" or row[k].isdigit(), "missing field")
        require(row["hidden"] in ("","0","1"), "visibility flag")
        return None
    lo, hi, top = limits(row)
    require(all(row[k].isascii() and row[k].isdigit() for k in READ[1:]),
            "integer readings required")
    v, rt, jitter, hidden = (int(row[k]) for k in READ[1:])
    require(0 <= v <= top and hidden in (0,1), "response out of range")
    if not lo <= rt <= hi or hidden or jitter > 50:
        return None
    return v/top, rt


def group_records(records):
    """校验完整计划和来源。缺测保留空行，不允许静默丢人、跳行或重复计入。"""
    data, owners, sources = {}, {}, set()
    for row in records:
        require(set(row) == set(FIELDS) and all(isinstance(x,str) for x in row.values()),
                "invalid record")
        role, p = row["role"], int(row["pid"])
        require(owners.setdefault(p,role) == role, "cohorts must be disjoint")
        require(row["source"] in SOURCES[1:], "uncollected plan")
        sources.add(row["source"])
        person = data.setdefault(role,{}).setdefault(p,{})
        ix = int(row["index"])
        require(ix not in person, "duplicate row / participant")
        person[ix] = row
    require(len(sources) == 1, "empty file or mixed sources")
    for role, group in data.items():
        for p, rows in group.items():
            schedule = plan(role,p)
            require(len(rows) == len(schedule), "incomplete schedule, keep missing rows")
            for i, expected in enumerate(schedule,1):
                require(i in rows and all(expected[k] == rows[i][k] for k in DESIGN),
                        "schedule mismatch")
            group[p] = [rows[i] for i in range(1,len(rows)+1)]
    return sources.pop(), data


PROTOCOL = """IDDCD 3.0 Alpha 131　虚拟项目实验草案　131a
方案属于探索性设计。尚未获得实测证据或外部预注册。可离线演练。
仅考虑自愿成年参与者。无真实资源剥夺、临床推断或成绩奖惩。正式使用前应完成伦理审查、
知情同意和数据保护安排。允许跳题、随时停止或撤回。只用随机研究编号，身份对应表不进入脚本。

一　变量与独立测量

外部卡片的 25、66、75 是虚拟项目尚缺格数。其大小和提示位置是随机操纵，不是心理测量值。
d　需要缺口。以单独的 0–100 主观欠缺评分为代理，用另一试次的数字复述核对理解。
a　目标激活。独立提示项目或另一图形，以突出度评分和正确反应的 log RT(其他图形) 减
   log RT(项目图形) 互证。可能混入知觉启动和反应偏差，同时查正确率。未提示不能定义为零激活。
g　该需要的新动力。积律 d×a 是候选。另测愿意为项目按键的次数，2 秒内 0–12 次，报告
   缺口×提示的差中差。次数也受动作速度和意愿影响，仅作外部效标，不能由它倒推 d 和 a。
M　保留的动力总量。用随机安排项目在左或右所产生的分配差，与空白条件相减。反转试次不参与拟合。
F、S　快慢分量。只在拆分、初态、时间单位、读出和更新律固定时讨论。数量、标签和生物实体各需新证据。
行为　连续任务记左侧格数 / 100，二选一记是否选左。反应时、失焦、空答、运动支出另记。
结构记忆与资源　工程中分别看冻结配方后的未见布局命中率、逐帧按键与预留。人体可另做
   新布局迁移及给定总格数下的分配测试。本轮总数由页面限定，不能由此证实人的资源守恒。
仅使用虚拟目标。不能由卡片任务推出五类需要的现实测量效度、自我实现、自我超越或体验。

二　分组、备料和时序

四组人员分开，用不同编号，按顺序先校准再锁定预测，最后读正式结果。先用独立小样本
检查说明、时长、量表噪声、疲劳、缺测和提示是否产生预期作用。试点人员不并入正式判定。
正式计划应锁定时序、分析文件、各组人数及停止规则。这里没有给出招募许可或最终人数。
measure　4 区组，每组 2 缺口 × 2 提示 × 6 单项探测。每轮仅末尾询问一种反应。
   复述和主观缺口分开。目标或其他图形配箭头，只按方向。方框和缺口独立，每格平衡左右与图形。
calibrate　2 区组，各 34 轮。12 槽中放一个 75，尾随 0–11 空槽，另有全空、末槽 66、
   末三槽连续 75。另比 75 后 24 空槽与 25 空槽，以检查残留。每种安排两种左右映射。
allocation　4 区组，每组 3 读出 × 进行中/归档 × 分散/集中 × 左/右。每人 96 轮。
   分散为 [75,0,0] 重复三次，集中为六空槽接三个 75。两组时长和总输入相等。
   now 紧接 66 后读，late4 接 66 再空四槽，third4 接 75、空槽、75 再空四槽。
   归档条件保持图形与时序，目标已结束。该对照只能处理两条件共有的提示干扰。
binary　另用同样的 96 轮做二选一。报告按人的风险差和加半次校正的合并 logit。
   合并 logit 有不可折叠性，不能直接解释为人的条件 logit。该组仅供 Alpha 130 对照。
各次准备独立，途中不作答、不给反馈。正式候选槽宽 450 ms 是待校准的设计选择。
先注视 24 槽，再用一槽介绍项目，零槽只显示中性点。measure 注视 600 ms，随后三槽展示。
图形和读出方向按人、区组平衡，方向只在读出显示。区组间可休息。
屏幕实际时序须另做设备校验。浏览器仅记录最大帧间偏差。演练模式有意缩短并标识来源。

三　预设判据与解释限制

主观量归一到 0–1。按人先求条件效果再等权合并。缺口主效应 95% 区间下限超过 .15，
复述差下限超过 .30、平均绝对误差上限低于 .10。突出度提示效应下限超过 .10，
反应时差的提示效应下限为正，正确率下限超过 .85，正确率交互下限超过 −.05。
提示对缺口评分、缺口对突出度的交叉效应分别用 90% 区间落在 ±.08 内判断。
前两与后两区组按人分半，报告相关及正相关的 Spearman–Brown 校正。低于 .60 不做
个体分型。即使达标，仍须重测与外部效度验证。按键交互和跨方法相关只报告，不筛人。
每个时序 S=(平均左分配|项目在左 − 平均左分配|项目在右)/2。单脉冲 S 减同长空白
得到 Z(t)。R(t)=Z(t)/Z(0)。固定等分时 f,s=R(1)±√[R(2)−R(1)²]，先快后慢。
允许自由分配时还需三阶矩。Z(0) 只能给出输入与读出斜率的乘积。负方差、越界、
近似单速或无锚点要如实报告。直接预测也可用 0–11 槽曲线而不先拆分速率，见 ident131.py。
两种外推都要求成分内的衰减律稳定、补足按固定份额分配、读出局部线性、空槽无新输入，
并需排除按人异质性混合和任意方向×时序交互。空白和重复提示分别在 ±.01 内做等效检查，
锚点 90% 下限须超过 .04。按人重抽 999 次，至少 97.5% 可计算且预测 95% 区间方向一致。
若单脉冲响应显著递增或末槽显著小于零，暂停外推（11 个相邻差和一个末槽，单侧 .05/12）。
快慢模型另要求第 3–11 槽最大绝对外推误差的重抽 95% 分位数小于 .02。报告可行解比例，
条件区间受边界影响。单次提示校准不识别个体是否持有两个衰减率。
正式比较 D=S(分散)−S(集中)，预期负、正、正。三项进行中 D 和三项进行中减归档 D
共六次人级单侧 t 近似，阈值 .05/6，全部通过且三项归档的 90% 区间均在 ±.01 内
才通过方向检查。完整模式要求全部条件成立。另对所有空缺填 0 或 1 给均值最坏边界，
方向须保持。校正差减独立预测的误差 90% 近似区间须落在 ±.01，包含双方标准误。
这一数值核对与方向检查分列。相容不表示机制唯一。量表失效或校准不足时暂缓机制判断。
排除失焦、最大槽时差超过 50 ms、空答和异常时长。箭头 150–1800、按键段 1800–2250、
二选一 150–4000、分配及评分 200–7000 ms。错答仍计入准确率。四次重复每格至少两次、
两次重复每格至少一次。measure 各指标按所需格另计覆盖，各格至少一次。每组有效记录
至少 95%，有效人至少 90% 且用于判定的人数至少 20，分配/校准两端点读数占比低于 20%。
20 只是 t 近似的计算下限。样本量按独立先导研究重估。不得按方向追加样本或替换终点。
所有阈值均为本版研究选择。重复提示、时间依赖增益、答题策略和非随机缺失均可能改变结论。"""
