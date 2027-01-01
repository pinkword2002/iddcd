"""IDDCD 219. Select a feasible action by predicted relief, not receipt count.

The frozen predictor estimates simulated paired outcomes. Online adaptation
only sees a selected action's real observations, probability and net return.
"""
from copy import deepcopy
from math import exp
from benefit217 import effect,HORIZON
from offer219 import Offers219
from predict219 import predict,stratum,prior
from regulator216 import clip

MODES=("adaptive219","passive219","legacy219","fixed219","info219",
       "first219","offline219","routeoff219")
# Read once per controller, independently of scene and run duration.
SCHEDULE=(0.006,0.65,300.0)
FADE=.975
STRENGTH=140.

def price(value,weight):
    """Positive units are lower future deficits. Focus and severe are guard terms."""
    return value["gain"]+weight*(.20*value["severe"]+.10*value["focus"])

def chance(score,change,policy):
    threshold,_,slope=policy
    return clip(.1+.8*change/(1.+exp(-clip((score-threshold)*slope,-24.,24.))),.1,.9)

class Feedback219:
    def __init__(self):
        self.cells={}
        self.pending={}
        self.last=None
        self.invited=self.selected=self.alternative=self.completed=self.cancelled=0
        self.authorized=self.second_started=0
        self.shift=self.scores=self.estimated=self.actual=0.

    def offer(self,decision):
        n=decision["start"]
        if len(self.pending)>=2 or n in self.pending:
            raise RuntimeError("invalid assignment overlap")
        self.pending[n]={k:decision[k] for k in ("start","p","chosen","gain","raw",
                "mid","stratum","p_change","m0","m1")}
        self.invited+=1
        self.authorized+=int(decision["chosen"])
        self.alternative+=int(decision["count"]==2)
        self.selected+=decision["index"]
        self.second_started+=decision["index"]*int(decision["chosen"])
        self.shift+=abs(decision["p"]-decision["p0"])

    def forecast(self,x,enable):
        v=predict(x)
        key=stratum(x)
        mass,total=self.cells.get(key,(0.,0.))
        change=v["p_change"]
        # Shrink the online residual when a check is unlikely to alter actions.
        u=change*clip(total/(mass+STRENGTH),-.012,.012) if enable else 0.
        v.update(gain=v["raw"]+u,correction=u,mass=mass,stratum=key,
                 m0=v["mid"]-.5*v["raw"],m1=v["mid"]+.5*v["raw"])
        return v

    def receive(self,t,label):
        self.last=None
        if label is not None and label["kind"]=="cross":
            n=label["start"]
            v=self.pending.pop(n)
            if (n+HORIZON-1!=t or label["chosen"]!=v["chosen"] or label["p"]!=v["p"]):
                raise RuntimeError("assignment/return mismatch")
            q=effect(v["chosen"],v["p"],label["reward"],v["m1"],v["m0"])
            key=v["stratum"]
            mass,total=self.cells.get(key,(0.,0.))
            self.cells[key]=(FADE*mass+1.,FADE*total+q-v["raw"])
            self.last=dict(start=n,stop=t,chosen=v["chosen"],reward=label["reward"],
                           score=q,prediction=v["gain"],error=q-v["raw"])
            self.completed+=1
            self.scores+=q
            self.estimated+=v["gain"]
            self.actual+=label["reward"]
        if self.invited!=self.completed+len(self.pending)+self.cancelled:
            raise RuntimeError("lost outcome")

    def cancel(self):
        self.cancelled+=len(self.pending)
        self.pending.clear()
        self.last=None

    def report(self):
        return dict(invited=self.invited,authorized=self.authorized,alternatives=self.alternative,
                    second=self.selected,second_authorized=self.second_started,
                    completed=self.completed,cancelled=self.cancelled,pending=len(self.pending),
                    cells=len(self.cells),probability_shift=self.shift,
                    predicted=self.estimated/self.completed if self.completed else None,
                    aipw=self.scores/self.completed if self.completed else None,
                    observed_return=self.actual/self.completed if self.completed else None)


class Individual219(Offers219):
    def __init__(self,seed=714,mode="adaptive219",*,stream=None,**kwargs):
        if mode not in MODES:
            raise ValueError("unknown 219 policy")
        super().__init__(seed,"adaptive218",stream=stream,**kwargs)
        self.arm=mode
        self.settings=((1.,0.,0.,0.) if mode=="routeoff219" else tuple(prior()["route"]))
        self.schedule=SCHEDULE
        self._reset219()

    def _reset219(self):
        self.feedback219=Feedback219()
        self._choice219=None
        self._map219=None

    def enter(self):
        super().enter()
        self._reset219()

    def freeze(self):
        super().freeze()
        self.feedback219.cancel()
        self._choice219=None

    @property
    def trace219(self):
        return deepcopy(dict(decision=self._choice219,last=self.feedback219.last))

    def progress219(self):
        return self.feedback219.report()

    def _select219(self,options):
        mode=self.arm
        candidates=[]
        for ix,(z,x) in enumerate(options):
            f=self.feedback219.forecast(x,mode!="offline219")
            h=z["deadline"]
            timing=.7*z["due_gain"]+.3*z["saved"]/(h-1)
            value=price(f,self.schedule[1])
            f.update(start=z["start"],target=z["target"],index=ix,count=len(options),
                     score=value,information=timing,legacy_prior=z["prior"])
            candidates.append(f)
        if mode in ("legacy219","first219"):
            best=0
        else:
            basis="information" if mode=="info219" else "score"
            best=max(range(len(candidates)),key=lambda i:candidates[i][basis])
        winner=candidates[best]
        p0=chance(winner["score"]-winner["correction"],winner["p_change"],self.schedule)
        p=chance(winner["score"],winner["p_change"],self.schedule)
        if mode=="legacy219":
            p0,p=options[0][0]["p0"],options[0][0]["p"]
        elif mode=="fixed219":
            p=p0=.5
        elif mode=="info219":
            p=p0=.1+.8*clip(2.*winner["information"])
        alternatives=tuple({k:v[k] for k in ("target","p_change","gain","score","information")}
                           for v in candidates)
        return best,dict(winner,p=p,p0=p0,options=alternatives)

    def _enroll219(self,decision):
        self.feedback219.offer(decision)

    def receive(self,r):
        super().receive(r)
        if not self.locked:
            self.feedback219.receive(self.t,self.benefit.last)

    def explain(self):
        body=super().explain()
        body.update(version="IDDCD 3.0 Alpha 219",decision219=self.trace219,
                    progress219=self.progress219())
        return body
