"""Credit for a *random permission*, with optional public-history coarsening.

All outcomes come from the one executed trajectory. There are at most two
assignments in a 12-action block. The 48-action return includes the first 12.
"""
from math import exp, prod
from rights223 import WINDOW, loss

LONG = 4 * WINDOW
POLICIES = ("adaptive224", "native224", "sham224", "reverse224",
            "raw224", "short224", "nopair224", "noveto224", "fixed224",
            "norisk224", "nograde224", "predict224", "quiet224", "fixedprob224", "oldmap224")


def logistic(x):
    return 1. / (1. + exp(-max(-12., min(12., x))))


def code(bits):
    return sum(int(z) << j for j,z in enumerate(bits))


def experiment(p, match):
    """E[HT weight | indistinguishable history], and probability of this class.

    The posterior mean can be computed without simulating a single alternative
    receipt. Use the same weights for both horizons only if subsequent learning
    does not depend on which hidden draw in the class was taken.
    """
    n = len(p)
    if (n not in (1,2) or not all(.15 <= q <= .80 for q in p)
            or not match or tuple(sorted(set(match))) != tuple(match)
            or any(type(k) is not int or not 0 <= k < 1 << n for k in match)):
        raise ValueError("invalid authorization or response class")
    if len(match) == 1 << n:
        return (0.,)*n, (0. if n == 2 else None), 1.
    mass = 0.
    numerator = [0.] * n
    both = 0
    for k in match:
        sign = tuple(1 if k & (1 << j) else -1 for j in range(n))
        q = tuple(x if s == 1 else 1.-x for s,x in zip(sign,p,strict=True))
        mass += prod(q)
        for j in range(n):
            numerator[j] += sign[j]*(q[1-j] if n == 2 else 1.)
        both += prod(sign)
    return (tuple(x/mass for x in numerator),
            both/mass if n == 2 else None, mass)


def settle_credit(p, match, baseline, observed):
    if not (0 <= baseline <= 1. and 0 <= observed <= 1.):
        raise ValueError("need outcome outside unit scale")
    weights, interaction, mass = experiment(p, match)
    change = baseline - observed
    return dict(credit=tuple(u*change for u in weights),
                synergy=None if interaction is None else interaction*change,
                mass=mass, mean=observed, anchor=baseline)


class Prospective224:
    """Two personal forecasts, frozen before the decision lottery.

    Eight bins share a decaying average by current need pressure and by the
    second largest gap. Features come from measured personal gaps only. The
    forecast is a control variate, never a replacement for an observed outcome.
    """
    def __init__(self):
        self.recent = ()
        self.cells = {}
        self.last = None
        self.forecast = (0.,0.)

    def observe(self, t, gaps):
        if self.last is not None and t != self.last + 1:
            raise ValueError("forecast time must be sequential")
        self.last = t
        peak, second = sorted(gaps,reverse=True)[:2]
        key = int(peak >= .38)+int(peak >= .55)+int(peak >= .70)+4*int(second >= .40)
        now = loss(gaps)
        buf = self.recent
        estimates = []
        for span in (WINDOW,LONG):
            if len(buf) >= span and (t-span)%4 == 0:
                origin = buf[-span][0]
                # post-decision losses t-span+1 through t, current state included
                actual = (sum(x[1] for x in buf[-span+1:])+now)/span
                n,v = self.cells.get((span,origin),(0.,0.))
                self.cells[span,origin] = (.975*n+1.,.975*v+actual)
            n,v = self.cells.get((span,key),(0.,0.))
            estimates.append((v+4.*now)/(n+4.))
        self.forecast = tuple(estimates)
        self.recent = (*buf[-(LONG-1):], (key,now))
        return self.forecast
