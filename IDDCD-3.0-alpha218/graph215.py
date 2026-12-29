"""LangGraph schedules one idempotent action at a time.

The scheduler persists a small cursor. Authoritative world effects, mind and
budget belong to the local journal. No scheduler edge creates an observation.
"""
from __future__ import annotations

import os
import sqlite3
from typing import TypedDict
from importlib.metadata import version

from journal215 import PERIOD


class Progress215(TypedDict, total=False):
    unit: str
    target: int
    stage: str


class Schedule215:
    def __init__(self, kernel):
        os.environ["LANGSMITH_TRACING"] = "false"
        os.environ["LANGCHAIN_TRACING_V2"] = "false"
        from langgraph.graph import StateGraph, START, END
        from langgraph.checkpoint.sqlite import SqliteSaver
        self.k = kernel
        self.uid = kernel.log.uid
        self.config = {"configurable":{"thread_id":self.uid}}
        self.conn = sqlite3.connect(kernel.log.root/"schedule.sqlite", check_same_thread=False)
        self.stats = dict(langgraph=version("langgraph"), visits=0, reconciled=0,
                          resumed=0, pruned=0)
        try:
            self.saver = SqliteSaver(self.conn)
            g = StateGraph(Progress215)
            g.add_node("activate", self.activate)
            g.add_node("plan", self.plan)
            if not kernel.stream:
                g.add_node("apply", self.apply)
            g.add_node("integrate", self.integrate)
            g.add_conditional_edges(START, self.route, {
                "new":"activate","intent":END if kernel.stream else "apply","effect":"integrate","done":END})
            g.add_edge("activate","plan")
            g.add_edge("plan",END if kernel.stream else "apply")
            if not kernel.stream:
                g.add_edge("apply","integrate")
            g.add_edge("integrate",END)
            self.flow = g.compile(checkpointer=self.saver)
            self._reconcile()
        except BaseException:
            self.close()
            raise

    def route(self, data):
        n, log = data["target"], self.k.log
        if (data["unit"] != self.uid or type(n) is not int or
                n <= 0 or n > log.done+1):
            raise ValueError("invalid scheduler cursor")
        if n <= log.done:
            return "done"
        if log.count == log.done:
            return "new"
        return "effect" if log.row(n)[1] is not None else "intent"

    def activate(self, data):
        self.stats["visits"] += 1
        if self.route(data) == "new":
            self.k.prepare()
        return {"stage":"activated"}

    def plan(self, data):
        self.stats["visits"] += 1
        if self.route(data) == "new":
            self.k.issue()
        return {"stage":"planned"}

    def apply(self, data):
        self.stats["visits"] += 1
        if self.route(data) == "intent":
            self.k.execute()
        return {"stage":"applied"}

    def integrate(self, data):
        self.stats["visits"] += 1
        stage = self.route(data)
        if stage == "effect":
            self.k.settle(self.k.execute())
        elif stage != "done":
            raise ValueError("no durable effect to learn from")
        return {"stage":"complete"}

    def _reconcile(self):
        from langgraph.graph import START
        # Opening a store must never cause another external action. A partial
        # invocation ahead of the receipt ledger is resumed only by advance().
        cur = self.flow.get_state(self.config)
        self.pending = None
        if START in cur.next:
            # A LangGraph input checkpoint precedes START. Its public values
            # may be empty or still describe the preceding cycle. Resuming it
            # here could silently create or execute the next action on open.
            # Action and effect authority live solely in the IDDCD journal.
            self.saver.delete_thread(self.uid)
            self.stats["input_resets"] = self.stats.get("input_resets",0)+1
            return
        if cur.next:
            self.route(cur.values)
            n = cur.values["target"]
            if n <= self.k.log.done:
                # Crash AFTER settlement but BEFORE saving the graph checkpoint.
                # Discard only the derived cursor; opening a journal must never
                # execute even a partially cached node or a queued successor.
                self.saver.delete_thread(self.uid)
                self.stats["reconciled"] += 1
            else:
                self.pending = n

    def advance(self):
        target = self.k.log.done + 1
        if self.pending is not None:
            if self.pending != target:
                raise ValueError("stale workflow; reopen after manual recovery")
            arg = None
            self.stats["resumed"] += 1
        else:
            if target > 1 and (target-1) % PERIOD == 0:
                # Never prune an in-flight workflow; the journal and snapshot
                # survive removal of the completed scheduler trace.
                self.saver.delete_thread(self.uid)
                self.stats["pruned"] += 1
            arg = dict(unit=self.uid, target=target, stage="start")
        try:
            result = self.flow.invoke(arg, self.config, durability="sync")
            if (self.k.stream and result["target"] == target and self.k.log.count == target
                    and self.k.log.done == target-1):
                self.pending = None
                # A restored plan may just have obtained its trusted external
                # effect. In that case enter the integration node immediately.
                if self.k.log.row(target)[1] is not None:
                    return self.advance()
                return self.k.log.row(target)[0]
            if result["target"] != target or self.k.log.done != target:
                raise RuntimeError("workflow advanced the wrong tick")
            self.pending = None
            return self.k.event(target)
        except BaseException:
            self.k.failed = True
            raise

    def close(self):
        self.conn.close()
