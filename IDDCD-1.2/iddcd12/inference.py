"""Public interface to a forward probability forecast with no subject ID.
A trace contains 60 balanced warmups followed by 0 to 249 free choices.
Do not use the predictor on people outside this particular task.
"""
from pathlib import Path
import json
import numpy as np
from scipy.special import expit,softmax
from .empirical import prepare,features
from .switch import two_stage,hazard_features
from .challenge import restricted

DEFAULT=Path(__file__).resolve().parents[1]/'results'/'use_weights.json'


def _design(g,c,b):
    x,names=features(g,c,b)
    # Reuse the fitting code with named slots. Only these four extra features.
    restricted(x,names,c[:,60:],'flex_count_plus')
    return x,names


def predict_many(x,names,y,g,coef):
    w=np.array([coef['select'].get(k,0.) for k in names])
    s=x@w
    repeat=np.eye(4,dtype=bool)[y[:,:-1]]
    s[:,1:][repeat]=-np.inf
    probs=softmax(s,axis=2)
    a,keys=hazard_features(x,names,y,g,'dynamic')
    change=expit(a@np.array([coef['leave'][k] for k in keys]))
    probs[:,1:]=probs[:,1:]*change[:,:,None]+repeat*(1.-change[:,:,None])
    return probs


def train_for_use(source,out):
    g,c,b,_,_=prepare(source)
    x,names=_design(g,c,b)
    y=c[:,60:]
    # A dummy test row is used to check the closed form against training code.
    all_rows=np.ones(len(g),bool)
    lp,coef,_=two_stage(x,names,y,g,all_rows,all_rows,extra='dynamic')
    pred=predict_many(x,names,y,g,coef)
    np.testing.assert_allclose(np.exp(lp),pred,atol=1.e-10)
    path=Path(out)/'use_weights.json'
    obj=dict(kind='flex_count_plus',purpose='exploratory all-400 refit, not an evaluation',
             slots={'trace':'3/(n+3)','affect':'(3/(n+3))²','gap':'log(n)',
                 'redirect':'6·sqrt(v(1−v))/(n+3)','disagree':'0','uncertainty':'0'},
             coef=coef)
    path.write_text(json.dumps(obj,indent=2,ensure_ascii=False)+'\n')
    # Check that prefix-only inference reproduces the original predictions.
    for i,t in [(0,0),(7,1),(182,200),(221,249)]:
        src=list(zip(c[i,:60+t].tolist(),b[i,:60+t].tolist()))
        np.testing.assert_allclose(next_probability(src,int(g[i]),path),pred[i,t],atol=1.e-10)


def next_probability(past,group=0,weights=DEFAULT):
    """past: (activity index 0..3, correctness 0 or 1) pairs; group 0=IG, 1=EG."""
    if group not in (0,1):raise ValueError('group')
    if not 60<=len(past)<=309:raise ValueError('need 60 to 309 records')
    if any(len(z)!=2 or z[0] not in range(4) or z[1] not in (0,1) for z in past):
        raise ValueError('invalid history')
    arr=np.array(past,int)
    if not np.all(np.bincount(arr[:60,0],minlength=4)==15):
        raise ValueError('warmups need 15 per activity')
    par=json.loads(Path(weights).read_text())
    if par['kind']!='flex_count_plus':raise ValueError('unknown model')
    # Tail is dummy padding because session length (250) is a protocol constant.
    # No record at or after the requested step is used.
    v=np.zeros((1,310,2),int)
    v[0,:len(arr)]=arr
    c,b=v[:,:,0],v[:,:,1]
    g=np.array([group])
    x,names=_design(g,c,b)
    return predict_many(x,names,c[:,60:],g,par['coef'])[0,len(arr)-60]
