"""Small, read-only predecision forecasts. The application needs no ML package."""
from array import array
from functools import lru_cache
import json
from pathlib import Path
from offer219 import FIELDS,INDEX
from regulator216 import clip

NAME="prior219.json"

@lru_cache(maxsize=1)
def prior():
    raw=(__loader__.get_data(NAME) if hasattr(__loader__,"archive")
         else Path(__file__).with_name(NAME).read_bytes())
    model=json.loads(raw)
    if tuple(model["fields"])!=FIELDS:
        raise RuntimeError("predecision feature mapping changed")
    return model

def predict_tree(bundle,x):
    # Internal nodes are (feature, threshold, left, right); a leaf is a number.
    value=bundle["intercept"]
    for tree in bundle["trees"]:
        node=tree[0]
        while isinstance(node,list):
            field,threshold,lo,hi=node
            node=tree[lo if x[field]<=threshold else hi]
        value+=node
    return value

def predict(x,model=None):
    if len(x)!=len(FIELDS):
        raise ValueError("wrong feature count")
    model=prior() if model is None else model
    values=array("f",x)  # the fitting library also uses binary32 for tree splits
    h=model["heads"]
    q=clip(predict_tree(h["change"],values))
    def blend(k):
        return q*predict_tree(h[k],values)+(1.-q)*model["stable"][k]
    return dict(p_change=q,raw=blend("gap"),focus=blend("focus"),
                severe=blend("severe"),mid=predict_tree(h["mid"],values),
                prior_constant=model["constant"],
                prior_same=model["same"][int(x[INDEX["same_destination"]])])

def stratum(x):
    return (bool(x[INDEX["same_destination"]]),x[INDEX["p_global"]]>=.72,
            bool(x[INDEX["focal_target"]]))
