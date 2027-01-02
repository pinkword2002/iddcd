"""Two verification options from one already compiled public view."""
from benefit217 import LIMIT
from foresight218 import horizon
from routing219 import Route219

FIELDS = (
    "same_destination","same_first_move","frontier","stay","checks_distance",
    "ordinary_distance","second","n_checks","known_origin","known_target","known_ordinary",
    "target_gap","ordinary_gap","origin_gap","target_yield","ordinary_yield","relative_bid",
    "bid","best","target_age","ordinary_age","origin_age","target_misses","ordinary_misses",
    "target_usable","ordinary_usable","target_risk","ordinary_risk","same_need",
    "max_gap","mean_gap","second_gap","high_count","focal_target","focal_ordinary",
    "focal_origin","focal_drift","pressure","focus_uncovered","same_axis","other_reachable",
    "retry_success","repeats","p_global","observations","failed_recent","pool","fast",
    "contrast","universal","known_fraction","used","deadline","due","extra_evidence",
    "saved","opportunity","target_stale","ordinary_stale","target_delivery","ordinary_delivery",
    "target_drift","ordinary_drift","active_cells","origin_pressure","role_overlap",
    "target_history","ordinary_history","target_recent","ordinary_recent")
INDEX = {key:i for i,key in enumerate(FIELDS)}


def features(a,o,d,paths,ranked,idx,best_i,z,second,count):
    """No simulator, future event, schedule, trial length, action coin or seed."""
    frontier,cache,rates,pressure = a._map219
    v,target,_,risk = ranked[idx]
    best,normal,_,other = ranked[best_i]
    target_path = paths[target]
    normal_path = frontier if normal is None else paths[normal]
    focus = max(range(5),key=d.__getitem__)
    def site_fields(s):
        if s is None:
            return None, sum(d)/5., .4, 1., 0., .2, 1., 0., sum(rates)/5., 0., 0.
        u=cache[s]
        kind=u.role
        age=min(1.,(a.t-u.last_hit)/96.)
        gap=d[kind] if kind is not None else sum(d)/5.
        drift=rates[kind] if kind is not None else sum(rates)/5.
        usable=min(u.yield_if_hit,gap+drift*(len(paths[s])+1))
        misses,at=a._run217.get(s,(0,a.t))
        recent=misses*2.**(-(a.t-at)/32.)
        history=sum(1 for _,site,fail in a.scope217.events if site==s and not fail)
        seen=min(1.,(a.t-a.seen.get(s,a.t-96))/96.)
        return (kind,gap,u.yield_if_hit,age,recent,usable,seen,u.prior_hit,drift,history,
                sum(1 for t,site,_ in a.scope217.events if a.t-t<10 and site==s))
    j,g,y,age,m,u,seen,q,dr,his,rc = site_fields(target)
    l,h,f,ago,n,r,before,p,ds,prev,rep = site_fields(normal)
    k,origin_gap,_,origin_age,*_ = site_fields(o.site)
    roles=[cache[s].role for _,s,_,_ in ranked if s is not None]
    sc=a._view["scope"]
    ax=a._trace["axis"]
    result=(
        normal==target,bool(normal_path) and normal_path[0]==target_path[0],normal is None,
        normal==o.site,len(target_path),len(normal_path),second,count,
        k is not None,j is not None,l is not None,g,h,origin_gap,y,f,z["relative"],
        v,best,age,ago,origin_age,m,n,u,r,risk,other or 0.,j is not None and j==l,
        max(d),sum(d)/5.,sorted(d)[-2],sum(x>=.75 for x in d),j==focus,l==focus,k==focus,
        rates[focus],pressure[focus],focus not in roles,ax is not None and o.site[ax]==target[ax],
        sum(role==focus for role in roles),a.retry_estimate(),a._run217.get(o.site,(1,0))[0],
        sc["p_global"],sc["observed"],sc["failed_sites"],a.reg.pool[0]/a.reg.pool[1],
        a.reg.fast,z["strategy"]=="contrast",z["strategy"]=="common",
        sum(role is not None for role in roles)/len(roles),len(a.benefit.cross_ticks),
        z["deadline"],z["due"],z["due_gain"],z["saved"],z["opportunity"],seen,before,
        q,p,dr,ds,len(paths),pressure[k] if k is not None else 0.,
        j is not None and j==k,his,prev,rc,rep)
    if len(result)!=len(FIELDS):
        raise RuntimeError("missing pre-assignment feature")
    return tuple(map(float,result))


class Offers219(Route219):
    """Preserve the 218 eligibility, commitments, arms and delay contract."""
    def _navigate(self,o,d):
        self._choice219=None
        return super()._navigate(o,d)

    def _redirect217(self,o,d,paths,ranked,local):
        if self.locked or self.arm=="passive219":
            return None
        if self._commit217:
            return super()._redirect217(o,d,paths,ranked,local)
        t=self.t+1
        if (t<=self.timing218.until or self._recent217!=(self.t,o.site)
                or not o.ready or len(self.benefit.cross_ticks)>=LIMIT):
            return None
        bids=[]
        for i,(v,s,_,_) in enumerate(ranked):
            if s is None or s==o.site or len(paths[s])>2:
                continue
            fresh=not any(s==site and self.t-k<10 for k,site,_ in self.scope217.events)
            bids.append((v*(1. if len(paths[s])==1 else .88)+.04*fresh,i))
        if not bids:
            return None
        bids.sort(reverse=True)
        best_i=max(range(len(ranked)),key=lambda j:ranked[j][0])
        best,normal,_,_=ranked[best_i]
        planned=1 if normal is None else len(paths[normal])
        route=("frontier" if normal is None else "stay" if not planned else
               "near" if planned==1 else "far")
        view=self._view
        g,label=view["scope"]["p_global"],view["used"]
        h=horizon(d,self.goals.forecast())
        options=[]
        for pos,(_,i) in enumerate(bids[:2]):
            v,s,_,_=ranked[i]
            p=self.timing218.proposal(start=t,origin=o.site,target=s,deadline=h,
                ordinary=normal,route=route,distance=len(paths[s]),planned=planned,
                bid=v,best=best,label=label,strategy=self._trace["strategy"],
                uncertainty=4.*g*(1.-g),used=len(self.benefit.cross_ticks),mode="adaptive218")
            x=features(self,o,d,paths,ranked,i,best_i,p,pos,len(bids))
            options.append((p,x))
        # All options and predictions must be fixed before the only random assignment.
        ix,decision=self._select219(options)
        p,_=options[ix]
        target=p["target"]
        if not (0<=ix<len(options) and .1<=decision["p"]<=.9 and decision["start"]==t):
            raise RuntimeError("bad verification bid")
        proposal=dict(p,p=decision["p"],p0=decision["p0"])
        offer=self.benefit.assign(t,("cross",label,h<=3),sum(d)/5.,proposal["p"],
                                  mode="prior217",intervention=self._forced217)
        self._choice218=self.timing218.open(proposal,offer)
        launch=offer["chosen"]
        self._choice219=dict(decision,chosen=launch)
        self._enroll219(self._choice219)
        view.update(offer=offer,reason="cross" if launch else "passive",origin=o.site,
                    target=target,started=launch)
        if not launch:
            return None
        count=self._run217.get(o.site,(1,0))[0]
        self.hold[o.site]=max(self.hold.get(o.site,0),self.t+self._pause(label,count))
        self._commit217=dict(start=t,origin=o.site,target=target,moves=len(paths[target]))
        view["active"]=t
        return bids[ix][1]

    def _enroll219(self,decision):
        pass
