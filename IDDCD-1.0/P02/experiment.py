"""IDDCD P2. Exact, synthetic contrasts. Only the Python 3.9+ standard library."""
from fractions import Fraction as F
from pathlib import Path
from itertools import product
from math import prod, sqrt, log
import csv, json, sys

ZERO=F(0)
ONE=F(1)
G=F(1,4)
R=F(1,2)
CODES=('0','A','B')
CORE=tuple(s+k+'0' for s in CODES for k in CODES)
REPEAT=('0AA','0BB','0AB','0BA')
EXTRA=('ABB','BAA')
ALL=CORE+REPEAT+EXTRA
MODELS=('shared','ordered','tagged','mixture','fresh','persistent')
NAMES={
 'shared':'固定共享存量','ordered':'有序历史回算','tagged':'按来源保留',
 'mixture':'三类共享存量混合','fresh':'每次独立体验','persistent':'同段体验一致'}
def f(x):
    return x if isinstance(x,F) else F(str(x))
def unit(x):
    x=f(x)
    if not 0<=x<=1:raise ValueError('input outside [0,1]')
    return x
def valid(code):
    if len(code)<1 or not set(code)<=set(CODES):raise ValueError('code must begin with 0/A/B and contain only those symbols')
    return code[0],code[1:]
def output(d):
    # No clipping allowed here. Use only the affine regime for the bound.
    p=(1+2*d)/5
    return unit(p)
def single(code,ga,gb,ra,rb,d0=ONE):
    """First time slot adds one load. All subsequent nonzeros denote attained goals."""
    s,updates=valid(code)
    x=f(d0)
    if min(x,f(ga),f(gb))<0:raise ValueError('negative stock or growth')
    d=x+{'0':ZERO,'A':f(ga),'B':f(gb)}[s]
    q={'A':1-unit(ra),'B':1-unit(rb),'0':ONE}
    for a in updates:d*=q[a]
    return output(d)
def params(g,r):
    g,r=unit(g),unit(r)
    if 3*g>1 or 2*r>1:raise ValueError('three-type demonstration requires g<=1/3 and r<=1/2')
    return g,r
def types(g=G,r=R):
    g,r=params(g,r)
    return ((3*g,ZERO,r,ZERO),(ZERO,3*g,ZERO,r),(ZERO,ZERO,2*r,2*r))
def response(code,model='shared',g=G,r=R):
    s,events=valid(code)
    g,r=params(g,r)
    bonus=g if s!='0' else ZERO
    m=sum(a!='0' for a in events)
    same=sum(a==s and a!='0' for a in events)
    cross=m-same
    q=1-r
    if model=='shared':
        return single(code,g,g,r,r)
    if model=='ordered':
        weights=[q if k!='0' else ONE for k in events]
        return output(prod(weights,start=ONE)+bonus*prod(weights,start=ONE))
    if model=='tagged':
        # Baseline is attenuated by every success, the addition only by matching success.
        return output(q**m+bonus*q**same)
    if model=='mixture':
        return sum(single(code,*z) for z in types(g,r))/3
    if model not in ('fresh','persistent'):raise ValueError(model)
    # Initial success experience is not observed. For a nonmatching prompt its
    # probability is u. After neutral loading all prompts are experienced.
    u=ONE/(1+bonus)
    if model=='fresh':
        expectation=(1+bonus)*q**same*(1-r*u)**cross
    else:
        # A single Bernoulli draw for all nonmatching prompts in this episode.
        expectation=(1+bonus)*q**same*(u*q**cross+1-u)
    return output(expectation)
def branches(code,model,g=G,r=R):
    """Enumerate possible response probabilities, each held fixed over two probes."""
    s,events=valid(code)
    g,r=params(g,r)
    if model=='mixture':
        return [(F(1,3),single(code,*z)) for z in types(g,r)]
    if model in ('fresh','persistent'):
        bonus=g if s!='0' else ZERO
        u=ONE/(1+bonus)
        same=sum(a==s and a!='0' for a in events)
        cross=sum(a!=s and a!='0' for a in events)
        q=ONE-r
        def p(n):return output((ONE+bonus)*q**(same+n))
        if model=='persistent':return [(u,p(cross)),(1-u,p(0))]
        import math
        return [(math.comb(cross,k)*u**k*(1-u)**(cross-k),p(k)) for k in range(cross+1)]
    return [(ONE,response(code,model,g,r))]
def paired(code,model,g=G,r=R):
    """Identical, conditionally independent choices before feedback. A testable extra assumption."""
    vals=branches(code,model,g,r)
    first=sum(w*p for w,p in vals)
    both=sum(w*p*p for w,p in vals)
    if first!=response(code,model,g,r):raise ArithmeticError('branch mean')
    return dict(single=first,both=both,only_first=first-both,only_second=first-both,
                neither=1-2*first+both,covariance=both-first*first)
def panel(model,g=G,r=R):
    return {c:response(c,model,g,r) for c in ALL}
def weights(c=ONE):
    c=f(c)
    if c<0:raise ValueError("negative bound")
    return {'AB0':F(1,2),'BA0':F(1,2),'AA0':-F(1,2),'BB0':-F(1,2),
        '0AA':-F(1,2),'0BB':-F(1,2),'0AB':F(1,2),'0BA':F(1,2),
        'A00':-c/8,'B00':-c/8,'000':c/4}
def effects(y,c=ONE):
    # All values and contrasts in probability units, not percentage points.
    c=f(c)
    w=weights(c)
    yy={k:unit(y[k]) for k in CORE+REPEAT}
    t=(yy['AB0']+yy['BA0']-yy['AA0']-yy['BB0'])/2
    h=(yy['0AA']+yy['0BB']-yy['0AB']-yy['0BA'])/2
    u=yy['A00']+yy['B00']-2*yy['000']
    res={'T':t,'H':h,'U':u,'Z':t-h-c*u/8}
    if res['Z']!=sum(v*yy[k] for k,v in w.items()):raise ArithmeticError('contrast')
    if all(k in y for k in EXTRA):res['cross_twice']=(unit(y['ABB'])+unit(y['BAA']))/2
    return res
def holdout(y):
    """Predict the two cross conditions without reading them."""
    predictions={}
    for a,b in [('A','B'),('B','A')]:
        own=y[b+'00']-y['000']
        gain=y[a+'00']-y['000']
        predictions[a+b+'0']=None if own==0 else y['0'+b+'0']+gain*(y[b+b+'0']-y['0'+b+'0'])/own
    return predictions
def margin(n,c=ONE,alpha=.05):
    """One-sided distribution-free bound. Every arm has independent Bernoulli trials."""
    if not 0<alpha<1:raise ValueError('alpha')
    sizes={k:n if isinstance(n,int) else n[k] for k in weights(c)}
    if any(type(z)!=int or z<1 for z in sizes.values()):raise ValueError('positive integer n needed')
    return sqrt(.5*log(1/alpha)*sum(float(a*a)/sizes[k] for k,a in weights(c).items()))
def grid():
    """Parameter sweep and two exact invariances."""
    out=[]
    for gi,ri in product(range(21),range(21)):
        g,r=F(gi,60),F(ri,40)
        ys={m:panel(m,g,r) for m in MODELS}
        def delta(a,b,codes=ALL):
            return max(abs(ys[a][k]-ys[b][k]) for k in codes)
        e={k:effects(y) for k,y in ys.items()}
        row={'g':g,'r':r,'shared_ordered_error':delta('shared','ordered'),
             'tagged_mixture_9_error':delta('tagged','mixture',CORE),
             'tagged_fresh_13_error':delta('tagged','fresh',CORE+REPEAT),
             'tagged_persistent_15_error':delta('tagged','persistent'),
             'T_tagged':e['tagged']['T'],'H_mixture':e['mixture']['H'],
             'Z_tagged':e['tagged']['Z'],'Z_mixture':e['mixture']['Z'],
             'cross2_gap':e['tagged']['cross_twice']-e['fresh']['cross_twice'],
             'joint_gap':paired('ABB','persistent',g,r)['both']-paired('ABB','tagged',g,r)['both']}
        out.append(row)
    return out
def csvwrite(path,rows):
    def fmt(x):return format(float(x),'.12g') if isinstance(x,F) else x
    with Path(path).open('w',encoding='utf-8-sig',newline='') as fp:
        w=csv.DictWriter(fp,fieldnames=list(rows[0]))
        w.writeheader()
        for row in rows:w.writerow({k:fmt(v) for k,v in row.items()})
def jsonify(a):
    if isinstance(a,F):return str(a)
    raise TypeError(type(a))
def save(dest):
    dest=Path(dest);dest.mkdir(parents=True,exist_ok=True)
    ys={m:panel(m) for m in MODELS}
    eff={m:effects(y) for m,y in ys.items()}
    calib={k:v for k,v in ys['tagged'].items() if k in CORE and k not in ('AB0','BA0')}
    rows=[{'code':k,'stage':'calibration' if k in calib else 'holdout' if k in CORE else 'double' if k in REPEAT else 'extra',
            **{m:y[k] for m,y in ys.items()}} for k in ALL]
    csvwrite(dest/'predictions.csv',rows)
    csvwrite(dest/'contrasts.csv',[{'model':m,**e} for m,e in eff.items()])
    csvwrite(dest/'three_types.csv',[{'code':k,**{'type_'+str(i+1):single(k,*z) for i,z in enumerate(types())},
             'mean':ys['mixture'][k]} for k in ALL])
    csvwrite(dest/'pairs.csv',[{'code':k,'model':m,**paired(k,m)} for k in ALL+('AAA','BBB') for m in MODELS])
    sweep=grid()
    csvwrite(dest/'grid.csv',sweep)
    csvwrite(dest/'assumptions.csv',[{'c':c,'model':m,**effects(ys[m],c)} for c in (F(3,4),ONE,F(3,2),F(2)) for m in MODELS])
    csvwrite(dest/'precision.csv',[{'n_per_arm':n,'one_sided_margin':margin(n)} for n in [100,500,1000,2000,5000,10000]])
    csvwrite(dest/'blank_counts.csv',[{'code':k,'n':'','choice_yes':''} for k in ALL])
    csvwrite(dest/'synthetic_counts.csv',[{'code':k,'n':100,'choice_yes':int(100*ys['tagged'][k])} for k in ALL])
    data={'description':'Exact synthetic predictions, no participants. Fractions are in probability units.',
          'g':G,'r':R,'u':1/(1+G),'c':1,'type_weights':['1/3']*3,'type_parameters':types(),
          'predictions':ys,'effects':eff,'ABB_paired':{m:paired('ABB',m) for m in MODELS},'held_out_prediction_shared':holdout(calib),
          'sweep':{'n':len(sweep),'exact_mismatches':{k:sum(row[k]!=0 for row in sweep) for k in sweep[0] if k.endswith('_error')},
          'n_violations_in_mixture':sum(row['Z_mixture']>0 for row in sweep),
          'n_tagged_positive':sum(row['Z_tagged']>0 for row in sweep)}}
    (dest/'exact.json').write_bytes((json.dumps(data,indent=2,ensure_ascii=False,default=jsonify)+'\n').encode('utf-8'))
    return data
if __name__=='__main__':
    result=save(sys.argv[1] if len(sys.argv)>1 else 'rerun')
    print(json.dumps({k:result[k] for k in ('effects','sweep')},indent=2,default=jsonify))
