"""Alpha 176. Exact finite-window reversal example, independent of the deployed gate."""


def proof176():
    """Example decisions use only observable history and permitted current signals."""
    from fractions import Fraction as Q
    from math import comb, log
    from itertools import product

    def require(ok):
        if not ok:
            raise ArithmeticError("proof176 consistency failure")

    zero, one, half = Q(), Q(1), Q(1, 2)
    reliable, weak = Q(49, 50), half
    fee, stop = Q(103, 1000), Q(43, 64)
    gold = (reliable - fee + stop) / 2

    # Balanced concealed change coin. The signal equals the coin with probability a.
    # Once the signal and old group are observed, taking the larger conditional
    # payoff in each of the four cells is equivalent to searching all 16 policies.
    def precursor(a):
        cell = {(signal, group): [zero, zero] for signal, group in product((0, 1), repeat=2)}
        for flip, signal, group in product((0, 1), repeat=3):
            mass = (a if flip == signal else 1-a) / 4
            correctness = reliable if group != flip else weak
            cell[signal, group][0] += mass * stop
            cell[signal, group][1] += mass * (correctness - fee)
        optimal = sum(max(values) for values in cell.values())
        enumerate_value = max(sum(x[j] for x, j in zip(cell.values(), choice))
                              for choice in product((0, 1), repeat=4))
        require(optimal == enumerate_value)
        closed = (max(stop, weak + (reliable-weak)*a - fee)
                  + max(stop, reliable - (reliable-weak)*a - fee)) / 2
        require(closed == optimal)
        return dict(signal_accuracy=float(a), minimum_classification_error=float(1-a),
                    optimal_brier=float(a*(1-a)), best_net=float(optimal),
                    oracle_gap=float(gold-optimal))

    # Markov mass over the current run of failures on the previously reliable side.
    # Skipped trials leave the state unchanged. The alarm state is absorbing and left out.
    def advance(p, q, failure):
        k = len(p)
        nxt = [(1-q)*r for r in p]
        nxt[0] += sum(p)*q*(1-failure)
        for i in range(1, k):
            nxt[i] += p[i-1]*q*failure
        hit = p[-1]*q*failure
        require(sum(nxt)+hit == sum(p))
        return nxt,hit

    # Independent scalar recurrence, conditioning on how many purchases occurred.
    # First run ending at i>k requires no previous run through i-k-1, a success,
    # then k failures. This calculation starts from a zero failure count.
    def run_survival(n,k,q,r):
        s = [one]
        for i in range(1,n+1):
            first = zero if i<k else r**k if i==k else s[i-k-1]*(1-r)*r**k
            s.append(s[-1]-first)
        return sum(comb(n,i)*q**i*(1-q)**(n-i)*v for i,v in enumerate(s))

    baseline, horizon = 128,64
    def alarm(k, take):
        q = take/2
        p = [one]+[zero]*(k-1)
        for _ in range(baseline):
            p,_ = advance(p,q,1-reliable)
        retained = sum(p)
        require(retained == run_survival(baseline,k,q,1-reliable))
        # Carry the real pre-change run forward, conditioning on no earlier alarm.
        p = [x/retained for x in p]
        healthy = p[:]
        hits = []
        area = zero
        for _ in range(horizon):
            area += sum(p)
            p,hit = advance(p,q,1-weak)
            healthy,_ = advance(healthy,q,1-reliable)
            hits.append(hit)
        require(sum(hits)+sum(p) == one)
        require(sum(healthy)*retained == run_survival(baseline+horizon,k,q,1-reliable))
        require(area == sum(i*x for i,x in enumerate(hits,1))+horizon*sum(p))
        # Number of paid high-side checks before alarm or window end.
        return dict(k=k, buy_if_old_high=float(take), false_first_128=float(1-retained),
                    false_next_64_if_stable=float(1-sum(healthy)),
                    power_by_16=float(sum(hits[:16])), power_by_64=float(sum(hits)),
                    miss_by_64=float(sum(p)), restricted_delay=float(area),
                    paid_high_after_change=float(q*area))

    # After a high-side alarm, distinguish full reversal from high-side collapse.
    # Equal priors on these two alternatives. Decline transfer on ties.
    def second_side(m):
        losses, fp, fn = [],zero,zero
        accept = []
        for s in range(m+1):
            flip = reliable**s * (1-reliable)**(m-s)
            fall = weak**s * (1-weak)**(m-s)
            if flip>fall:
                accept.append(s)
                fp += comb(m,s)*fall
            else:
                fn += comb(m,s)*flip
            losses.append(comb(m,s)*min(flip,fall)/2)
        direct = zero
        for xs in product((0,1),repeat=m):
            a,b = one,one
            for bit in xs:
                a *= reliable if bit else 1-reliable
                b *= weak if bit else 1-weak
            direct += min(a,b)/2
        require(direct == sum(losses) == (fp+fn)/2)
        return dict(low_checks=m, accept_from=min(accept) if accept else None,
                    false_swap_if_collapse=float(fp), missed_swap_if_reversed=float(fn),
                    bayes_error=float(direct), mean_tasks_to_collect=2*m,
                    explicit_query_cost=float(m*fee))

    def kl(x,y):
        return x*log(x/y)+(1-x)*log((1-x)/(1-y))
    high_info, low_info = kl(.50,.98),kl(.98,.50)
    need = kl(.90,.01)
    cases = [precursor(a) for a in (half,Q(3,4),one)]
    require(cases[0]["best_net"]==float(stop) and cases[-1]["best_net"]==float(gold))
    return dict(healthy=float(reliable),weak=float(weak),fee=float(fee),defer=float(stop),
                oracle=float(gold),before=cases,baseline=baseline,horizon=horizon,
                alarms=[alarm(k,take) for take in (one,half) for k in (1,2,3,4)],
                confirm=[second_side(m) for m in (0,1,4,8)],
                information=dict(target_power=.90,max_false=.01,nats=need,high=high_info,
                                low=low_info,min_mean_revealed=need/max(high_info,low_info),
                                min_mean_low_vs_collapse=need/low_info))


if __name__ == "__main__":
    import json
    print(json.dumps(proof176(),allow_nan=False,sort_keys=True,indent=2))
