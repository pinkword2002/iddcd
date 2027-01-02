"""Public, observational diagnostics for a stopped or single-threaded individual.

A direct forecasts227() call can populate a deterministic survival cache. That
is safe for decisions but changes the byte representation of a saved state.
A private copy of just that cache path keeps the entire live snapshot intact.
"""
from copy import copy


def _view(subject):
    if subject.pending is not None:
        raise ValueError("read forecasts after a settled receipt")
    shadow=copy(subject)
    shadow.network222=g=copy(subject.network222)
    g.duration=d=copy(g.duration)
    d.emp=e=copy(d.emp)
    e.curves=e.curves.copy()
    return shadow


def predictions(subject):
    """Immutable return values or new containers. No materialization on the owner."""
    return _view(subject).forecasts227()


def explain(subject):
    """Explain a local copy, including the first-return curves, after settlement."""
    from copy import deepcopy
    twin=deepcopy(subject,{id(subject.port.bank):subject.port.bank})
    return twin.explain()
