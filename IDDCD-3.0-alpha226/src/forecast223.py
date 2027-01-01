"""Experimental control variate. Same permission policy, baseline forecast fixed BEFORE draws."""
from collections import deque

from mind223 import Individual223
from rights223 import Rights223,WINDOW,loss


class Baseline:
    """Personal RLS. Never ingest assignments, other policies, calendars or potential outcomes."""
    def __init__(self):
        self.beta=[0.,.40,.05,.05,.05,.05,0.,0.,.30,.10,0.,0.]
        self.cov=[[float(i==j) for j in range(12)] for i in range(12)]
        self.targets=deque(maxlen=WINDOW)
        self.queue=deque()
        self.peaks=deque(maxlen=4)
        self.last=None
        self.prediction=0.
        self.samples=0

    def observe(self,t,d):
        if self.last is not None and t!=self.last+1:
            raise ValueError("forecast requires sequential observations")
        self.last=t
        v=sorted(d,reverse=True)
        m=v[0]
        delta=m-self.peaks[0] if len(self.peaks)==4 else 0.
        self.peaks.append(m)
        x=(1.,*v,m>=.6,m>=.7,m>=.75,m>=1.,v[1]>=.6,delta)
        self.targets.append(loss(d))
        if self.queue and self.queue[0][0]+WINDOW==t:
            _,old=self.queue.popleft()
            self.update(old,sum(self.targets)/WINDOW)
        if t%4==0:
            self.queue.append((t,x))
        self.prediction=max(0.,min(1.,sum(w*u for w,u in zip(self.beta,x,strict=True))))
        return self.prediction

    def update(self,x,target):
        decay=.997
        cov=self.cov
        tmp=[sum(v*b for v,b in zip(row,x)) for row in cov]
        divisor=decay+sum(a*b for a,b in zip(tmp,x))
        error=target-sum(v*b for v,b in zip(self.beta,x))
        for i,u in enumerate(tmp):
            self.beta[i]+=error*u/divisor
            for j in range(i+1):
                cov[j][i]=cov[i][j]=(cov[i][j]-u*tmp[j]/divisor)/decay
        self.samples+=1


class ResidualRights(Rights223):
    def __init__(self,stream):
        super().__init__("adaptive223",stream)
        self.model=Baseline()

    def prepare(self,t,book,lens,gaps,cut):
        self.model.observe(t,gaps)
        super().prepare(t,book,lens,gaps,cut)

    def _open(self,t,gaps,offers):
        prediction=self.model.prediction
        super()._open(t,gaps,offers)
        self.opened["anchor"]=self.block["anchor"]=prediction


class Forecast223(Individual223):
    """Research-only optional policy. Does not replace the locked agent or journal format."""
    def __init__(self,seed=714,*,stream=None,teacher_steps=1024):
        super().__init__(seed,mode="adaptive223",stream=stream,teacher_steps=teacher_steps)

    def _reset222(self):
        super()._reset222()
        self.network222=ResidualRights(self.seed223)
