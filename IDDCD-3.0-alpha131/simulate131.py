"""纯合成阳性、阴性和不可区分对照。没有受试者。来源字段始终为 synthetic。"""
from __future__ import annotations
from functools import lru_cache
from math import exp, sqrt
from random import Random
from statistics import NormalDist

from analyze131 import ALPHA, ENDPOINTS, MARGIN, analyze, critical, decision
from drive131 import MIXED, SINGLE, Law, require
from ident131 import DIRECTION, KAPPA, predict
from plan131 import BLOCKS, ROLES, plan

NOMINAL_SD = .12
SHARED_SD, EXTRA_SD = .012, .012
SIZES = (192,384,640,960,1280,1920)
SEEDS = (131397,131897)
DRAWS = 2048
CASES = ("two","common","population","recent","direct","shared_artifact","null")


def bounded(v, top):
    return max(0,min(top,round(v*top)))


@lru_cache(maxsize=1024)
def latent(series, model, fast):
    seq = tuple(int(z)/100 for z in series.split("."))
    if model=="population":
        r = .58 if fast else .86
        return Law(r,r).level(seq)
    if model=="recent":
        positive = [i for i,v in enumerate(seq) if v]
        if len(positive)>2:
            seq = seq[positive[-2]:]
    if model=="common":
        return SINGLE.level(seq)
    if model=="null":
        return 0.
    if model=="direct":
        # 单速动力搭配额外的历史依赖读出。除去新命名，所有可见数据都可重合。
        scalar = SINGLE.level(seq)
        return scalar+(MIXED.level(seq)-scalar)
    return MIXED.level(seq)


def synth(role, start, n, model="two", sigma=NOMINAL_SD, missing=0., seed=13101):
    """逐人逐次生成有界读数。教学用生成机制不作为分析器的一部分。"""
    require(role in ROLES and 1 <= start and 0 < n <= 100000 and start+n<=1000000
            and model in CASES and 0 <= missing <= 1 and 0 < sigma < 1, "simulation")
    for p in range(start,start+n):
        rng = Random(seed+p*113+ROLES.index(role))
        bias = rng.gauss(0.,.032)
        slope = KAPPA*rng.uniform(.83,1.17)
        g = rng.uniform(.65,1.05)
        a = rng.uniform(.5,1.)
        drift = rng.uniform(-.04,.04)
        err = {k:(rng.gauss(0.,SHARED_SD),rng.gauss(0.,EXTRA_SD))
               for k in ("now","late4","third4")}
        for row in plan(role,p):
            row["source"] = "synthetic"
            key = row["probe"]
            sign = int(row["sign"])
            rt = int(rng.uniform(700,2100))
            if role=="measure":
                d = int(row["series"].split(".")[0])/100
                on = int(row["hint"]=="on")
                if key=="recall":
                    value = bounded(rng.gauss(d,.04),100)
                elif key=="felt":
                    value = bounded(rng.gauss(.5+g*(d-.5)+bias,.065),100)
                elif key=="focus":
                    value = bounded(rng.gauss(.5+.40*a*(on-.5)+bias,.07),100)
                elif key=="tap":
                    value = bounded(rng.gauss(.12+d*(.16+.6*on)*a,.105),12)
                    rt = 2000
                else:
                    correct = rng.random() < .97
                    value = int((sign==1)==correct)
                    match = (key=="rt_target") == bool(on)
                    rt = int(535*exp(rng.gauss(drift+a*(.09 if not match else -.09),.10)))
            else:
                active = row["card"] == "live"
                magnitude = latent(row["series"],model,p%2==0)
                if not active and model!="shared_artifact":
                    magnitude = 0.
                orient = {"spaced":1,"packed":-1,"-":0}[row["order"]]
                common, independent = err.get(key,(0.,0.))
                distortion = orient*(common+int(active)*independent)/2
                if role=="binary":
                    logit = 3*bias+orient*.10+sign*(.05+3*magnitude+3*distortion)
                    value = int(rng.random() < 1/(1+exp(-logit)))
                else:
                    response = .5+bias+orient*.015+sign*(-.12+slope*magnitude+distortion)
                    value = bounded(rng.gauss(response,sigma),100)
            if rng.random() >= missing:
                row.update(value=str(value),rt_ms=str(rt),jitter_ms=str(rng.randint(1,20)),hidden="0")
            yield row


def response_examples():
    # 固定小型演练，展示即使真实生成器为快慢动力，校准也未必能可靠拆分速率。
    specs = dict(measure=(1,96),calibrate=(1001,384),allocation=(3001,960),binary=(5001,96))
    data = (row for role,(start,n) in specs.items() for row in synth(role,start,n))
    out = analyze(data)
    out["demo_counts"] = specs
    return out


def _sample_pair(rng, n, sigma):
    """模拟成对的人级差值均值和标准误。二维正态均值与样本协方差独立。

    每人每个四格差值的测量方差为 sigma²/重复数。活跃和存档共享一项
    人×时序偏差，活跃另有一项人际差异。用 Bartlett 分解，不把格当人。
    """
    e = sigma**2/BLOCKS["allocation"]
    x, y, c = e+SHARED_SD**2+EXTRA_SD**2, e+SHARED_SD**2, SHARED_SD**2
    a, b = sqrt(x), c/sqrt(x)
    d = sqrt(y-b*b)
    z = rng.gauss(0.,1.)
    mx, my = a*z/sqrt(n), (b*z+d*rng.gauss(0.,1.))/sqrt(n)
    t = sqrt(rng.gammavariate((n-1)/2,2.))
    s = sqrt(rng.gammavariate((n-2)/2,2.))
    u, v, w = a*t, b*t+d*rng.gauss(0.,1.), d*s
    divisor = n*(n-1)
    return mx,my,u/sqrt(divisor),sqrt((v*v+w*w)/divisor),sqrt(((u-v)**2+w*w)/divisor)


def _signals(model):
    if model=="null":
        return [0.]*3,[0.]*3
    raw = [KAPPA*v for v in predict(model="two" if model=="shared_artifact" else model)]
    return raw, raw if model=="shared_artifact" else [0.]*3


def power_point(seed, n, sigma, draws=DRAWS, cases=("two",)):
    """条件检出率。完整记录，连续近似，不含校准、脱落、量表边界或效度门槛。"""
    rng = Random(seed*1000000+n*100+round(sigma*100))
    crit, eq = critical(n,1-ALPHA/ENDPOINTS), critical(n,.95)
    tally = {k:[0]*4 for k in cases}
    signal = {m:list(zip(DIRECTION,*_signals(m))) for m in cases}
    for _ in range(draws):
        observations = [_sample_pair(rng,n,sigma) for _ in DIRECTION]
        for m in cases:
            raw, adj, ctl = [], [], []
            for (sign,x,y),(mx,my,se1,se2,se3) in zip(signal[m],observations):
                raw.append(((x+mx)*sign,se1))
                adj.append((((x+mx)-(y+my))*sign,se3))
                ctl.append((y+my,se2))
            flags = decision(raw,adj,ctl,crit,eq)
            for j,ok in enumerate(flags):
                tally[m][j] += ok
    return {m:dict(zip(("unadjusted","adjusted","control_equivalence","joint"),
                       (v/draws for v in values))) for m,values in tally.items()}


def feasibility():
    """两个独立校准检查的通过机会。固定标准误正态近似，不包含速率拟合等其他关口。
    32 步为看到校准困难后追加的规划对照，冻结日程仍使用 24 步。
    """
    from ident131 import H, moments
    from plan131 import REST_MS, STEP_MS
    data = {}
    for n in SIZES:
        se = NOMINAL_SD/sqrt(BLOCKS["calibrate"]*n)
        half = MARGIN-critical(n,.95)*se
        def pr(mu):
            d = NormalDist(mu,se)
            return max(0.,d.cdf(half)-d.cdf(-half))
        data[str(n)] = {}
        for lag in (REST_MS//STEP_MS,32):
            y = KAPPA*H*moments(MIXED,lag)[-1]
            data[str(n)][str(lag)] = dict(residual=y,wash=pr(y),triple=pr(0.),
                                           both=pr(y)*pr(0.))
    return data


def power():
    groups = []
    for seed in SEEDS:
        curves = {}
        for sigma in (.08,NOMINAL_SD,.18):
            for n in SIZES:
                variants = CASES if sigma==NOMINAL_SD and n==960 else ("two",)
                curves[f"{sigma:g}/{n}"] = power_point(seed,n,sigma,cases=variants)
        groups.append(curves)
    return dict(seeds=SEEDS, simulations=DRAWS, allocation_per_person=96, sigma=NOMINAL_SD,
                shared=SHARED_SD, extra=EXTRA_SD, conditional_only=True, batches=groups,
                calibration_planning=feasibility())
