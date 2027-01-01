"""One 12-action intervention, followed under the original 224 policy."""
import argparse
from copy import deepcopy
from random import Random

from check218 import require
from calibrate221 import world
from expiry225 import Quarantine225
from gate225 import nominate,present
from horizon224 import pack
from lab225 import bind,bitmask,collect,contract,monitored,receipt,clone
from mind224 import Individual224
from scenarios221 import SITE

NAME = "factor225"
SCENES = ("pair","cycle","split","relay")
FAMILIES = (("broad",32510000,160),("proposal",32511000,256))
SIZE, CUT, INTERVAL, H = 2240, 1024, 12, 192
ARMS = ("H0","H1","R0","R1")


def check(freeze=False):
    source = ("factor225.py","factor225_plan.md")
    design = dict(cohorts=FAMILIES,n=SIZE,cut=CUT,active=INTERVAL,follow=H,scenes=SCENES,
                  arms=ARMS,draws=50000)
    return bind(NAME,contract(source,design),freeze)


def specs():
    r = Random("225/identification")
    return [(k,SCENES[j%4],r.getrandbits(64),group)
            for group,first,n in FAMILIES for j,k in enumerate(range(first,first+n))]


class Intervention(Individual224):
    """Executed only on isolated copies. No rewards are exchanged across arms."""
    def _navigate(self,o,d):
        if self.t>=self.at+INTERVAL:
            return super()._navigate(o,d)
        g = self.network222
        book = self.wm.service
        lens = self.planning_view()
        high = max(d)>=.75
        nominate(g,self.t,book,lens,d,CUT)
        allowed = g.block["ids"] if g.block and (self.vote or not high) else ()
        hold = self.timer.held(self.t,book,lens,self.fixed) if high and self.protect else ()
        return present(self,o,d,lens,hold,allowed)


def chosen(a,w,q,group):
    """No conditioning on the lottery draw, actual route or treatment benefit."""
    g = a.network222
    if max(w.gaps)<.75 or g.block is not None or not q.watch:
        return None
    lens = a.planning_view()
    fixed = q.snapshot(a.t,a.wm.service,lens)
    if not fixed:
        return None
    if group=="proposal":
        # A read-only dry nomination, not a draw of the two permissions.
        probe = deepcopy(g)
        probe.rights = probe._masks(a.t,True)
        if not probe._offers(a.t,a.wm.service,lens,True):
            return None
    return fixed


def branch(a,w,tools,q,fixed,line,arm):
    b,v = clone(a,w)
    b.__class__ = Intervention
    b.timer,b.fixed,b.at = deepcopy(q),deepcopy(fixed),a.t
    b.vote,b.protect = arm[1]=="1",arm[0]=="H"
    log,marks,ledger = [],[],[]
    offer = None
    for j in range(H):
        if j<INTERVAL:
            pre = b.timer.held(b.t,b.wm.service,b.planning_view(),b.fixed)
            emergency = max(v.gaps)>=.75
        row, event = receipt(b,v,line[b.t],tools)
        log.append(row)
        if j<INTERVAL:
            g = b.network222
            rpt = b._report225
            tr = g.trace
            if j==0 and g.opened:
                offer = {k:g.opened[k] for k in ("ids","p","draws","z","diff")}
            require(rpt["high"]==emergency and set(rpt["hold"])==
                    (set(pre) if b.protect and emergency else set()),"wrong switch")
            require(b.vote or not emergency or not any(
                g.nodes[i].source and m&8 for i,m in tr["rights"] if i in g.nodes),
                "vote leaked")
            require(row[2]==(bitmask(rpt["voted"])|bitmask(rpt["hold"])),"mask")
            marks.append((int(emergency),bitmask(pre),bitmask(rpt["hold"]),
                          bitmask(rpt["voted"]),bitmask(b._lens221),len(rpt["allowed"])))
            b.timer.observe(b.t,b.wm.service,event)
            for k,why in b.timer.last:
                if k in fixed:
                    ledger.append((b.t,SITE[k[0]],k[1],k[2],why))
    return dict(path=pack(log),offer=offer,early=marks,changes=ledger)


def simulate(spec):
    seed,scene,stream,group = spec
    a = Individual224(714,stream=stream)
    q = Quarantine225()
    prior = []
    with monitored() as tools:
        w,parts = world(seed,scene,SIZE)
        line = [part for part in parts for _ in range(part.count)]
        for t in range(SIZE-H+1):
            fixed = chosen(a,w,q,group) if t>=CUT else None
            if fixed:
                versions = [(SITE[s],role,at,begin,due,SITE[origin],old,new)
                            for (s,role,at),(begin,due,origin,old,new) in fixed.items()]
                arms = {arm:branch(a,w,tools,q,fixed,line,arm) for arm in ARMS}
                require(all(z["offer"]==arms["H0"]["offer"] for z in arms.values()),"changed draw")
                require(group=="broad" or arms["H0"]["offer"] is not None,"candidate disappeared")
                return dict(start=t,prior=pack(prior),versions=versions,arms=arms,routes=dict(tools[1]))
            mark,event = receipt(a,w,line[t],tools)
            q.observe(a.t,a.wm.service,event)
            prior.append(mark)
        return dict(start=None,prior=pack(prior),versions=[],arms={},routes=dict(tools[1]))


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("what",choices=("pilot","freeze","run"))
    parser.add_argument("--workers",type=int,default=2)
    args=parser.parse_args()
    if args.what=="pilot":
        for i in range(4):
            z = simulate((32500021+i,SCENES[i],220+i,"proposal" if i%2 else "broad"))
            print(z["start"],len(z["versions"]),[x["early"][0] for x in z["arms"].values()],flush=True)
    elif args.what=="freeze":
        print(check(True))
    else:
        collect(NAME,check(),specs(),simulate,args.workers)
