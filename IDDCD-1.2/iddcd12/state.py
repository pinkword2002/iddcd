"""One causal, per-option trace shared by the human projection and the simulator."""
from __future__ import annotations
import numpy as np


class Feedback:
    """No outcome is visible before a choice. n agents, k activities."""
    def __init__(self, n, k):
        self.k = k
        self.last = np.full((n, k, 15), .5)
        self.fast = np.full((n, k), .5)
        self.slow = self.fast.copy()
        self.conflict = np.zeros((n, k))
        self.peak = self.fast.copy()
        self.value = self.fast.copy()
        self.affect = np.zeros((n, k))
        self.seen = np.zeros((n, k))
        self.latest = self.fast.copy()

    def update(self, a, y):
        """a=-1 means no feedback. A correction can coexist with a new shortfall."""
        a,y = np.asarray(a),np.asarray(y)
        if a.shape!=self.fast.shape[:1] or y.shape!=a.shape or a.dtype.kind not in 'iu':
            raise ValueError('choice shape')
        if np.any((a < -1)|(a>=self.k)) or not np.isin(y[a>=0],[0,1]).all():
            raise ValueError('invalid feedback')
        idx = np.nonzero(a>=0)[0]
        if not len(idx):
            return
        loc = idx,a[idx]
        h = y[idx].astype(float)
        self.last[loc] = np.concatenate((self.last[loc][:,1:],h[:,None]),axis=1)
        self.latest[loc] = h
        self.seen[loc] += 1
        e = h-self.value[loc]
        # Response to unmet expectation, not a measure of a human need.
        self.conflict[loc] = (1-.55*h)*self.conflict[loc]+.55*np.maximum(-e,0)
        self.affect[loc] += .11*(np.tanh(2.5*e)-self.affect[loc])
        self.value[loc] += .30*e
        self.fast[loc] += .52*(h-self.fast[loc])
        self.slow[loc] += .065*(h-self.slow[loc])
        self.peak[loc] = np.maximum(self.value[loc],.985*self.peak[loc])

    def signals(self):
        # Pre-decision signals. All are functions of feedback already received.
        d = self.conflict/(1+self.conflict)
        gap = np.maximum(self.peak-self.value,0)
        p = self.last.mean(axis=2)
        progress = self.last[:,:,8:].mean(axis=2)-self.last[:,:,:7].mean(axis=2)
        u = 6*np.sqrt(self.value*(1-self.value))/(self.seen+3)
        return dict(competence=p,progress=progress,variation=np.abs(progress),
                    uncertainty=u,trace=d,affect=self.affect.copy(),gap=gap,
                    redirect=(1-self.value)*d,disagree=self.affect*(1-2*self.value))


def interval(x, groups=None, seed=121921, draws=5000):
    """Participant/block-level paired resampling, within observed strata."""
    x = np.asarray(x,float)
    if x.ndim!=1 or not len(x) or not np.isfinite(x).all():
        raise ValueError('nonempty finite vector required')
    groups = np.zeros(len(x),int) if groups is None else np.asarray(groups)
    rng = np.random.default_rng(seed)
    totals = np.zeros(draws)
    for g in np.unique(groups):
        block = x[groups==g]
        totals += rng.choice(block,size=(draws,len(block))).sum(1)
    lo,hi=np.quantile(totals/len(x),[.025,.975])
    return dict(mean=float(x.mean()),low=float(lo),high=float(hi))
