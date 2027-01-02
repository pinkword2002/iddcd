"""Delayed factual forecast calibration. Only the selected path is graded."""
from collections import deque

def clip(x,l=0.,u=12.):
    return max(l,min(u,x))


class Calibration229:
    """Prediction targets cumulative severe steps over the next 12 settlements.

    Post-selection factual error is identifiable on observed exposures. The
    difference of two predictions is a model contrast, never a causal label.
    """
    def __init__(self):
        self.cells={}
        self.jobs=deque()
        self.events=0
        self.graded=0
        self.errors=[0.]*4
        self.last=None
        self.severe=0
        self.started=-100
        self.applied=0
        self.last_win=None

    def predict(self,raw,key):
        n,total,favor=self.cells.get(key,(0.,0.,0.))
        # Direct residual, ridge shrinkage, and a prequential zero fallback.
        value=total/n if n else 0.
        naive=clip(raw+value)
        shrink=clip(raw+clip(total/(n+12),-1.20,1.20))
        protect=shrink if n>=3.5 and favor>.035*n else raw
        return raw,naive,shrink,protect

    def prepare(self,t,key,forecasts):
        if t-self.started<6:
            return False
        self.jobs.append((t,key,forecasts,self.severe))
        self.applied+=int(forecasts[0]!=forecasts[3])
        self.started=t
        self.events+=1
        if len(self.jobs)>2:
            raise RuntimeError("factual windows must be at least 6 decisions apart")
        return True

    def settle(self,t,y):
        self.severe+=int(y)
        self.last=None
        if not self.jobs or t-self.jobs[0][0]<12:
            return
        start,key,f,previous=self.jobs.popleft()
        if t-start!=12:
            raise RuntimeError("missed forecast deadline")
        s=self.severe-previous
        errors=tuple((x-s)**2 for x in f)
        for i,e in enumerate(errors):
            self.errors[i]+=e
        n,total,favor=self.cells.get(key,(0.,0.,0.))
        self.cells[key]=(.946*n+1,.946*total+clip(s-f[0],-4,4),
                         .946*favor+clip(errors[0]-errors[2],-4,4))
        self.last=(start+1,key,f,s)
        self.graded+=1

    def summary(self):
        return dict(pending=len(self.jobs),started=self.events,graded=self.graded,
                    sse=tuple(self.errors),applied=self.applied,cells=len(self.cells))
