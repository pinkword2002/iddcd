
"""Predeclared paired-world inference and finite counterfactual information values."""
from collections import Counter
from itertools import combinations
from math import fsum

from audit227_exact import estimate
from .design import (SEEDS, N, LEAD, PARENTS, CHANGES, CASES, FUTURES, ELEVATIONS,
                     CONT, OPEN, ROUNDS, FAMILY, LIMIT, guard)

ALL = PARENTS[1:]+CHANGES
HORIZON = {**{case:OPEN*5 for case in CASES},"overall":OPEN*ROUNDS*3,"continuous":CONT}
ASSUMED = (2,1,1)  # 1/2 stable, 1/4 for each adverse class, a distinct thought experiment


def price(native,alternate):
    """Costs scaled by 16. A positive vote selects the fallback, no other action changes."""
    guard(len(native)==len(alternate)==3 and
          all(type(k) is int and 0<=k<=OPEN for k in (*native,*alternate)),"invalid loss table")
    def total(vec,weight):
        return sum(w*i*k for w,i,k in zip(ASSUMED,weight,vec,strict=True))
    a=total(native,[4,4,4])
    b=total(alternate,[4,4,4])
    result=dict(native=a,fallback=b,blind_min=min(a,b),
                label_min=total(list(map(min,native,alternate)),[4,4,4]))
    for name,q in (("50",2),("75",3),("100",4)):
        positive=[q,4-q,4-q]
        negative=[4-q,q,q]
        yes_a,yes_b=(total(x,positive) for x in (native,alternate))
        no_a,no_b=(total(x,negative) for x in (native,alternate))
        result["gate"+name]=yes_b+no_a
        result["reverse"+name]=yes_a+no_b
        result["table"+name]=min(yes_a,yes_b)+min(no_a,no_b)
    guard(result["blind_min"]==result["table50"]<=result["gate50"]
          and result["label_min"]<=result["table100"]<=result["table75"]<=result["blind_min"]
          and 2*result["gate50"]==a+b and result["table75"]<=result["gate75"],
          "signal cannot hurt an informed optimizer who may ignore it")
    return result


def numerator(window,ref):
    # Precommitted selector, useful also when the loss table is unknown to the user.
    a=window["losses"]["native"]
    b=window["losses"][ref]
    s,p,t=(y-x for x,y in zip(a,b,strict=True))
    return {"independent":2*s-p-t, "native":6*s+p+t, "fallback":-2*s-3*p-3*t}


def test_sample(rows):
    guard([r["seed"] for r in rows]==list(SEEDS),"unexpected sampling frame")
    tables={g:{} for g in FAMILY}
    cache={}

    def add(group,key,vec,den,metric="S"):
        margin=LIMIT[metric] if group=="safety" else None
        code=(tuple(sorted(vec)),den,FAMILY[group],margin,metric=="D")
        if code not in cache:
            cache[code]=estimate(vec,FAMILY[group],den,margin,rounded=metric=="D")
        guard(key not in tables[group],"duplicate test",key)
        tables[group][key]=cache[code]

    def contrast(group,ref,case,metric="S",remove=None):
        def delta(row,z):
            q=row["scores"]
            return q[LEAD][z][metric]-q[ref][z][metric]
        values=[delta(r,case)-(delta(r,remove) if remove else 0) for r in rows]
        den=1 if metric in ("L","Y") else HORIZON[case]*(5 if metric=="D" else 1)
        name=case+("-"+remove if remove else "")+"/"+ref+"/"+metric
        add(group,name,values,den,metric)

    for ref in ALL:
        matched=ref in CHANGES
        contrast("local" if matched else "overall",ref,"overall")
        scenes=CASES if matched else CASES+("continuous",)
        for scene in scenes:
            contrast("local" if matched else "condition",ref,scene)
            for m in LIMIT:
                contrast("safety",ref,scene,m)
        for level in ELEVATIONS:
            for a,b in (("stable","relapse"),("relapse","third")):
                contrast("mutation",ref,level+"."+a,remove=level+"."+b)
        for f in FUTURES:
            contrast("mutation",ref,"persist."+f,remove="relief."+f)
        if matched:
            for comparator in ("independent","native","fallback"):
                diff=[sum(numerator(w,ref)[comparator] for w in r["windows"]) for r in rows]
                add("signal",ref+"/gate75-"+comparator,diff,ROUNDS*OPEN*16)
    guard({k:len(v) for k,v in tables.items()}==FAMILY,"unplanned test count")
    gates=dict(overall=all(t["improved"] for t in tables["overall"].values()),
               all=bool(tables["local"]["overall/all/S"]["improved"]),
               no_harm=not any(t["worse"] for g in ("condition","local") for t in tables[g].values()),
               safety=all(t["passed"] for t in tables["safety"].values()))
    return dict(families=FAMILY,tests=tables,gates=gates,supported=all(gates.values()),
                resampling_outcomes=str(N**N))


def mechanism(rows,ref):
    tariff=Counter()
    counts=Counter()
    examples={}
    for row in rows:
        for j,w in enumerate(row["windows"]):
            costs=price(w["losses"]["native"],w["losses"][ref])
            tariff.update(costs)
            check=numerator(w,ref)
            guard(list(check.values())==[costs["gate75"]-costs[c] for c in ("gate50","native","fallback")],
                  "inconsistent conditional price")
            active=bool(w["trigger"]) or ref=="all"
            counts["windows"]+=1
            counts["active"]+=active
            def record(name):
                counts[name]+=1
                examples.setdefault(name,dict(seed=row["seed"],event=j+1,pressure=w["pressure"],
                                     common=w["common"],trigger=w["trigger"],
                                     losses=[w["losses"]["native"],w["losses"][ref]],
                                     time=w["effects"][ref],reveal=[w["reveal"]["native"],w["reveal"][ref]]))
            a=w["losses"]["native"]
            b=w["losses"][ref]
            gaps=[y-x for x,y in zip(a,b,strict=True)]
            if min(gaps)<0<max(gaps):
                record("opposite_sign")
            if costs["table75"]<costs["blind_min"]:
                record("useful_to_table")
            if costs["gate75"]<costs["blind_min"]:
                record("useful_to_selector")
            if costs["gate75"]>costs["gate50"]:
                record("hurts_selector")
            if costs["table100"]>costs["label_min"]:
                record("binary_insufficient")
            if costs["table75"]==costs["blind_min"] and any(gaps):
                record("irrelevant_to_table_nontie")
            if active and all(k==0 for k in gaps):
                counts["equal_active"]+=1
            for f,k in zip(FUTURES,gaps,strict=True):
                for name,z in zip(("mask","command","role"),w["effects"][ref][f],strict=True):
                    counts["different."+name]+=bool(z)
                counts["naturalBetter"]+=k>0
                counts["naturalWorse"]+=k<0
                counts["equivalent"]+=k==0
            early=False
            for x,y in combinations(range(3),2):
                if gaps[x]*gaps[y]>=0:
                    continue
                f,g=FUTURES[x],FUTURES[y]
                first=min(w["reveal"][arm][f+"/"+g] or OPEN+1 for arm in ("native",ref))
                d=w["effects"][ref][f][1]
                if d and d<=first:
                    guard(d==w["effects"][ref][g][1],"unmatched prior commands")
                    early=True
                    counts["early."+f+"."+g]+=1
            if early:
                record("opposite_early_command")
    used=counts["active"]
    n=counts["windows"]
    # All values below refer to expected severe *ticks*, not model compute or money.
    def per_query(cost):
        return cost/(16*used) if used else None
    expense=dict(table_value=per_query(tariff["blind_min"]-tariff["table75"]),
                 value_over_independent=per_query(tariff["gate50"]-tariff["gate75"]),
                 value_over_best_constant=per_query(min(tariff["native"],tariff["fallback"])-tariff["gate75"]))
    return dict(counts=dict(counts),numerators=dict(tariff),denominator=16*n,
                expected_per_window={k:v/(16*n) for k,v in tariff.items()},
                severe_steps_saved_per_query=expense,examples=examples)


def summary(groups):
    total=Counter()
    reasons=Counter()
    n=0
    records={}
    for row in groups:
        total.update(row["checks"])
        reasons.update(row["observed"])
        n+=row["n"]
    guard(sum(reasons.values())==N*3000,"missing natural decision labels")
    for arm in PARENTS+CHANGES:
        records[arm]={}
        for key in groups[0]["scores"][arm]:
            cells=[r["scores"][arm][key] for r in groups]
            combined=Counter()
            for cell in cells:
                combined.update(cell)
            combined["D"]=fsum(c["D"] for c in cells)
            guard(combined["steps"]==HORIZON[key]*N,"unbalanced denominator")
            # L and Y are sums of world maxima only. No joining distinct windows.
            records[arm][key]=dict(combined)
    return dict(worlds=N,steps=n,counts=dict(total),labels=dict(reasons),totals=records,
                mechanisms={r:mechanism(groups,r) for r in CHANGES},**test_sample(groups))
