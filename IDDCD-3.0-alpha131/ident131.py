"""从独立单脉冲读数识别可辨识的组合，提前保留多脉冲次序效应。

约束为无预存或消耗、无饱和、时间不变的线性有向读出、两成分固定分配。
输入的 .75 与 .66 均为理论名义值。人类任务中不能把卡片数当成已知动力。
"""
from __future__ import annotations
from itertools import product
from math import isfinite, sqrt
from random import Random
from statistics import median

from drive131 import Law, MIXED, SINGLE, require

H, C = .75, .66
LABELS = ("now", "late4", "third4")
DIRECTION = (-1, 1, 1)
RATE_SAMPLES = (0, 1, 2, 3, 4)
KAPPA = .36                       # 分配比例对动力的示例斜率，非人体估计
TOL = 1e-10


def histories(label, high=H, top=C):
    """第二列为集中到最后的三次高脉冲。两列时长和输入相同。"""
    require(label in LABELS)
    tail = {"now":(top,), "late4":(top,)+(0.,)*4,
            "third4":(high, 0., high)+(0.,)*4}[label]
    return (high, 0., 0.)*3+tail, (0.,)*6+(high,)*3+tail


def predict(law=MIXED, high=H, top=C, model="two"):
    def level(seq):
        if model == "two":
            return law.level(seq)
        if model == "common":
            return SINGLE.level(seq)
        if model == "population":
            f, s, w = law.fast, law.slow, law.share
            return w*Law(f, f).level(seq)+(1-w)*Law(s, s).level(seq)
        if model == "recent":
            return law.level(seq[[i for i, x in enumerate(seq) if x][-2]:])
        if model == "direct":
            # 单状态外加方向×历史的直接读出。观测可以与双状态严格相同。
            base = SINGLE.level(seq)
            return base+(law.level(seq)-base)
        raise ValueError(model)
    return [level(e)-level(l) for e, l in (histories(k, high, top) for k in LABELS)]


def moments(law, upto=4):
    return [law.share*law.fast**n+(1-law.share)*law.slow**n for n in range(upto+1)]


def recover(r, free_share=False):
    """按保留率排序，失败时返回原因。绝不把负方差截成正数。"""
    require(len(r) >= 3+int(free_share) and all(isfinite(z) for z in r)
            and abs(r[0]-1) < 1e-8, "normalized moments")
    m, z = r[1], r[2]
    v = z-m*m
    if v < -TOL:
        return None, "negative_variance"
    if v <= TOL:
        return None, "collapsed"
    if free_share:
        # r[k+2] = (f+s)*r[k+1] - f*s*r[k]，r0=1。
        u = (r[3]-m*z)/v
        prod = u*m-z
        disc = u*u-4*prod
        if disc <= 0:
            return None, "roots"
        f, s = (u-sqrt(disc))/2, (u+sqrt(disc))/2
        w = (s-m)/(s-f)
    else:
        f, s, w = m-sqrt(v), m+sqrt(v), .5
    if not (-TOL <= f < s <= 1+TOL and 0 < w < 1):
        return None, "outside"
    return Law(max(0., f), min(1., s), w), "ok"


def identify(z, mid, free_share=False):
    """z[t] 为高卡片相对同时长空白的有向反应，mid 为较低卡片同类效应。"""
    require(len(z) == 5 and all(isfinite(x) for x in (*z, mid)), "calibration")
    if z[0] <= TOL:
        return {"status":"no_anchor"}
    r = [v/z[0] for v in z]
    q = mid/z[0]
    result = dict(K=z[0], ratio=q, normalized=r, variance=r[2]-r[1]**2)
    law, reason = recover(r, free_share)
    if not 0 < q <= 1 or not law:
        return dict(result, status=reason if not law else "dose_order")
    rates = moments(law)
    held = {str(t):z[t]-z[0]*rates[t] for t in range(3+int(free_share),5)}
    # 只使用相对低/高剂量和乘积 K=κH，任选未饱和单位 H。
    scaled = [z[0]*d/H for d in predict(law, H, q*H)]
    return dict(result, status="ok", fast=law.fast, slow=law.slow,
                share=law.share, held_errors=held, allocation_contrasts=scaled)


def from_curve(z, mid):
    """不估计快慢率的外推。允许相同重分配规则下任意多个固定保留率。

    z_t = κH R_t 为单脉冲相对空白的有向反应。仅有空步发生满额衰减。
    升至目标时只添加差额，不对原有分量先衰减。令首脉冲为一，
    间隔组接下两笔补足分别为 u、v，A(k) 为第三段空步后再过 k 个空步
    的存量。集中组先达 1，回落至 q 时剩余 (1-q) 部分额外衰减一步。
    """
    require(len(z) >= 12 and all(isfinite(x) for x in (*z, mid)), "12 lags")
    if z[0] <= TOL:
        return {"status":"no_anchor"}
    r = [v/z[0] for v in z]
    q = mid/z[0]
    u = 1-r[2]
    v = 1-r[4]-u*r[2]
    def a(k):
        return r[6+k]+u*r[4+k]+v*r[2+k]
    def b(k):
        return a(k)-a(0)*r[k]
    if not (0 < q <= 1 and 0 <= r[1] <= 1 and 0 <= u <= 1 and 0 <= v <= 1
            and 0 <= a(0) <= q and 0 <= r[1]+b(1) <= 1):
        return {"status":"outside_rise_branch", "prior":a(0), "ratio":q}
    out = [-(1-q)*r[1], b(4)-(1-q)*r[5], b(5)-b(1)*r[4]]
    return dict(status="ok", topups=[u,v,q-a(0)],
                allocation_contrasts=[z[0]*y for y in out])


def sweep():
    """局部敏感性网格，不把网格比例当作真实概率。"""
    choices = ((.50, .54, .58, .62, .66), (.78, .82, .86, .90, .94),
               (.35, .50, .65), (.80, .84, .88, .92, .96))
    effect = []
    for f, s, w, q in product(*choices):
        vals = predict(Law(f, s, w), H, q*H)
        effect.append(dict(f=f, s=s, w=w, ratio=q, d=vals))
    ratios = {}
    for q in choices[3]:
        group = [e["d"] for e in effect if e["ratio"] == q]
        hits = sum(all(a*b > TOL for a,b in zip(d,DIRECTION)) for d in group)
        ratios[str(q)] = dict(compatible=hits, total=len(group),
                              delayed_range=[min(d[1] for d in group), max(d[1] for d in group)])
    fails = [x for x in effect if x["d"][1] <= 0]
    return dict(total=len(effect), compatible=sum(x["compatible"] for x in ratios.values()),
                by_ratio=ratios, counterexample=min(fails, key=lambda e:
                    (e["f"]-.58)**2+(e["s"]-.86)**2+(e["w"]-.5)**2+(e["ratio"]-.88)**2))


def recovery_test(seed=131245, n=3000):
    """独立校准曲线存在均值估计误差时的矩估计。标准差是读数尺度的绝对误差。"""
    rng = Random(seed)
    report = []
    for law, err in ((MIXED,.0005), (MIXED,.002), (MIXED,.005),
                     (Law(.69,.75),.002), (SINGLE,.002), (Law(.58,.86,.32),.002)):
        probes = [[rng.gauss(H*KAPPA*x, err) for x in moments(law)] for _ in range(n)]
        for free in (False, True):
            ok, hold, signs = [], [], 0
            for series in probes:
                fit = identify(series, C*KAPPA, free)
                if fit["status"] != "ok":
                    continue
                ok.append(max(abs(fit["fast"]-law.fast), abs(fit["slow"]-law.slow)))
                hold.append(max(map(abs, fit["held_errors"].values())))
                signs += all(i*j > 0 for i,j in zip(fit["allocation_contrasts"], DIRECTION))
            report.append(dict(fast=law.fast, slow=law.slow, share=law.share,
                               sigma=err, free_share=free, n=n, feasible=len(ok),
                               median_max_rate_error_given_feasible=median(ok) if ok else None,
                               both_within_05=sum(r <= .05 for r in ok),
                               median_heldout_error_given_feasible=median(hold) if hold else None,
                               reversal_fits=signs))
    return report


def theory():
    raw = predict()
    candidates = {k:predict(model=k) for k in ("two", "common", "population", "recent", "direct")}
    per = [KAPPA*x for x in raw]
    z = [KAPPA*H*x for x in moments(MIXED)]
    old = []
    for c, t, extra in ((.70,0,()),(.70,3,()),(.75,3,(0.,H))):
        a, b = (H,0.,0.,0.), (0.,0.,0.,H)
        tail = (c,)+extra+(0.,)*t
        old.append(MIXED.level(a+tail)-MIXED.level(b+tail))
    equivalent = {str(h):[KAPPA*H/h*v for v in predict(MIXED,h,C*h/H)] for h in (.30,.60,.75)}
    # 给定另一单速率，未知时间增益能逐个重现所有单脉冲校准点。
    gains = [z[t]/(H*.72**t) for t in range(5)]
    curve = from_curve([KAPPA*H*x for x in moments(MIXED,11)], C*KAPPA)
    require(max(abs(a-b) for a,b in zip(per,curve["allocation_contrasts"])) < TOL)
    return dict(legacy=old, sequences={k:histories(k) for k in LABELS}, direct_curve=curve,
                delta_drive=raw, logit_gain3=[3*x for x in raw], kappa=KAPPA,
                allocation=per, competitors=candidates, anchor=z, identified=identify(z,C*KAPPA),
                free=identify(z,C*KAPPA,True), singular=identify(
                    [KAPPA*H*x for x in moments(SINGLE)], C*KAPPA),
                changing_gain_single=gains, same_predictions_different_units=equivalent,
                grid=sweep(), recovery=recovery_test())
