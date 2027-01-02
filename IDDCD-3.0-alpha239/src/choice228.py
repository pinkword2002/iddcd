"""Selective delegation. A reference is never strengthened beyond its own vote."""
from math import isfinite

# Primary policies differ only AFTER the original demonstrations end.
STAGES=tuple("alpha"+str(n) for n in range(228,240))
ARMS=("adaptive239","reference239","naive239","shrink239","unbounded239",
      "noemergency239","nofilter239","flat239","static239","single239","nopeer239",
      "scope239","nolocal239","nogroup239","fixedpeer239",
      "nobudget239")
MODES=STAGES+ARMS

def options(mode):
    if mode not in MODES:
        raise ValueError("unknown research controller")
    level=int(mode[5:]) if mode.startswith("alpha") else 239
    return dict(level=level,learn="zero" if level<229 or mode=="static239"
                else "naive" if mode=="naive239" else "shrink" if mode=="shrink239" else "adaptive",
        guard=level>=230 and mode!="noemergency239",
        filter=level>=231 and mode!="nofilter239",
        cells=level>=232 and mode!="flat239",
        budget=level>=233 and mode!="nobudget239",
        peer=level>=234 and mode!="nopeer239",
        dual=level>=235 and mode!="single239",
        trust=level>=236 and mode!="fixedpeer239",
        enforce=mode!="unbounded239",
        local=mode!="nolocal239", group=mode!="nogroup239",
        scope_only=mode=="scope239")

def compare(ref,other,*,high,kind,supported,settings):
    """All inputs are before-action forecasts. Positive means fewer serious steps.

    The guard uses an envelope over two planning assumptions, not a confidence
    interval for the true loss. Near-identical commands never justify redesign.
    """
    if ref is None or other is None or ref["cmd"]==other["cmd"]:
        return None
    point=ref["point"]-other["point"]
    floor=ref["lo"]-other["hi"]
    if not (isfinite(point) and isfinite(floor) and floor<=point+1e-10):
        raise ArithmeticError("ill-ordered scenario range")
    hurdle=.27 if kind=="group" else .11
    if high and settings["guard"]:
        # Replacing the entire decision is harder than limiting one unsupported exception.
        hurdle+=.45 if kind=="group" else (.16 if supported else .02)
        if other["eta"]>ref["eta"]+2 and other["cap"]>=ref["cap"]:
            return dict(point=point,floor=floor,margin=hurdle,permit=False,why="delay")
        if other["cap"]>ref["cap"]+.13:
            return dict(point=point,floor=floor,margin=hurdle,permit=False,why="ceiling")
    score=floor if settings["enforce"] else point
    return dict(point=point,floor=floor,margin=hurdle,permit=score>hurdle,why="gain")

def final_mask(proposed,released):
    return tuple(x for x in proposed if x not in released)
