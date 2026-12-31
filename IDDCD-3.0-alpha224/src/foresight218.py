"""Timing judgments from the chosen action and signed-off local receipts only.

No simulator or label provider is imported. Each arm has a separate, bounded
time-to-evidence distribution. Skip and launch share a six-tick exclusion window.
"""
from math import exp, log
from benefit217 import HORIZON, LIMIT, clip_p

WINDOW = 6
# Last bin is implicit: no alternate completion in six ticks.
UNCONDITIONAL = (0., .28, .74, .91, .96, .98)
ROUTE = {
    "stay":     (0., 0., .055, .30, .66, .84),
    "near":     (0., .45, .87, .96, .98, .99),
    "far":      (0., .06, .51, .86, .95, .98),
    "frontier": (0., .23, .63, .85, .93, .96),
}
CONSTANT = {"fixed218": .50, "rare218": .10, "eager218": .90}
FADE = .965
INITIAL_RATE = .018
BASE, SLOPE = .24, 60.


def horizon(gaps, rates):
    """Earliest projected severe need under no intake. No access to actual rates."""
    # Evaluate against the threshold directly. ceil((.75-.73)/.01) would
    # otherwise classify a two-tick deadline as three due to binary rounding.
    pairs = tuple(zip(gaps,rates,strict=True))
    return next((n for n in range(2,WINDOW)
                 if any(g+n*v>=.75-1.e-12 for g,v in pairs)),WINDOW)


def chance(net, base):
    """Exploration remains possible in either direction."""
    return clip_p(1./(1.+exp(-log(base/(1.-base))-max(-4.,min(4.,SLOPE*net)))))


def shifted(arm, route, strategy, global_fault):
    return (arm,route), (arm,route,strategy,global_fault)


class Timing218:
    """A bounded arrival model and a shrunk, delayed estimate of net advantage."""
    def __init__(self):
        self.tables = {}
        self.adjustments = {}
        self.pending = {}
        self.until = 0
        self.rate = INITIAL_RATE
        self.credit_price = 0.
        self.invited = self.completed = self.cancelled = 0
        self.authorized = self.natural = self.ontime = self.missing = 0
        self.successes = self.labels = self.started_labels = 0
        self.positive = self.negative = 0
        self.brier = self.base_loss = self.road_loss = self.shift = 0.
        self.last = self.arrival = None

    def _estimate(self, key, prior, strength):
        if key not in self.tables:
            return prior
        n,counts = self.tables[key]
        return tuple((count+strength*prior[i])/(n+strength)
                     for i,count in enumerate(counts))

    def _cdf(self, active, route, strategy, global_fault):
        coarse,fine = shifted(active, route, strategy, global_fault)
        marg = self._estimate(coarse, ROUTE[route], 6.)
        return self._estimate(fine, marg, 7.)

    def _update(self, key, time, weight):
        n,totals = self.tables.get(key,(0.,(0.,)*WINDOW))
        self.tables[key] = (n*FADE+weight,tuple(x*FADE+weight*(time<=i)
                               for i,x in enumerate(totals,1)))

    def _adjust(self, bucket):
        mass,total = self.adjustments.get(bucket,(0.,0.))
        # Accumulate unbiased scores; bound only the policy's use of them.
        return max(-.018,min(.018,total/(mass+32.))),mass

    def proposal(self, *, start, origin, target, deadline, ordinary, route,
                 distance, planned, bid, best, label, strategy, uncertainty,
                 used, mode):
        if (start<=self.until or not 2<=deadline<=WINDOW or target==origin or
            not 1<=distance<=2 or not 0<=used<LIMIT or route not in ROUTE):
            raise ValueError("ineligible timing proposal")
        active_route = "near" if distance==1 else "far"
        g = label=="global"
        cdf = self._cdf(False,route,strategy,g)
        early = self._cdf(True,active_route,strategy,g)
        pool = self._estimate(("pool",),UNCONDITIONAL,4.)
        # Both reaching the current deadline and saving intermediate ticks count.
        difference = early[deadline-1]-cdf[deadline-1]
        saved = sum(early[j]-cdf[j] for j in range(deadline-1))
        timing = .7*difference + .3*saved/(deadline-1)
        urgency = (WINDOW-deadline)/(WINDOW-2)
        gain = self.rate*(.6+.8*urgency)*(.5+.5*uncertainty)*timing
        # Shadow prices are a prior for the controller, never debited from a
        # realized gap a second time. Opportunity is measured in gap units.
        relative = max(0.,best-bid)/max(.05,abs(best),abs(bid))
        extra = max(0,distance-planned)
        route_price = self.rate*(relative+.5*extra)
        reserve = self.credit_price*used/(LIMIT-used)
        opportunity = route_price + reserve
        use_time, use_cost = mode!="no_forecast218", mode!="no_cost218"
        prior = (gain if use_time else 0.)-(opportunity if use_cost else 0.)
        bucket = (label,deadline<=3,timing>.10 if use_time else None,
                  opportunity>.005 if use_cost else None)
        adjustment,mass = self._adjust(bucket)
        net = prior + (adjustment if mode!="no_learning218" else 0.)
        base = BASE
        p0 = CONSTANT.get(mode,chance(prior,base))
        p = CONSTANT.get(mode,chance(net,base))
        return dict(start=start,origin=origin,target=target,ordinary=ordinary,
                    route=route,active_route=active_route,strategy=strategy,label=label,
                    deadline=deadline,cdf=cdf,check_cdf=early,pool=pool,road=ROUTE[route],
                    due=cdf[deadline-1],due_gain=difference,saved=saved,
                    uncertainty=uncertainty,gain=gain,price=self.rate,relative=relative,
                    extra=extra,route_price=route_price,reserve=reserve,opportunity=opportunity,
                    prior=prior,adjustment=adjustment,mass=mass,net=net,bucket=bucket,p0=p0,p=p)

    def open(self, proposal, allocation):
        t = proposal["start"]
        if (t<=self.until or len(self.pending)>=2 or allocation["kind"]!="cross" or
            t!=allocation["start"] or proposal["p"]!=allocation["p"]):
            raise RuntimeError("timing record disagrees with trial")
        decision = dict(proposal,chosen=allocation["chosen"])
        self.pending[t] = dict(plan=decision,first=None,hit=False)
        self.until = t+WINDOW-1
        self.invited += 1
        self.authorized += int(decision["chosen"])
        self.shift += abs(decision["p"]-decision["p0"])
        self.credit_price = .92*self.credit_price+.08*max(0.,decision["net"])
        return decision

    def _arrive(self, case):
        z = case["plan"]
        yes = z["chosen"]
        delay = case["first"] or WINDOW+1
        key = z["active_route"] if yes else z["route"]
        weight = 1./(z["p"] if yes else 1.-z["p"])
        for k in shifted(yes,key,z["strategy"],z["label"]=="global"):
            self._update(k,delay,weight)
        if not yes:
            # The only labels for natural arrival are six settled skip ticks.
            self._update(("pool",),delay,weight)
            self.natural += 1
            self.missing += int(delay>WINDOW)
            self.successes += int(case["hit"])
            h = z["deadline"]
            y = int(delay<=h)
            self.ontime += y
            self.brier += (z["due"]-y)**2
            self.base_loss += (z["pool"][h-1]-y)**2
            self.road_loss += (z["road"][h-1]-y)**2
        else:
            self.started_labels += 1
        self.labels += 1
        self.arrival = dict(start=z["start"],chosen=yes,first=case["first"],
                            successful=case["hit"],ontime=delay<=z["deadline"])

    def receive(self, t, site, complete, hit, relief, settled):
        self.last = self.arrival = None
        self.rate = .97*self.rate+.03*relief
        for n,case in self.pending.items():
            lag = t-n+1
            if lag<=WINDOW:
                if complete and case["first"] is None and site!=case["plan"]["origin"]:
                    case["first"],case["hit"] = lag,hit
                if lag==WINDOW:
                    self._arrive(case)
        if settled is not None:
            self.last = {k:settled[k] for k in ("start","stop","kind","reward","gamma")}
            if settled["kind"]=="cross":
                n = settled["start"]
                z = self.pending.pop(n)["plan"]
                if (t!=n+HORIZON-1 or z["p"]!=settled["p"] or
                    z["chosen"]!=settled["chosen"]):
                    raise RuntimeError("misattributed timing effect")
                m,total = self.adjustments.get(z["bucket"],(0.,0.))
                residual = settled["gamma"]-z["prior"]
                self.adjustments[z["bucket"]] = m*FADE+1.,total*FADE+residual
                self.completed += 1
                self.positive += int(residual>0)
                self.negative += int(residual<0)
                self.last.update(prior=z["prior"],residual=residual)
        if self.invited!=self.completed+len(self.pending)+self.cancelled:
            raise RuntimeError("lost timing trial")

    def cancel(self):
        self.cancelled += len(self.pending)
        self.pending.clear()
        self.last = self.arrival = None

    def report(self):
        return dict(invited=self.invited,authorized=self.authorized,completed=self.completed,
                    cancelled=self.cancelled,pending=len(self.pending),
                    labels=self.labels,natural=self.natural,active_labels=self.started_labels,
                    ontime=self.ontime,missing=self.missing,natural_hits=self.successes,
                    forecast_brier=self.brier/self.natural if self.natural else None,
                    pool_brier=self.base_loss/self.natural if self.natural else None,
                    route_brier=self.road_loss/self.natural if self.natural else None,
                    price=self.rate,credit_price=self.credit_price,
                    probability_shift=self.shift,positive_residual=self.positive,
                    negative_residual=self.negative,arrival_cells=len(self.tables),
                    benefit_cells=len(self.adjustments))
