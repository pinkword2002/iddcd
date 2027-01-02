
"""Fresh non-branching controller runs. No navigation probes or sensor memoization."""
from collections import Counter
from hashlib import sha256

from audit219 import Shock, settle
from audit_check221 import step
from data219 import load_rows
from prev212 import Habitat212, SITES212
from .design import DATA, ROOT, LEAD, PARENTS, WARM, WAIT, OPEN, SEEDS, checked, guard, key, seal, store
from .replay import calendar, wire

SITE={s:i for i,s in enumerate(SITES212)}


def bitmap(items):
    return sum(1<<SITE[s] for s in items)


def create(arm,stream,proxy=False):
    from mind226 import Individual226
    from mind227 import Individual227
    from rival226 import Rival226
    from rival227 import Rival227
    from .challenger import Challenger
    options=dict(stream=stream,teacher_steps=WARM)
    if arm==LEAD:
        if proxy:
            from .run import Proxy
            return Proxy(714,**options)
        from mind239 import Individual239
        return Individual239(714,**options)
    if arm in ("witness","anchor","partial"):
        cls={"witness":Rival227,"anchor":Rival226,"partial":Challenger}[arm]
        return cls(714,**options)
    return (Individual226 if arm=="adaptive226" else Individual227)(714,mode=arm,**options)


def tamper(world,chosen,stats):
    """Intervene on unreported inputs and physical alternatives not selected in the archive.

    The public packet was already generated. The other person's hidden state has
    no ground-truth field in this simulator. Flip the unseen would-be testimony
    draw only when no utterance was delivered, and never create a private label.
    """
    s=world.site
    targets=world.edges[s]
    world.edges[s]=tuple(t if i==chosen else s for i,t in enumerate(targets,1))
    stats["other_moves"]+=sum(t!=m for t,m in zip(targets,world.edges[s],strict=True))
    if chosen!=6:
        world.draw[17]=.99 if world.draw[17]<.044 else 0.
        stats["unused_meter"]+=1
    if chosen not in (4,5):
        world.draw[16]=1.-world.draw[16]
        stats["unused_amount"]+=1
    if world.public.text is None and world.draw[10]>=.31:
        world.draw[11]=.99 if world.draw[11]<.18 else 0.
        stats["unreported_B_noise"]+=1
    for site,(role,button) in world.law.items():
        if site!=s:
            world.law[site]=((role+1)%5,button)
            stats["other_site_roles"]+=1
    return s,targets


def uninterrupted(seed,arm,history,*,shadow=False,proxy=False,force=False):
    guard(not force or arm=="rule227" and not shadow,"invalid forced reference")
    actor=create(LEAD if force else arm,key(seed),proxy)
    w=Habitat212(seed,"pristine")
    plant,training,trials=calendar(seed)
    agenda=training.copy()
    records=list(wire(history["prefix"],WARM,False))
    for (level,keep,denied,paths,_),e in zip(trials,history["episodes"],strict=True):
        guard(level==e["pressure"] and e["carry"]==keep,"carry mismatch",arm)
        agenda+=denied+paths[keep]
        records.extend(wire(e["gap"],WAIT,arm==LEAD))
        records.extend(wire(e["branches"]["native"]["paths"][keep],OPEN,arm==LEAD))
    plant.schedules[0]=agenda
    state=plant.root
    digest=sha256()
    stats=Counter()
    for n,((law,blocked,pressure),saved) in enumerate(zip(agenda,records,strict=True)):
        w.law={site:(law[i],plant.button[i]-4) for site,i in SITE.items()}
        weather=Shock(frozenset(s for s,i in SITE.items() if blocked>>i&1),
                      None if pressure==5 else pressure)
        if shadow:
            place,targets=tamper(w,saved[0]&7,stats)
        initial=actor.queries215
        o=w.public
        if n>=WARM and force:
            actor.force_rule_once()
        chosen=actor.decide(o,w.gaps)
        view=actor.perspectives()
        six=view["six"]
        guard(len(six)==6 and six[1] is None and six[5] is None and
              six[2] is o.present and six[3] is (not o.present and not o.trace),
              "unearned private state")
        route=("normal","familiar","direct").index(actor.last["route"])
        cost=actor.last["tokens"]
        code=(chosen+cost*8+(actor.queries215-initial)*4096+actor._view["started"]*8192
              +actor.last["calls"]*16384+route*32768+len(actor.refs)*131072)
        if force and code!=saved[0]:
            return None,dict(matched=n,first_difference="choice_or_accounting")
        guard(code==saved[0],"command changed",n,arm)
        packet=(o,w.gaps,tuple(actor.refs),tuple(actor.focal),six,code)
        receipt=settle(w,chosen,cost,weather)[0]
        if shadow:
            w.edges[place]=targets
        actor.receive(receipt)
        actual=bitmap(actor._report222["mask"])
        rule=actual
        reason=""
        if n>=WARM and arm==LEAD:
            info=actor.trace239
            rule=bitmap(info["rule"])
            guard(actual==bitmap(info["actual"]),"wrong actual hidden set")
            reason=info["reason"]
        if force:
            if n>=WARM:
                info=actor.trace239
                guard(bitmap(info["actual"])==actual==bitmap(info["rule"]),"override mismatch")
            if (actual,bitmap(actor._lens221))!=saved[1:3]:
                return None,dict(matched=n,first_difference="mask_or_lens")
        guard(saved==(code,actual,bitmap(actor._lens221),rule,reason),"mask or routing changed",arm,n)
        state,role,fill,fee=step(plant,0,n,state,chosen,cost)
        guard((state[0],state[1],fill,fee)==(SITE[w.site],receipt.gaps,sum(receipt.intake),
                                            receipt.expense[0]) and
              (role<0 or receipt.intake[role]>0) and w.t==actor.t==n+1,
              "plant disagreement",arm,n)
        digest.update(repr((packet,receipt)).encode("utf-8"))
        stats["steps"]+=1
    guard(stats["steps"]==2224 and (not shadow or len(stats)==6),"missing pulse or intervention")
    return digest.hexdigest(),dict(stats)


def replay(row,*,proxy=False):
    standard={}
    seed=row["seed"]
    for arm in PARENTS:
        standard[arm]=uninterrupted(seed,arm,row["history"][arm],proxy=proxy)
    adverse,counts=uninterrupted(seed,LEAD,row["history"][LEAD],shadow=True,proxy=proxy)
    guard(adverse==standard[LEAD][0],"hidden inputs changed actual public evidence",
          "or unobserved facts affected policy")
    repeated,diagnostic=uninterrupted(seed,"rule227",row["history"]["rule227"],proxy=proxy,force=True)
    if repeated is not None:
        diagnostic=dict(matched=diagnostic["steps"],first_difference=(None if repeated==standard["rule227"][0]
                        else "same_commands_different_internal_references"))
    return dict(forced_rule_diagnostic=diagnostic,seed=seed,normal={k:v[1]["steps"] for k,v in standard.items()},
                altered=counts,matched_public_receipts_and_choices=True)


def main():
    raw=next(load_rows(DATA))
    guard(raw["seed"]==SEEDS.start and raw["key"]==key(raw["seed"]) and raw["lock"]==checked(),
          "wrong experiment")
    out=replay(raw)
    store(ROOT/"direct.json",dict(data=seal(DATA),**out))
    print(out)


if __name__=="__main__":
    main()
