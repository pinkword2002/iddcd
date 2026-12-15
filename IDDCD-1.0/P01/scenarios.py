"""Explicit synthetic action-contingent outcomes. No empirical fitting."""
from model import Scene,Response,State

def cases():
    # Receiving a positive notification can differ from actual implementation.
    yes=Response(1,1,1,(.78,.26),(.10,.55),(.8,.65),(.8,.7))
    false_positive=Response(0,1,1,(.78,.26),(.10,.55),(.8,.65),(.8,.7))
    false_negative=Response(1,0,0,(.12,.15),(.85,.65),(.44,.8),(.30,.75))
    no=Response(0,0,0,(.12,.15),(.85,.65),(.44,.8),(.30,.75))
    # The second action delegates the choice. Here the control goal is inactive.
    defer=Response(1,1,0,(.22,.91),(.6,.05),(.86,1),(.72,1))
    accepted=Response(1,1,0,(.16,.93),(.8,.05),(1,1),(1,1))
    return [
        Scene((0.,.61),(.20,.35),(false_positive,defer)),
        Scene((0.,.19),(.30,.18),(no,accepted)),
        Scene((0.,.10),(.27,.20),(false_negative,defer)),
        Scene((0.,.21),(.25,.32),(yes,defer)),
        Scene((0.,.38),(.10,.28),(yes,accepted)),
        Scene((0.,.02),(.31,.09),(no,defer)),
        Scene((0.,.33),(.19,.42),(yes,defer)),
        Scene((0.,.25),(.26,.26),(false_negative,defer)),
    ]
