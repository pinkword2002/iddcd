"""测量方法的外部核查。仅处理 Alpha 130 已使用的公开注意任务。
先按原方案选取 10 次/格，以每格试次顺序前 5 和后 5 分半。
保留三项固定指标，不挑选相关最高的切法。此处没有测量需要、动力或意识层次。
原始资料不随包分发。仅使用研究编号做临时配对，输出不含人员行。
"""
from __future__ import annotations
import csv
from collections import defaultdict
from hashlib import sha256
from pathlib import Path
from random import Random
from statistics import fmean, variance, correlation, covariance
from analyze131 import estimate, quantiles
from drive131 import require

PUBLIC = dict(authors="Grassi, Giofrè, Toffalini, Crotti & Boedker",
              study="Two replications of Raymond, Shapiro, and Arnell (1992), The Attentional Blink",
              doi="https://doi.org/10.6084/m9.figshare.6834353.v1",
              license="https://creativecommons.org/licenses/by/4.0/",
              changes="Alpha 131 在既有筛选后分半、计算信度、按人重抽。原作者未参与本次解释。")
INFO = {
    "ITA":(100,35,13992875,"b482bb6e9555c909eccd8dafe1d11a0a03003fc55e8e92f60191d5a8ad943a09"),
    "UK":(29,15,13992878,"1d33017961fbaffe2db7d1ac2847cf9686fdfe421bc87770adc87927af304513")
}
BOOT = 3000
W1 = [-1.,.5,.5,0.,0.,0.,0.,0.]
W2 = [0.,.5,.5,0.,0.,-1/3,-1/3,-1/3]
WEIGHTS = {"hit":[1/16]*16, "D1":W1+[-x for x in W1], "D2":W2+[-x for x in W2]}


def source(directory,site):
    count,skip,_,digest = INFO[site]
    path=Path(directory)/("ab_"+site+".txt")
    require(sha256(path.read_bytes()).hexdigest()==digest, "unknown public table")
    people=defaultdict(lambda:[[] for _ in range(16)])
    with path.open(encoding="latin1",newline="") as f:
        for row in csv.DictReader(f, delimiter="\t"):
            who = int(row["nsub"])
            if who==skip or row["probe_presence"]!="1" or int(row["lag"])==0:
                continue
            j = int(row["lag"])-1+8*("control","experimental").index(row["condition"])
            people[who][j].append((int(row["trial"]),int(row["rispAC_probe"])))
    require(len(people)==count)
    result=[]
    for cells in people.values():
        row=[]
        for cell in cells:
            require(len(cell)==10 and len({a for a,b in cell})==10,"ten unique observations")
            row.append([b for a,b in sorted(cell)])
        result.append(row)
    return result


def score(table,weight):
    before,after,error=[],[],[]
    for row in table:
        before.append(sum(w*fmean(y[:5]) for w,y in zip(weight,row)))
        after.append(sum(w*fmean(y[5:]) for w,y in zip(weight,row)))
        # 等概率从每格十次中抽五次，给定完整记录，半分数的条件方差。
        error.append(sum(w*w*fmean(y)*(1-fmean(y))/9 for w,y in zip(weight,row)))
    return before,after,error


def reliability(before,after,error):
    full=[(x+y)/2 for x,y in zip(before,after)]
    # 随机分半下期望协方差/期望方差，不是各次 Pearson r 的均值。
    v, e = variance(full),fmean(error)
    r=correlation(before,after)
    return dict(estimate=estimate(full), first=fmean(before),last=fmean(after),
                first_var=variance(before),last_var=variance(after),
                covariance=covariance(before,after),total_var=v,random_split_error=e,
                chronological_r=r, chronological_sb=2*r/(1+r) if r>0 else None,
                random_moment_ratio=(v-e)/(v+e),random_full_fraction=1-e/v)


def analyze_public(directory):
    report=dict(citation=PUBLIC, draws=BOOT, tables={})
    for tag,(n,_,id_,digest) in INFO.items():
        data=source(directory,tag)
        info=dict(n=n,trials=n*160,sha256=digest,url=f"https://ndownloader.figshare.com/files/{id_}")
        rng=Random(13100+n)
        indices=[rng.choices(range(n),k=n) for _ in range(BOOT)]
        for key,w in WEIGHTS.items():
            a,b,e=score(data,w)
            item=reliability(a,b,e)
            corr=[]
            for s in indices:
                x,y=[a[j] for j in s],[b[j] for j in s]
                if max(x)>min(x) and max(y)>min(y):
                    corr.append(correlation(x,y))
            item.update(bootstrap_r95=quantiles(corr),boot_valid=len(corr))
            info[key]=item
        report["tables"][tag]=info
    return report


def audit_public(data):
    require(data["citation"]==PUBLIC and data["draws"]==BOOT)
    for tag,(n,_,_,digest) in INFO.items():
        t=data["tables"][tag]
        require(t["n"]==n and t["sha256"]==digest and t["trials"]==n*160)
        for k in WEIGHTS:
            item=t[k]
            a,b,c=item["first_var"],item["last_var"],item["covariance"]
            require(abs((a+b+2*c)/4-item["total_var"])<1.e-9)
            require(abs(c/(a*b)**.5-item["chronological_r"])<1.e-8)
            require(abs((item["first"]+item["last"])/2-item["estimate"]["mean"])<1.e-9)
            require(abs(1-item["random_split_error"]/item["total_var"]
                        -item["random_full_fraction"])<1.e-8)
    return data
