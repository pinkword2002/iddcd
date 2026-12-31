"""Persist pre-action timing judgments alongside the original evidence and intent."""
from external215 import Live215
from kernel215 import _json
from kernel217 import Kernel217
from mind218 import Individual218, MODES


class Kernel218(Kernel217):
    """The original simulator, memory adapters and three commit boundaries are reused."""

    def __init__(self, path, *, mode="adaptive218", **kwargs):
        super().__init__(path, mode=mode, **kwargs)

    @staticmethod
    def _make_agent(**options):
        if options["mode"] in MODES:
            return Individual218(**options)
        return Kernel217._make_agent(**options)

    def _plan(self, n, context=None, lookup=None):
        event = super()._plan(n, context, lookup)
        if isinstance(self.agent, Individual218):
            event["trace218"] = _json(self.agent.trace218)
        return event

    def status(self):
        report = super().status()
        report["version"] = "218"
        if isinstance(self.agent, Individual218):
            report["progress218"] = _json(self.agent.progress218())
        return report


class Live218(Live215, Kernel218):
    """Use only confirmed public receipts. Live215 supplies the shadow default."""
