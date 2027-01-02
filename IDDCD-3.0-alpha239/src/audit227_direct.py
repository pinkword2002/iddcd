"""Cold continuous paths without forks, planning probes, or sensor memoization."""
from argparse import ArgumentParser
import gzip
import json
from random import Random

from audit219 import Shock, settle
from audit227_check import (ANCHOR, HERE, MAIN, OLD, PARENTS, PREV, calendar,
                            ensure, signature, step, unpack)
from mind225 import Individual225
from mind226 import Individual226
from prev212 import Habitat212, SITES212
from rival226 import Rival226

SLOTS={s:i for i,s in enumerate(SITES212)}


def bits(sites):
    return sum(1<<SLOTS[s] for s in sites)


def packet(actor, n, code, arm):
    mask=bits(actor._report222["mask"])
    layer=(0,0,mask)
    details=(0,)*9
    if n>=1024 and arm!=ANCHOR:
        layer=tuple(bits(actor._report225[k]) for k in ("hold","new","voted"))
    if n>=1024 and arm in (MAIN,PREV):
        p=actor._report227 if arm==MAIN else actor._report226
        details=tuple(bits(p[k]) for k in ("before","released","legacy","proposed"))
        extras=(0,0,p["rights"],0)
        status=int(p["source"]=="program")
        if arm==MAIN:
            extras=(bits(p["baseline"]),bits(p["offers"]),p["rights"],p["local_rights"])
            status+=16*int(p["reserved"]=="group")+32*int(p["reserved"]=="local")
            if p["trial"]:
                status+=64+128*int(p[p["trial"]]["p"]==.80)
            status+=int(p["high"])*2+int(p["empty"])*4+int(p["eligible"])*8
        details+=extras+(status,)
    return (code,mask,bits(actor._lens221),*layer,*details)


def uninterrupted(seed, key, arm, history):
    if arm==ANCHOR:
        actor=Rival226(714,stream=key,teacher_steps=1024)
    else:
        cls={OLD:Individual225,PREV:Individual226}.get(arm)
        if cls is None:
            from mind227 import Individual227
            cls=Individual227
        actor=cls(714,mode=arm,stream=key,teacher_steps=1024)
    world=Habitat212(seed,"pristine")
    plant,training,events=calendar(seed)
    schedule=list(training)
    archive=list(unpack(history["training"],1024,False))
    for (plan,carry),record in zip(events,history["episodes"],strict=True):
        ensure(carry==record["keep"],"wrong continuation")
        level,role=carry
        closed,futures=plan[level]
        schedule.extend(closed)
        schedule.extend(futures[role])
        q=record["pressures"][level]
        archive.extend(unpack(q["block"],20,arm in (MAIN,PREV)))
        archive.extend(unpack(q["run"][arm]["paths"][role],100,arm in (MAIN,PREV)))
    plant.schedules[0]=schedule
    state=plant.root
    for n,((uses,closed,pressure),row) in enumerate(zip(schedule,archive,strict=True)):
        world.law={s:(uses[k],plant.button[k]-4) for s,k in SLOTS.items()}
        shock=Shock(frozenset(s for s,k in SLOTS.items() if closed>>k&1),
                    None if pressure==5 else pressure)
        read=actor.queries215
        action=actor.decide(world.public,world.gaps)
        tokens=actor.last["tokens"]
        route=("normal","familiar","direct").index(actor.last["route"])
        code=(action+tokens*8+(actor.queries215-read)*4096+actor._view["started"]*8192
              +actor.last["calls"]*16384+route*32768+len(actor.refs)*131072)
        ensure(packet(actor,n,code,arm)==row,"changed direct decision",arm,n+1)
        receipt=settle(world,action,tokens,shock)[0]
        actor.receive(receipt)
        state,served,fill,fee=step(plant,0,n,state,action,tokens)
        ensure((state[0],state[1],fill,fee)==(SLOTS[world.site],receipt.gaps,sum(receipt.intake),
                                             receipt.expense[0])
               and (served<0 or receipt.intake[served]>0) and world.t==actor.t==n+1,
               "physical disagreement",arm,n+1)
    ensure(len(schedule)==2224,"missing steps")
    return len(schedule)


def preview_check():
    """Independent development diagnostic. Compare before/after serializable state."""
    from collections import Counter
    from unittest.mock import patch
    import gain227
    from kernel227 import Individual227
    from state215 import encode_state
    seed=32759001
    rng=Random(32759992)
    rng.getrandbits(64)
    key=rng.getrandbits(64)
    actor=Individual227(714,stream=key,teacher_steps=1024)
    world=Habitat212(seed,"pristine")
    plant,training,events=calendar(seed)
    schedule=list(training)
    for plan,(p,f) in events:
        block,paths=plan[p]
        schedule.extend(block)
        schedule.extend(paths[f])
    counts=Counter()
    underlying=gain227.preview
    def checked(a,o,d,mask):
        original=encode_state(a)
        result=underlying(a,o,d,mask)
        ensure(encode_state(a)==original,"preview changed live state",a.t)
        counts["abstain" if result is None else "scored"]+=1
        return result
    with patch.object(gain227,"preview",checked):
        for j,(uses,closed,pressure) in enumerate(schedule):
            world.law={s:(uses[i],plant.button[i]-4) for s,i in SLOTS.items()}
            shock=Shock(frozenset(s for s,k in SLOTS.items() if closed>>k&1),
                        None if pressure==5 else pressure)
            action=actor.decide(world.public,world.gaps)
            row=actor._report227
            if row:
                applied=row["source"]=="program"
                proposal=row["local"] if row["released"] else row["group"]
                shown=proposal["new" if applied else "old"]
                if shown is not None:
                    first=shown[0]
                    ensure((action in (4,5,6) if first==-1 else first==action),
                           "preview does not match executed command",j+1)
                    counts["command"]+=1
            actor.receive(settle(world,action,actor.last["tokens"],shock)[0])
    ensure(len(schedule)==2224 and counts["command"]>0,"no eligible direct comparison")
    return dict(seed=seed,steps=len(schedule),counts=dict(counts))


def main():
    parser=ArgumentParser(description=__doc__)
    parser.add_argument("--archive",type=type(HERE),default=HERE/"audit227.jsonl.gz")
    parser.add_argument("--preview",action="store_true",help="development world only")
    args=parser.parse_args()
    if args.preview:
        print(json.dumps(preview_check(),sort_keys=True))
        return
    with gzip.open(args.archive,"rt",encoding="utf8") as fp:
        row=json.loads(next(fp))
    key=Random(32759991).getrandbits(64)
    ensure(row["seed"]==32750000 and row["key"]==key
           and row["lock"]==signature(HERE/"audit227_lock.json"),"wrong subject")
    total=sum(uninterrupted(row["seed"],key,arm,row["history"][arm]) for arm in PARENTS)
    print(total,"consecutive decisions matched without forks or probes")


if __name__=="__main__":
    main()
