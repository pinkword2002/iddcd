"""Predeclared Alpha 222 comparisons. No screen, server, LLM or hidden calendar in a subject."""
from argparse import ArgumentParser
from base64 import b64encode
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
from pathlib import Path
from random import Random
from unittest.mock import patch
import json
import zlib

import bench221 as base
from alerts221 import Supplement
from calibrate221 import world
from check218 import require
from data219 import HERE, digest, jsonline, load_rows, save_json, save_rows
from kernel222 import study_id, FILES
from mind222 import Individual222, MODES
from mind221 import Individual221
from physical221 import decode
from rival222 import Rival222
from scenarios221 import SITE, signature, advance
from signals221 import cached

OWN, NATIVE, SHAM, OLD = "adaptive222","native222","sham222","adaptive221"
WARM = 1024
MAIN = (OWN,NATIVE,SHAM,OLD,"local","concurrent","rival222")
ABLATE = ("reverse222","sticky222","nosplit222","nofusion222","solo222","unchecked222")
TRANSFER = ("graft","placebo","blank")
STUDY = {
    "relation":(32210000,32,2240,("pair","cycle","split","relay"),MAIN+ABLATE),
    "guard":(32220000,32,3600,("wide48","single12","stable"),MAIN),
    "duration":(32225000,12,10000,("renewal",),(OWN,NATIVE,OLD,"rival222")),
    "transfer":(32230000,32,2240,("cycle","relay"),TRANSFER)}
LOCK = HERE/"frozen222.json"
DATA = HERE/"runs222.jsonl.gz"
DRAWS, REPS = 32219607, 50000


def contract():
    paths = (*FILES, "bench222.py","plan222.md","run222.py","stats222.py","check222.py",
             "calibrate221.py","alerts221.py","audit221.py","audit_check221.py",
             "signals221.py","physical221.py","stats220.py","bench221.py",
             "definitions/IDDCD-core-designs.md","definitions/IDDCD-six-way-interaction.md")
    return dict(prior=base.frozen(),study=study_id(),protocol=json.loads(jsonline(STUDY)),
                warm=WARM,bootstrap=[DRAWS,REPS],files={p:digest(HERE/p) for p in paths})


def verify_lock():
    require(json.loads(LOCK.read_text())==contract(),"frozen study changed")
    return digest(LOCK)


def specs(groups=None):
    for group,(start,n,steps,cases,arms) in STUDY.items():
        if groups and group not in groups:
            continue
        r = Random("IDDCD/222/research/"+group)
        for i in range(n):
            stream = r.getrandbits(64)
            for case in cases:
                yield group,start+i,case,stream,steps,arms


def make(m, stream, packets=None):
    if m in MODES:
        return Individual222(714,mode=m,stream=stream,teacher_steps=WARM)
    if m in TRANSFER:
        a = Individual222(714,mode=NATIVE,stream=stream,teacher_steps=0)
        if m != "blank":
            a.import222(packets[OWN if m=="graft" else SHAM])
        return a
    if m=="concurrent":
        return Supplement(stream,True)
    if m=="rival222":
        return Rival222(714,stream=stream)
    return base.agent(m,stream)


class Window:
    """Suffix only. Longest streaks start over exactly at the boundary."""
    def __init__(self):
        self.n = self.high = self.mass = self.cap = self.longest = self.single = self.run = 0
        self.serial = [0]*5
        self.fees = self.hits = self.paid = 0
        self.last = self.tail = 0

    def append(self,gaps,hit,charge,action,late):
        self.n += 1
        self.mass += sum(gaps)/5.
        peak = max(gaps)
        self.high += int(peak>=.75)
        self.cap += int(peak>=1.)
        self.run = self.run+1 if peak>=.75 else 0
        self.longest = max(self.run,self.longest)
        for j,v in enumerate(gaps):
            self.serial[j] = self.serial[j]+1 if v>=.75 else 0
            self.single = max(self.single,self.serial[j])
        self.fees += charge
        self.paid += int(action==6)
        self.hits += int(hit)
        if late:
            self.last += int(peak>=.75)
            self.tail += 1

    def report(self):
        return dict(n=self.n,D=self.mass/self.n,S=self.high/self.n,C=self.cap/self.n,
                    L=self.longest,Y=self.single,fees=self.fees,paid=self.paid,hits=self.hits,
                    late=self.last/self.tail)


def trial(k, case, stream, steps, m, packets=None):
    a = make(m,stream,packets)
    member = isinstance(a,Individual222)
    threshold = 0 if m in TRANSFER else WARM
    after, masks, received = Window(),bytearray(),[0,0]
    decision = sha256()
    cut = {}
    packet = {}
    policy = a.decide
    def observe_cut(o,g):
        if member and a.t==threshold:
            cut.update(a.report222())
            packet.update(a.export222())
            require(not a.teacher222 and not cut["raw_labels"] and not a.network222.imitation,
                    "donor left attached")
        return policy(o,g)

    def effect(w,cmd,tokens,segment):
        # Called outside the policy. Evaluation truth can never become feedback.
        if member:
            tr = a._report222
            require(a.t==w.t and tr["start"]==w.t+1, "decision timestamp")
            bits = 0
            for s in tr["mask"]:
                require(a.t>=threshold and s not in a._lens221 and a.wm.service[s][2]+1<a.t,
                        "covered or fresh record")
                bits |= 1<<SITE[s]
                received[int(a.wm.service[s][0]!=w.law[s][0])] += 1
            masks.extend(bits.to_bytes(3,"little"))
            decision.update(repr((w.t,tr["decisions"])).encode())
        r = advance(w,cmd,tokens,segment)
        if r.serial>threshold:
            after.append(r.gaps,any(r.intake),r.expense[0],cmd,r.serial>(threshold+steps)//2)
        return r

    alias = OLD if isinstance(a,Individual221) else "local"
    with patch.object(base,"setup",world),patch.object(base,"agent",return_value=a), \
         patch.object(base,"advance",effect),patch.object(a,"decide",observe_cut):
        result = base.trajectory(k,case,stream,steps,alias)
    require(after.n==steps-threshold,"wrong suffix")
    result["post"] = after.report()
    if member:
        summary = a.report222()
        require(cut and not summary["teacher_live"] and not summary["teacher_rejections"]
                and not summary["raw_labels"] and not cut["votes"]
                and not cut["external_votes"] and summary["peak"]<=20
                and summary["masked"]==sum(received),"supervision, vote or capacity anomaly")
        for key in ("teacher_calls","teacher_labels","teacher_receipts","teacher_positive"):
            require(cut[key]==summary[key],"supervision after cutoff")
        if m==NATIVE or m in TRANSFER:
            require(not summary["teacher_receipts"] and not summary["teacher_labels"],"unexpected tutor")
        if m=="nosplit222":
            require(not summary["differentiated"],"split control failed")
        if m=="nofusion222":
            require(not summary["fused"],"fusion control failed")
        if m=="sticky222":
            require(not summary["revoked"],"withdrawal control failed")
        result.update(network=summary,cut=cut,export=packet,trace=decision.hexdigest(),
                      masks=b64encode(zlib.compress(masks,5)).decode(),
                      masked_valid=received[0],masked_stale=received[1])
    return result


def compare(arms, steps, group, case):
    decoded = {m:decode(a["actions"],steps) for m,a in arms.items()}
    if group!="transfer":
        for m in arms:
            if m in MODES:
                require(decoded[m][:WARM*3]==decoded[OLD][:WARM*3],"unequal warmup",m,case)
            if case=="stable" and m in MODES:
                require(decoded[m]==decoded[OLD] and not arms[m]["network"]["votes"],
                        "unearned structure in stable world")
        if SHAM in arms:
            for m in (SHAM,"reverse222","nosplit222","nofusion222","solo222","unchecked222","sticky222"):
                if m in arms:
                    for key in ("teacher_calls","teacher_labels","teacher_receipts"):
                        require(arms[OWN]["cut"][key]==arms[m]["cut"][key],"exposure mismatch")
            require(arms[OWN]["cut"]["teacher_positive"]==arms[SHAM]["cut"]["teacher_positive"],
                    "not a label permutation")
    elif not arms["graft"]["network"]["imported"]:
        require(decoded["graft"]==decoded["blank"],"empty transplant changed action")


def simulate(spec, packets=None):
    group,k,case,stream,n,modes=spec
    with cached():
        arms={m:trial(k,case,stream,n,m,packets) for m in modes}
    compare(arms,n,group,case)
    return dict(group=group,seed=k,case=case,stream=stream,steps=n,arms=arms,
                calendar=signature(world(k,case,n)[1]),
                source=packets if group=="transfer" else None)


def source_for(rows, k):
    idx=k-STUDY["transfer"][0]+STUDY["relation"][0]
    return {m:rows[idx]["arms"][m]["export"] for m in (OWN,SHAM)}


def file_for(folder,spec):
    group,k,case,*_=spec
    return folder/f"{group}-{k}-{case}.jsonl.gz"


def shard(path, lock, spec):
    rows=load_rows(path)
    a=next(rows)
    require(next(rows,None) is None and a["lock"]==lock and
            tuple(a[key] for key in ("group","seed","case","stream","steps"))==spec[:5]
            and set(a["arms"])==set(spec[5]),"incompatible shard",str(path))
    return a


def work(item):
    spec, folder, lock, packets = item
    p=file_for(folder,spec)
    if p.exists():
        require(shard(p,lock,spec)["source"]==packets,"old transplant")
    else:
        row=simulate(spec,packets)
        save_rows(p,[dict(row,lock=lock)])
    return p.name


def run(folder,workers,out):
    lock=verify_lock()
    folder.mkdir(parents=True,exist_ok=True)
    with ProcessPoolExecutor(max_workers=workers) as pool:
        for groups in (("relation",),("guard","duration"),("transfer",)):
            packets={}
            if groups==("transfer",):
                bank={s[1]:shard(file_for(folder,s),lock,s) for s in specs(("relation",)) if s[2]=="pair"}
                packets={s[1]:source_for(bank,s[1]) for s in specs(groups)}
            jobs=[(s,folder,lock,packets.get(s[1])) for s in specs(groups)]
            for j,name in enumerate(pool.map(work,jobs),1):
                if j%8==0 or j==len(jobs):
                    print(j,len(jobs),name,flush=True)
    require(verify_lock()==lock,"changed during execution")
    save_rows(out,(shard(file_for(folder,s),lock,s) for s in specs()))
    print("archive",digest(out),flush=True)


if __name__=="__main__":
    cli=ArgumentParser()
    cli.add_argument("operation",choices=("freeze","run","smoke"))
    cli.add_argument("--workers",type=int,default=3)
    cli.add_argument("--folder",type=Path,default=HERE/".runtime"/"trials222")
    cli.add_argument("--out",type=Path,default=DATA)
    args=cli.parse_args()
    if args.operation=="freeze":
        if LOCK.exists():
            print(verify_lock())
        else:
            save_json(LOCK,contract())
            print(verify_lock())
    elif args.operation=="run":
        run(args.folder,args.workers,args.out)
    else:
        for case,n in (("cycle",2240),("wide48",3600),("stable",3600)):
            modes=MAIN+ABLATE if case=="cycle" else (OWN,OLD,NATIVE)
            r=simulate(("smoke",32200091,case,79243,n,modes))
            print(case,{m:round(a["post"]["S"],3) for m,a in r["arms"].items()},flush=True)
            if case=="cycle":
                donor={m:r["arms"][m]["export"] for m in (OWN,SHAM)}
                t=simulate(("transfer",32200092,"relay",9282,2240,TRANSFER),donor)
                print("transfer",[a["network"]["imported"] for a in t["arms"].values()],flush=True)
