"""Readout for residual evidence. It can abstain; it cannot change actions or reveal a cause."""
from world214 import Individual214


class Residual214:
    """Anytime diagnostic for *conditional* Bernoulli forecasts.

    For a predictable bet b, E[1+b(Y-p)|past,X]=1 under a correct p.
    Mix over start times and four fixed bets. No hidden state enters this test.
    """
    def __init__(self):
        self.n=0
        self.live=[0.]*4
        self.first=None
        self.peak=1.
        self.e=1.
        self.why=None

    def observe(self,p,weather,failed):
        if type(failed) is not bool or type(weather) is not bool or not 0.<=p<=1.:
            raise ValueError("binary observation and probability")
        if self.first is not None:
            return  # preserve the first crossing, no repeated uncharged restarts
        block,i=divmod(self.n,128)
        mass=1./(128*(block+1)*(block+2))
        waiting=1./(block+1)-(i+1)*mass
        direction=1 if weather else -1
        signs=(1,-1,direction,-direction)
        self.live=[(v+mass)*(1.+.85*s*(int(failed)-p)) for v,s in zip(self.live,signs)]
        self.n+=1
        self.e=waiting+sum(self.live)/4
        self.peak=max(self.peak,self.e)
        if self.e>=20:
            self.first=self.n
            self.why=("excess","deficit","weather+","weather-")[self.live.index(max(self.live))]

    def report(self):
        return dict(status="unexplained" if self.first else "no_alarm",
                    first=self.first,at_stop=self.e,peak=self.peak,contrast=self.why)


class Observed214(Individual214):
    """Instrumented release agent. Residual diagnostics are deliberately downstream."""
    def __init__(self,*args,**kwargs):
        super().__init__(*args,**kwargs)
        self.detector=Residual214()

    def enter(self):
        super().enter()
        self.detector=Residual214()

    def receive(self,r):
        current=self.pending
        prior=self.last.get("predicted_failure")
        super().receive(r)
        if prior is not None and not self.locked:
            self.detector.observe(prior,current[0].weather,not any(r.intake))

    def explain(self):
        info=super().explain()
        info["world214"]["residual_check"]=self.detector.report()
        return info
