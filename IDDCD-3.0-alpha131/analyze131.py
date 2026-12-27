"""按人等权的实验读数分析。仅接受完整随机表，包括显式空白的遗漏。

门槛均为 Alpha 131 的拟议规则，未经外部预注册。对单独队列给出估计，
跨队列门槛未通过时不解释为反转机制成立。检查可辨识性单独报告。
"""
from __future__ import annotations
from collections import defaultdict
from itertools import product
from math import log, sqrt
from random import Random
from statistics import NormalDist, correlation, fmean as avg, stdev

from drive131 import require
from ident131 import DIRECTION, LABELS, from_curve, identify
from plan131 import CAL, CARDS, ORDERS, SIGNS, group_records, readout

MIN_N = 20
BOOT = 999
MARGIN = .01
ALPHA = .05
ENDPOINTS = 6
WEIGHTS = tuple(product(LABELS,CARDS,ORDERS,SIGNS))


def critical(n, prob=.975):
    """t 分位数的 Cornish–Fisher 三阶近似。仅当完整人数 ≥20 用于判定。"""
    require(n >= MIN_N and .5 < prob < 1, "critical value")
    z, df = NormalDist().inv_cdf(prob), n-1
    return (z+(z**3+z)/(4*df)+(5*z**5+16*z**3+3*z)/(96*df**2)
            +(3*z**7+19*z**5+17*z**3-15*z)/(384*df**3))


def estimate(values, level=.95):
    n = len(values)
    out = dict(n=n, mean=avg(values) if n else None, level=level, ci=None)
    if n >= MIN_N:
        se = stdev(values)/sqrt(n)
        w = critical(n, (1+level)/2)*se
        out.update(se=se, ci=[out["mean"]-w,out["mean"]+w])
    return out


def equivalent(e, margin):
    return bool(e.get("ci") and -margin < e["ci"][0] and e["ci"][1] < margin)


def above(e, floor=0.):
    return bool(e.get("ci") and e["ci"][0] > floor)


def quantify(pairs, split=False):
    r = None
    if len(pairs) >= MIN_N:
        a,b = zip(*pairs)
        if min(stdev(a), stdev(b)) > 1.e-12:
            r = correlation(a,b)
    sb = 2*r/(1+r) if r is not None and r > 0 else None
    return dict(n=len(pairs), r=r, **({"spearman_brown":sb} if split else {}))


def quantiles(xs, alpha=.05):
    if not xs:
        return None
    x = sorted(xs)
    def q(p):
        pos = p*(len(x)-1)
        i = int(pos)
        return x[i]+(pos-i)*(x[min(i+1,len(x)-1)]-x[i])
    return [q(alpha/2), q(1-alpha/2)]


def _prepared(people, role):
    table = []
    planned = ok = extreme = 0
    for p, records in sorted(people.items()):
        items = []
        for row in records:
            val = readout(row)
            planned += 1
            if val is None:
                continue
            ok += 1
            extreme += val[0] in (0,1)
            items.append((row,*val))
        table.append(items)
    ceiling = extreme/ok if ok and role in ("allocation","calibrate") else None
    quality = (len(table) >= MIN_N and ok/planned >= .95
               and (ceiling is None or ceiling < .20))
    return table, dict(people=len(table), planned=planned, valid=ok, omitted=planned-ok,
                       extreme=ceiling, basic_quality=quality)


def _pilot_scores(items):
    """人的条件内平均差。每项指标单独检查缺测，不以反应是否符合预期筛人。"""
    cell = defaultdict(list)
    error = []
    for row,v,t in items:
        gap = int(row["series"].split(".")[0])
        i = (gap,int(row["hint"]=="on"))
        k = row["probe"]
        if k.startswith("rt_"):
            correct = int((v==1) == (row["sign"]=="1"))
            cell[i,k+"_acc"].append(correct)
            if correct:
                cell[i,k].append(log(t))
        else:
            cell[i,k].append(v)
            if k == "recall":
                error.append(abs(v-gap/100))
    x = {}
    for k in ("felt","focus","recall","tap","priming","accuracy","overall_acc"):
        vals = []
        for i in product((25,75),(0,1)):
            if k in ("priming","accuracy","overall_acc"):
                suffix = "" if k == "priming" else "_acc"
                a,b = (cell[i,j+suffix] for j in ("rt_target","rt_other"))
                if not (a and b):
                    break
                vals.append(avg(b)-avg(a) if k=="priming" else
                            avg(a)-avg(b) if k=="accuracy" else (avg(a)+avg(b))/2)
            else:
                if not cell[i,k]:
                    break
                vals.append(avg(cell[i,k]))
        if len(vals)==4:
            l0,l1,h0,h1 = vals
            x[k+"_d"] = ((h1-l1)+(h0-l0))/2
            x[k+"_a"] = ((h1-h0)+(l1-l0))/2
            x[k+"_dx"] = (h1-h0)-(l1-l0)
            if k=="overall_acc":
                x["correct"] = avg(vals)
    if error:
        x["recall_mae"] = avg(error)
    return x


def measure(people):
    table, qc = _prepared(people, "measure")
    scores, halves = [], []
    for items in table:
        scores.append(_pilot_scores(items))
        halves.append(tuple(_pilot_scores([x for x in items if (int(x[0]["block"])<=2)==b])
                            for b in (True,False)))
    chosen = ("felt_d","felt_a","recall_d","recall_mae","focus_a","focus_d",
              "priming_a","priming_d","accuracy_a","correct","tap_d","tap_a","tap_dx")
    stats = {k:estimate([row[k] for row in scores if k in row],
                       .90 if k in ("felt_a","focus_d") else .95) for k in chosen}
    rel = {k:quantify([(a[k],b[k]) for a,b in halves if k in a and k in b],True)
           for k in ("felt_d","focus_a","priming_a","tap_dx")}
    convergent = {k+"_"+v:quantify([(s[k],s[v]) for s in scores if k in s and v in s])
                  for k,v in (("felt_d","recall_d"),("focus_a","priming_a"))}
    gate = dict(coverage=qc["basic_quality"] and min(stats[k]["n"] for k in chosen)>=.90*len(table),
                gap=above(stats["felt_d"],.15) and above(stats["recall_d"],.3)
                    and bool(stats["recall_mae"]["ci"] and stats["recall_mae"]["ci"][1]<.1),
                salience=above(stats["focus_a"],.10) and above(stats["priming_a"]),
                accuracy=above(stats["accuracy_a"],-.05) and above(stats["correct"],.85),
                separation=equivalent(stats["felt_a"],.08) and equivalent(stats["focus_d"],.08))
    return dict(qc=qc, effects=stats, split=rel, convergence=convergent, gate=gate,
                group_manipulation=all(gate.values()), individual_ready=all(
                    (rel[k]["spearman_brown"] or 0) >= .60 for k in ("felt_d","focus_a","priming_a")))


def _calibration_profile(items):
    cell = defaultdict(list)
    for row,value,_ in items:
        cell[row["probe"],int(row["sign"])].append(value)
    if not all(cell[key] for key in product(CAL,SIGNS)):
        return None
    signed = {k:(avg(cell[k,1])-avg(cell[k,-1]))/2 for k in CAL}
    return ([signed[k]-signed["blank"] for k in CAL[:12]]+
            [signed["mid"]-signed["blank"], signed["wash"]-signed["wash0"],
             signed["triple"]-signed["lag00"]])


def _bootstrap(profiles, draws):
    # 各列总是使用同一批索引。时间点彼此相关，重抽单位为人。
    rng = Random(1319601)
    n = len(profiles)
    for _ in range(draws):
        subset = rng.choices(profiles, k=n)
        yield [avg(v) for v in zip(*subset)]


def _mean_profile(profiles):
    return [avg(col) for col in zip(*profiles)]


def calibrate(people, draws=BOOT):
    table, qc = _prepared(people,"calibrate")
    profiles = [v for r in table if (v:=_calibration_profile(r)) is not None]
    n = len(profiles)
    qc.update(complete=n)
    if not n:
        return dict(qc=qc, status="missing_cells", curve_ready=False, two_rate_ready=False)
    mu = _mean_profile(profiles)
    fit = identify(mu[:5],mu[12])
    flexible = identify(mu[:5],mu[12],True)
    direct = from_curve(mu[:12],mu[12])
    anchor, wash, repeat = [estimate([x[i] for x in profiles],.90) for i in (0,13,14)]
    minimum = qc["basic_quality"] and n>=max(MIN_N,.90*len(table))
    gate = dict(coverage=minimum,anchor=above(anchor,.04),
                wash=equivalent(wash,MARGIN),repeat=equivalent(repeat,MARGIN))
    # 非负、固定衰减率的混合不允许单脉冲响应随时间上升。
    # 12 个单侧必要条件校正，仅标记显著违背。未检出不等于证明混合形式。
    shape = []
    for t in range(12):
        vec = [x[t]-(x[t+1] if t<11 else 0.) for x in profiles]
        e = estimate(vec,1-2*ALPHA/12)
        if e["ci"] and e["ci"][1]<0:
            shape.append(t)
    gate["no_detected_shape_violation"] = not shape
    paths, roots, hold = [], [], []
    if n >= MIN_N:
        for x in _bootstrap(profiles,draws):
            alt = from_curve(x[:12],x[12])
            if alt["status"] == "ok":
                paths.append(alt["allocation_contrasts"])
            latent = identify(x[:5],x[12])
            if latent["status"]=="ok":
                f,s = latent["fast"],latent["slow"]
                roots.append((f,s,s-f,*latent["allocation_contrasts"]))
                hold.append(max(abs(x[i]-x[0]*(f**i+s**i)/2) for i in range(3,12)))
    pc = dict(draws=draws if n>=MIN_N else 0, conditional_on_feasible=True,
              direct_feasible=len(paths),rate_feasible=len(roots),
              direct95=[quantiles(z) for z in zip(*paths)],
              rate95=[quantiles(z) for z in zip(*roots)],
              direct_se=[stdev(z) for z in zip(*paths)] if len(paths)>1 else [],
              rate_se=[stdev(z) for z in zip(*roots)][3:] if len(roots)>1 else [],
              held_max_abs_upper95=quantiles(hold,.10)[1] if hold else None)
    def signs(intervals):
        return len(intervals)==3 and all((lo>0 if sign>0 else hi<0)
                                         for (lo,hi),sign in zip(intervals,DIRECTION))
    curve_ready = (all(gate.values()) and direct["status"]=="ok" and len(paths) >= .975*draws
                   and signs(pc["direct95"]))
    rate_ready = (all(gate.values()) and fit["status"]=="ok" and len(roots) >= .975*draws
                  and signs(pc["rate95"][3:]) and pc["held_max_abs_upper95"] < .02)
    return dict(qc=qc, single_pulse=mu[:12], lower_card=mu[12], wash=wash, triple=repeat,
                anchor=anchor, rate_fit=fit, free_fit=flexible, direct=direct,
                bootstrap=pc, gate=gate, shape_violations=shape, curve_ready=curve_ready,
                two_rate_ready=rate_ready)


def decision(raw, corrected, control, cutoff, equiv_cut):
    """三项均须通过。输入为预期方向上原差值和校正值的 (均值,SE) 以及原控制值。"""
    first = all(m > cutoff*se for m,se in raw)
    second = all(m > cutoff*se for m,se in corrected)
    clean = all(abs(m)+equiv_cut*se < MARGIN for m,se in control)
    return first, second, clean, first and second and clean


def _cells(items):
    data = defaultdict(list)
    for row,v,_ in items:
        data[row["probe"],row["card"],row["order"],int(row["sign"])].append(v)
    return data


def _contrasts(means):
    return [[sum(s*(means[k,c,ORDERS[0],s]-means[k,c,ORDERS[1],s])/2
                 for s in SIGNS) for k in LABELS] for c in CARDS]


def _bounds(cells):
    """全计划的确定性最坏情形，缺失可在 [0,1] 任取。仅给均值边界。"""
    from plan131 import BLOCKS
    b = BLOCKS["allocation"]
    lower = {k:sum(cells[k])/b for k in WEIGHTS}
    upper = {k:lower[k]+(b-len(cells[k]))/b for k in WEIGHTS}
    limits = []
    for k,sgn in zip(LABELS,DIRECTION):
        for raw in (True,False):
            lo = hi = 0.
            for card,order,sign in product(CARDS,ORDERS,SIGNS):
                coef = sgn*sign*(1 if order=="spaced" else -1)/2
                if card=="archive":
                    coef *= (0 if raw else -1)
                key = (k,card,order,sign)
                a, bnd = coef*lower[key], coef*upper[key]
                lo += min(a,bnd)
                hi += max(a,bnd)
            limits.append([lo,hi])
    return limits


def _pooled_logit(cells):
    def odds(k):
        hits = sum(sum(row[k]) for row in cells)
        n = sum(len(row[k]) for row in cells)
        return log((hits+.5)/(n-hits+.5))
    return _contrasts({k:odds(k) for k in WEIGHTS})


def main_test(people, role="allocation"):
    require(role in ("allocation","binary"))
    table, qc = _prepared(people,role)
    data = [_cells(items) for items in table]
    valid = [s for s in data if all(len(s[k])>=2 for k in WEIGHTS)]
    n = len(valid)
    qc["complete"] = n
    scores = [_contrasts({k:avg(s[k]) for k in WEIGHTS}) for s in valid]
    est, raw, corrected, control = {}, [], [], []
    bounds = [_bounds(s) for s in data]
    for j, (k, sign) in enumerate(zip(LABELS,DIRECTION)):
        hit = estimate([v[0][j] for v in scores])
        null = estimate([v[1][j] for v in scores],.90)
        diff = estimate([v[0][j]-v[1][j] for v in scores])
        worst = [[avg(row[2*j+i][b] for row in bounds) for b in (0,1)] for i in (0,1)]
        est[k] = dict(live=hit, archive=null, live_minus_archive=diff,
                      signed_missing_bounds=worst)
        if n >= MIN_N:
            raw.append((hit["mean"]*sign,hit["se"]))
            corrected.append((diff["mean"]*sign,diff["se"]))
            control.append((null["mean"],null["se"]))
    if role=="binary":
        # 仅作 Alpha 130 读出对照，人的异质性令边际与条件 logit 不同。
        return dict(qc=qc, risk_contrasts=est, descriptive_pooled_logit_live_archive=(
            _pooled_logit(valid) if n else None), confirmatory=False)
    threshold = critical(n,1-ALPHA/ENDPOINTS) if n>=MIN_N else None
    passed = (decision(raw,corrected,control,threshold,critical(n,.95))
              if n>=MIN_N else (False,)*4)
    quality = qc["basic_quality"] and n>=max(MIN_N,.9*len(table))
    conservative = all(v[0]>0 for obj in est.values() for v in obj["signed_missing_bounds"])
    return dict(qc=qc, allocation=est, cutoff=threshold, equivalent_margin=MARGIN,
                raw_signs=passed[0], adjusted_signs=passed[1], control_equiv=passed[2],
                joint_direction=quality and passed[-1], robust_to_missing_means=conservative)


def compare_forecast(cal, test, which):
    """独立校准组预测正式组的校正差。误差条包括两组不确定性，近似 Wald。
    合成或演练也输出，以便发现量级错误。门槛失败时仅供排错。
    """
    n = min(cal["qc"]["complete"],test["qc"]["complete"])
    if n < MIN_N:
        return dict(status="missing",equivalent=False)
    se = cal["bootstrap"][which+"_se"]
    forecast = cal["direct" if which=="direct" else "rate_fit"]
    if len(se)!=3 or forecast["status"]!="ok":
        return dict(status="unidentified",equivalent=False)
    errors = {}
    for key,mu,sd in zip(LABELS,forecast["allocation_contrasts"],se):
        score = test["allocation"][key]["live_minus_archive"]
        offset = score["mean"]-mu
        w = critical(n,.95)*sqrt(sd**2+score["se"]**2)
        errors[key] = dict(predicted=mu, observed=score["mean"], difference=offset,
                           ci=[offset-w,offset+w])
    return dict(status="approximate",errors=errors,margin=MARGIN,
                equivalent=all(equivalent(e,MARGIN) for e in errors.values()))


def analyze(records, draws=BOOT):
    require(draws >= 100, "at least 100 bootstrap replicates")
    source, groups = group_records(records)
    out = {"source":source}
    if "measure" in groups:
        out["measure"] = measure(groups["measure"])
    if "calibrate" in groups:
        out["calibrate"] = calibrate(groups["calibrate"],draws)
    for k in ("allocation","binary"):
        if k in groups:
            out[k] = main_test(groups[k],k)
    ok = (out.get("measure",{}).get("group_manipulation",False)
          and out.get("allocation",{}).get("joint_direction",False)
          and out.get("allocation",{}).get("robust_to_missing_means",False))
    if "calibrate" in out and "allocation" in out:
        out["forecast"] = {k:compare_forecast(out["calibrate"],out["allocation"],k)
                           for k in ("direct","rate")}
    def compatible(key, ready):
        return (ok and out.get("calibrate",{}).get(ready,False) and
                out.get("forecast",{}).get(key,{}).get("equivalent",False))
    out["checks"] = dict(candidate_source=source=="candidate",
                         direct_sequence_compatible=compatible("direct","curve_ready"),
                         conditional_two_rate_compatible=compatible("rate","two_rate_ready"))
    return out
