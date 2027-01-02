"""Two isolated forward-only research rivals. Never registered in the default kernel."""
from belief221 import proximity
from mind221 import Individual221

PRIMARY="adaptive221"
POOLED="pooled"
CONDITIONAL="conditional"
CALIBRATE=(PRIMARY,POOLED,CONDITIONAL)
ZERO=(0.,0.,0.)


def label(ep,s,time,contacts):
    """All features are determined before a receipt or a branch choice."""
    elapsed=time-ep.begin
    group=(ep.context,ep.base[s]==ep.pair[0],0 if elapsed<=12 else 1 if elapsed<=48 else 2)
    recent=max(((t,key,x) for key,(t,x) in ep.signals.items() if key!=ep.first),
               default=None)
    if recent is None:
        return group,0
    _,w,changed=recent
    return group,1+int(changed)*2+int(proximity(contacts,w,s)>0.)


def shrink(p,counts):
    n=6.+sum(counts)
    return ((6.*(1.-p)+counts[0])/n,(6.*p+counts[1])/n,counts[2]/n)


class Rates221:
    def __init__(self):
        self.cells={}
        self.n=0
        self.third=0
        self.loss=[0.,0.,0.]
        self.interim=0
        self.masks=0
        self.bound=0

    def weights(self,key):
        group,x=key
        pool=self.cells.get(group)
        if not pool:
            return ZERO,ZERO
        same=pool[x]
        joined=tuple(sum(r[j] for r in pool) for j in range(3))
        conditional=tuple(.25*v+.75*u for v,u in zip(joined,same))
        return joined,conditional

    def settle(self,key,predictions,outcome):
        group,x=key
        table=self.cells.get(group,(ZERO,)*5)
        self.cells[group]=tuple(tuple(.96*val+int(i==x and j==outcome) for j,val in enumerate(q))
                                for i,q in enumerate(table))
        for i,probs in enumerate(predictions):
            self.loss[i]+=.5*sum((v-(j==outcome))**2 for j,v in enumerate(probs))
        self.n+=1
        self.third+=outcome==2
        self.bound=max(self.bound,5*len(self.cells))
        if self.bound>60:
            raise AssertionError("unbounded statistics")

    def results(self):
        return dict(n=self.n,third=self.third,loss=self.loss,forecasts=self.interim,
                    adjusted=self.masks,slots=self.bound)


class Calibrated221(Individual221):
    """Retain 221 access, intervention and receipts. Only change unseen uses."""
    def __init__(self,variant,stream):
        if variant not in CALIBRATE:
            raise ValueError("unknown forecast table")
        super().__init__(714,mode=PRIMARY,stream=stream)
        self.variant=variant
        self.frequencies=Rates221()
        self._pred={}
        self._rank=False

    def planning_view(self):
        self._pred={}
        lens=super().planning_view()
        if not lens:
            return lens
        ep=self.field221.occasion
        present=self._spatial(self.t+1)
        lo,hi=self.params221[:2]
        for s,(old,alt,p,shown,revert) in lens.items():
            if s in ep.signals or revert:
                continue
            key=label(ep,s,self.t+1,self.field221.contacts)
            pooled,local=self.frequencies.weights(key)
            risk=super()._risk221(s,present,False)
            scores=((1.-risk,risk,0.),shrink(risk,pooled),shrink(risk,local))
            weights=pooled if self.variant==POOLED else local
            self._pred[s]=(key,scores,old,alt,weights)
            self.frequencies.interim+=1
            if self.variant==PRIMARY:
                continue
            keep,change,other=shrink(p,weights)
            revised=old if keep>1.-lo else alt if change>=hi else None
            self.frequencies.masks+=revised!=shown
            lens[s]=(old,alt,1.-keep,revised,revert)
        return lens

    def _risk221(self,site,weights,revert):
        p=super()._risk221(site,weights,revert)
        if not self._rank or self.variant==PRIMARY or site not in self._pred:
            return p
        keep,change,other=shrink(p,self._pred[site][-1])
        actual,alt,_,shown,_=self._lens221[site]
        # Parent multiplies the directed premium by its own error discount.
        # It uses 1-p when the displayed role has already been transposed.
        return change if shown==alt else 1.-keep

    def _relief219(self,*args):
        self._rank=True
        try:
            return super()._relief219(*args)
        finally:
            self._rank=False

    def receive(self,r):
        before=self._pred.get(self.pending[0].site) if self.pending else None
        super().receive(r)
        if before and not self.locked and any(r.intake):
            key,scores,old,alt,_=before
            got=r.intake.index(max(r.intake))
            self.frequencies.settle(key,scores,0 if old==got else 1 if alt==got else 2)
        self._pred={}

