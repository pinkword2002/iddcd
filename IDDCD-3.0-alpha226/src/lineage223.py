"""Post hoc audit of evidence behind the development (G) heuristic.

Replay the frozen relation arm. Only count observations, never change the policy.
A child can be assessed without being eligible to make a proposal or vote.
"""
from argparse import ArgumentParser
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
from pathlib import Path
from unittest.mock import patch
import json

import audit_rights223 as trace
from data219 import HERE, digest, save_json, load_rows, jsonline

SCENES = ("pair", "cycle", "split", "relay")
N = 2240


def classify(p, parent, x):
    """A parent outside its region uses the keep fallback."""
    parent_id, regions, sign = parent
    base = sign if trace.match(regions, x) else 0
    if p.operation == "differentiated":
        trace.require(trace.match(regions, x), "child outside its original parent")
        family = "split_same" if p.sign == sign else "split_opposite"
    else:
        trace.require(p.operation == "fused" and p.sign == sign, "wrong fusion")
        family = "fusion_suspend" if p.sign else "fusion_keep"
    return parent_id, family, base != p.sign


class Monitor(trace.Audit):
    def __init__(self, stream):
        super().__init__(stream)
        self.history = defaultdict(set)
        self.summary = defaultdict(Counter)

    def grade(self, t, x, y, rights):
        events = defaultdict(list)
        for i,p in self.nodes.items():
            if not trace.match(p.clauses,x):
                continue
            for parent in self.measures[i].birth:
                if parent[0] not in self.nodes:
                    continue
                j,family,informative = classify(p,parent,x)
                proposed = bool(rights[i] & 4) and trace.match(trace.terms(p),x)
                vote = proposed and bool(rights[i] & 8)
                events[j].append((informative, proposed, vote))
                phase = self.key(j,t)
                self.summary[phase][family] += 1
                self.summary[phase][family+"_contrasts"] += informative
                if informative:
                    self.history[j].add("comparison")
                    if proposed:
                        self.history[j].add("proposed")
                    if vote:
                        self.history[j].add("vote")
        # Run the unmodified permission reconstruction and observe which parents it pauses.
        super().grade(t, x, y, rights)
        for j, data in events.items():
            row = self.summary[self.key(j,t)]
            row["parent_receipts"] += 1
            if not any(d[0] for d in data):
                row["all_identical_predictions"] += 1
            else:
                row["contrasts"] += 1
                row["with_proposal"] += any(d[0] and d[1] for d in data)
                row["with_vote"] += any(d[0] and d[2] for d in data)
            if self.measures[j].rest == t+96:
                trace.require("comparison" in self.history[j],"pause without loss difference")
                row["stops"] += 1
                row["no_eligible_proposal_at_any_contrast"] += "proposed" not in self.history[j]
                row["no_vote_right_at_any_contrast"] += "vote" not in self.history[j]
                self.history[j].clear()

    def key(self, j, t):
        return ("external" if self.nodes[j].source else "personal") + ("_early" if t<=1024 else "_late")


def measure(row):
    item = row["arms"]["adaptive223"]
    k,scene = row["seed"],row["case"]
    trace.require(row["steps"] == N and scene in SCENES, "wrong sample")
    m = Monitor(row["stream"])
    with patch.object(trace, "Audit", return_value=m):
        trace.replay(k,scene,N,row["stream"],item)
    for part,column in (("development_checks","parent_receipts"),("development_stops","stops")):
        trace.require(item["summary"][part]==sum(x[column] for x in m.summary.values()),part)
    trace.require(item["summary"]["development_help"]+item["summary"]["development_harm"] ==
                  sum(x["contrasts"] for x in m.summary.values()), "cancellation or missing contrast")
    return (k,scene),dict(m.summary)


def run(items, workers):
    totals=defaultdict(Counter)
    keys=set()
    h=sha256()
    def feed():
        for r in items:
            if r["group"]=="relation":
                h.update(jsonline(r).encode())
                yield r
    with ProcessPoolExecutor(workers) as pool:
        for key,stats in pool.map(measure,feed()):
            trace.require(key not in keys, "repeated trajectory")
            keys.add(key)
            for m,v in stats.items():
                totals[m].update(v)
            if len(keys)%40==0:
                print("lineages",len(keys),flush=True)
    trace.require(keys=={(i,c) for i in range(32310000,32310040) for c in SCENES},"missing trajectory")
    result=Counter()
    for v in totals.values():
        result.update(v)
    trace.require(result["parent_receipts"]==result["all_identical_predictions"]+result["contrasts"]
                  and not result["split_same_contrasts"] and not result["fusion_keep_contrasts"],"accounting")
    return dict(source=digest(Path(__file__)),trace=digest(HERE/"audit_rights223.py"),
                rel=h.hexdigest(),trajectories=len(keys),steps=N*len(keys),
                breakdown={k:dict(v) for k,v in totals.items()},total=dict(result))


if __name__=="__main__":
    parser=ArgumentParser()
    parser.add_argument("--data",type=Path,default=trace.DATA)
    parser.add_argument("--workers",type=int,default=2)
    parser.add_argument("--save",type=Path)
    opt=parser.parse_args()
    result=run(load_rows(opt.data),opt.workers)
    if opt.save:
        save_json(opt.save, result)
    else:
        trace.require(result==json.loads((HERE/"lineage223.json").read_bytes()),"development audit changed")
    print(jsonline(result))
