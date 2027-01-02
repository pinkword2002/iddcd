"""Replaceable planning projections. Read the actor's learned map only.

These small simulators compare one plan and an optional second appointment.
The latent habitat, its law, receipts to come and counterfactuals are absent.
The interval is a sensitivity range over planning choices, NOT a confidence set.
"""
from routes224 import preview
from world213 import _routes213
from forecast229 import clip

KINDS=("single","dual")
INDEX={"zero":0,"naive":1,"shrink":2,"adaptive":3}

def losses(gaps,rates,first=None,second=None):
    """Count running unmet and saturated steps in a small deterministic projection."""
    s=c=0
    g=list(gaps)
    for t in range(1,13):
        for i,r in enumerate(rates):
            y=first[2] if first and first[0]==t and i==first[1] else 0.
            if second and second[0]==t and i==second[1]:y+=second[2]
            # Just as in settlement, clamp only after drift AND intake.
            g[i]=min(1.,max(0.,g[i]+r-y))
        s+=max(g)>=.75
        c+=max(g)>=1.
    return s,c/12.


def known_plans(details,old,proposed):
    # Reuse the previous layer's read-only previews. None means a deliberate
    # abstention, not a reason to re-draw or to look up another future.
    table={}
    group=details["group"]
    if group["kind"] not in ("identical","absent"):
        table[frozenset(old)]=group["old"]
        table[frozenset(proposed)]=group["new"]
    for local in details["candidates"]:
        table[frozenset(proposed)]=local["old"]
        table[frozenset(proposed)-{local["site"]}]=local["new"]
    return table


class Projection235:
    def __init__(self,a,o,gaps,lens,rows,comments,settings):
        self.a,self.o,self.gaps,self.lens=a,o,gaps,lens
        self.rows,self.comments,self.cfg=rows,comments,settings
        self.book=a.wm.service
        self.active_paths={}
        self.hypotheses={}
        self.reuse=0
        self.rates=tuple(max(0.,x+y) for x,y in zip(a.goals.forecast(),a.cost220,strict=True))
        self.base=losses(gaps,self.rates)

    def paths(self,site):
        if site not in self.active_paths:
            self.active_paths[site]=_routes213(self.a.net,site,self.a.cap)[0]
        return self.active_paths[site]

    def supply(self,s,h):
        if s not in self.book or h>12:
            return None
        a=self.a
        k,y,stamp,n=self.book[s]
        row=self.rows.get(s)
        current=row["persistent"][0] if row else .87
        if row and row.get("delegate"):
            current=.6*current+.4*row["personal"]
        # A public statement is not a second independent sample.
        current=clip(current+self.comments.get(s,0.),.01,.99)
        if s in self.lens:
            real,alt,diff,show,_=self.lens[s]
            current=diff if show==alt else 1.-diff
            k=show
        if k is None:
            return None
        ready=self.o.ready if h==1 and s==self.o.site else a.t+h-1-stamp>=a.wm.cooldown
        hit,total=a.wm.ability[True]
        success=(hit+1)/(hit+total+2) if ready else .04
        # Unobserved changes during travel and uncertain rechecks only discount.
        trend=(1.-.019*(h-1))
        if row:
            trend*=1-(1-row["persistent"][1]/max(.01,row["persistent"][0]))*(h-1)/12.
        p=clip(current*trend*success,.0,.99)
        spread=(.04 if n>=2 else .11)+.009*(h-1)+(.055 if row else 0.)
        return (h,k,y),current,p,spread

    def standby(self,dest,first,mask):
        candidates=[]
        for site,path in self.paths(dest).items():
            if site==dest or site in mask or not path:
                continue
            h=first[0]+1+len(path)
            z=self.supply(site,h)
            if not z or z[0][1]==first[1]:
                continue
            k=z[0][1]
            rank=z[2]*min(1.,self.gaps[k]+self.rates[k]*h)/h
            candidates.append((rank,site,z))
        return max(candidates,default=(0,None,None),key=lambda x:x[0])[1:]

    def scenario(self,first,second=None):
        if (first,second) not in self.hypotheses:
            self.hypotheses[first,second]=losses(self.gaps,self.rates,first,second)
        return self.hypotheses[first,second]

    def run(self,mask,table):
        a=self.a
        signature=frozenset(mask)
        if signature in table:
            self.reuse+=1
            cached=table[signature]
            if cached is None:return None
            code,dest=cached
            cmd=None if code==-1 else code
        else:
            plan=preview(a,self.o,self.gaps,mask)
            if plan is None:return None
            cmd,dest=plan[0][0],plan[1]
        paths=self.paths(self.o.site)
        if dest not in paths or (cmd is None and dest!=self.o.site):
            return None
        h=1+len(paths[dest])
        # A planner can still explore a masked site. The hidden role must
        # not be read back into its valuation. Use one uniform five-role
        # mixture of the same fixed relief, including a possible useless press.
        masked=dest in mask
        if masked:
            if h>12:return None
            first,now,p,uncert=(h,None,.4),None,.78 if h>1 or self.o.ready else .03,.12
        else:
            z=self.supply(dest,h)
            if z is None:return None
            first,now,p,uncert=z
        standby,second=self.standby(dest,first,mask) if self.cfg["dual"] else (None,None)
        def served(next_hit=None):
            if not masked:
                return self.scenario(first,next_hit)
            trials=[self.scenario((h,k,.4),next_hit) for k in range(5)]
            return tuple(sum(x)/5. for x in zip(*trials,strict=True))
        ok=served()
        if second:
            both=served(second[0])
            backup=self.scenario(None,second[0])
            prob=.62*second[2]
        else:
            both,backup,prob=ok,self.base,0.
        # The alternate supply may be abandoned on replanning. Treat its
        # availability as a scenario weight, not an observed joint probability.
        def value(i,p1,p2):
            y=ok[i]+p2*(both[i]-ok[i])
            n=self.base[i]+p2*(backup[i]-self.base[i])
            return n+p1*(y-n)
        raw=value(0,p,prob)
        cap=value(1,p,prob)
        lo=value(0,min(1.,p+uncert),min(1.,prob*1.30))
        hi=value(0,max(0.,p-uncert),prob*.55)
        key=(bool(a.network222.high),h>=4,bool(self.rows.get(dest)),bool(second))
        f=a.cal229.predict(raw,key)
        point=f[INDEX[self.cfg["learn"]]]
        shift=point-raw
        return dict(cmd=-1 if cmd is None else cmd,eta=h,role=first[1],site=dest,alt=standby,
                    current=now,supply=None if masked else p,backup=prob,masked=masked,cap=cap,raw=raw,forecasts=f,key=key,
                    point=point,lo=clip(lo+shift),hi=clip(hi+shift))
