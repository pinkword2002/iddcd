"""Real local SDK projections. They never own time or raw observations."""
from __future__ import annotations

from importlib.metadata import version
from letta215 import export215
from memory215 import Mem0Index215
from mind215 import WINDOW

CONTEXT_PERIOD = 32
PARTITION = 512


class LocalSDKs:
    def __init__(self, path, agent, *, rolling=False):
        self.root = path
        self.stats = dict(mem0=version("mem0ai"), entries_checked=0, searches=0,
                          contexts=0, context_tick=None, commit=None)
        self.context = self.prepared = None
        self.rolling = rolling
        self.part, self.index = None, None
        if rolling:
            self.stats.update(rotations=0,copied=0)
        self.indexed = 0
        try:
            self.sync(agent)
        except BaseException:
            self.close()
            raise

    def sync(self, agent):
        part = agent.t // PARTITION if self.rolling else 0
        if self.part != part:
            root = self.root / "mem0"
            if self.rolling:
                root = root / f"segment-{part:08d}"
            if self.index is not None:
                self.close()
                self.stats["rotations"] += 1
                # Previous, still-active entries are copied as pointers to the
                # same receipts. No new learning or additional evidence.
                self.stats["copied"] += sum(r["seq"] < agent.t for r in agent.episodes)
            self.index = Mem0Index215(agent.actor, agent.epoch, root)
            self.part, self.indexed = part, 0
        # Reopening rechecks all still-active IDs. Physical index may be larger.
        for r in agent.episodes:
            if r["seq"] > self.indexed:
                self.index.add(r)
                self.indexed = r["seq"]
                self.stats["entries_checked"] += 1

    def prepare(self, agent, gaps):
        if self.prepared == agent.t:
            return
        self.sync(agent)
        self.context = None
        self.expected = {r["id"] for r in agent.episodes}
        self.since = agent.episodes[0]["seq"] if agent.episodes else agent.t+1
        if agent.t % CONTEXT_PERIOD == 0:
            view = export215(self.root/"memfs", agent=agent.actor, epoch=agent.epoch,
                             seq=agent.t, gaps=gaps, focus=agent.focal,
                             refs=[r["seq"] for r in agent.episodes if r["seq"] in agent.refs],
                             compile="npm")
            self.context = tuple(view["letta"]["focus"])
            self.stats.update(contexts=self.stats["contexts"]+1, context_tick=agent.t,
                              commit=view["revision"], core_chars=view["letta"]["core_chars"])
        self.prepared = agent.t

    def lookup(self,site,before):
        # Pull the full bounded corpus including zero similarities. The verified
        # reranker enforces a deterministic tie break and a 4-slot access window.
        self.stats["searches"] += 1
        ids = self.index.search(site, k=WINDOW, since=self.since, before=before)
        if set(ids) != self.expected:
            raise ValueError("SDK index disagrees with eligible, confirmed receipts")
        return ids

    def close(self):
        if self.index is not None:
            self.index.close()
            self.index = None
