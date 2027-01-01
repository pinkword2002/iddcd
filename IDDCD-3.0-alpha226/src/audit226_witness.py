"""Constructive ambiguity example, separate from the locked 96-world study.

This is a receipt-level unit example, not a Habitat212 run. It exercises the
duration and version modules. The policy is never passed either hidden map.
Four stations suffice. Both maps have two stations for each of two roles.
"""
from copy import deepcopy
import json

from expiry225 import Quarantine225
from recovery226 import Duration226


def verify(ok, why):
    if not ok:
        raise AssertionError(why)


def update(duration, quarantine, book, step, response=None):
    event = None
    if response is None:
        duration.advance(step)
    else:
        site, role = response
        prev = book.get(site, (None,))[0]
        duration.observe(step, site, prev, role)
        book[site] = role, .4, step-1, 1.
        event = site, prev, role
    quarantine.observe(step, book, event)


def example():
    # X and W start at purpose 0. Y and Z start at 1. All swap after t=22.
    # At t=34 X and Z return in both cases. W and Y return in only one.
    base = dict(X=0, W=0, Y=1, Z=1)
    swapped = {s: 1-v for s, v in base.items()}
    partial = dict(swapped, X=0, Z=1)
    verify(sorted(base.values()) == sorted(swapped.values()) == sorted(partial.values()),
           "different total supply")
    visits = {1: "X", 4: "Y", 11: "X", 23: "X", 34: "X"}
    imagined = []
    for final in (base, partial):
        received = {}
        for t, site in visits.items():
            truth = base if t < 23 else swapped if t < 34 else final
            received[t] = site, truth[site]
        imagined.append(received)
    verify(imagined[0] == imagined[1], "distinguishable before the decision")
    # Only this one visible history, with no map or branch identifier, enters
    # the two policy modules. No decision is conditioned on the true state.
    duration, quarantine, book = Duration226(), Quarantine225(), {}
    for t in range(1, 35):
        update(duration, quarantine, book, t, imagined[0].get(t))
    prior = quarantine.held(34, book, ())
    verify(prior == ("Y",), "wrong version")
    closed = deepcopy(duration)
    chosen, evidence = duration.release(book, prior, False, "adaptive226")
    withheld, diagnostics = closed.release(book, prior, False, "noopen226")
    verify(chosen == ("Y",) and withheld == () and diagnostics == evidence
           and vars(duration) == vars(closed), "different learning before treatment")
    verify(evidence[0][2:] == ("related", 1, 0), "wrong witness count")
    # At t=37 actual contact finally distinguishes the two maps. It is too
    # late to inform the release at the decision following receipt 34.
    outcomes = []
    for final in (base, partial):
        q, g, ledger = deepcopy((duration, quarantine, book))
        for t in (35, 36):
            update(q, g, ledger, t)
        correct = ledger["Y"][0] == final["Y"]
        update(q, g, ledger, 37, ("Y", final["Y"]))
        verify(q.tally["tested"] == 1 and q.tally["error"] == int(not correct),
               "missing or early personal check")
        outcomes.append(dict(correct=correct, receipt=final["Y"], errors=q.tally["error"]))
    verify(outcomes[0]["correct"] and not outcomes[1]["correct"], "ambiguity not realized")
    return dict(observations=imagined[0], decision=35, released=chosen, evidence=evidence,
                first_different_receipt=37, full=outcomes[0], partial=outcomes[1])


if __name__ == "__main__":
    print(json.dumps(example(), sort_keys=True))
