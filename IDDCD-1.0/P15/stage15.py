"""P15: No human data. Effort bids are independent probes on fresh branches.
The added bid equations, cross-task coupling and example histories are hypotheses.
No control behavior is used as evidence of stored D, nor to code the outcome of a previous trial.
"""
from math import isclose, exp, prod, fsum
from itertools import product
from fractions import Fraction as R
from collections import Counter
from dataclasses import replace
import model as p1, p3, p12, paths
def eq(x,y):return isclose(x,y,abs_tol=1e-11,rel_tol=1e-11)

def gate():
    z=(0.,0.)
    neutral=p1.Response(0,0,0,z,z,(1.,1.),(1.,1.))
    count=0
    for d,n,b,w,c in product((0.,.08,.40,1.,100.,1e6),(0.,.2,.5,.8,1.),(0.,.5,1.),(0.,.35,.7,1.),(.01,.1,.3,.75)):
        # With no other goal, insisting on known empty praise has zero marginal chance of sincere recognition.
        x=p1.State((n,0.),(z,z),d)
        a=p1.Scene((b,0.),z,(neutral,neutral),attention=(1.,0.),costs=(c,0.))
        _,r,_=p1.turn(x,a,replace(p1.Settings(),effect=(w,0.)))
        assert r['scores']==(-c,0.) and r['action']=='defer'
        count+=1
    print('Gate: choices with certain zero added recognition:',0,'of',count)
    c=p12.cost
    print('P14 true reward, zero change',float(paths.levels()[1]*0-c))
    for k in (0,4,9,10,12):
        e=p12.after(p12.initial,-1,k)
        # End a repeated feedback display for a small cost or allow continuation.
        # Matched control: an automatic stop has the same result and the same timing.
        bids=[max(R(0),-e)*delta for delta in (1,0)]
        assert (bids[0]>c)==(p12.yes(e)==-1)
        print(k,'exposures, valence',float(e),'manual benefit / redundant option',list(map(float,bids)),[v>c for v in bids])

def setup(n):
    # For each of 5 intervals both cohorts have the same residual .5, below threshold .6.
    # Only the number of intervals with nonzero effective restriction differs; current interval always matched.
    assert 0<=n<=5
    return [p3.Frame(needs=(p3.Need(residual=.5,restricted=.4 if j>=5-n else 0.,acceptance=0.,emotional=0.),)) for j in range(5)]
def ending(text,activation=1.):
    # C = assignment decision carried out and felt to have been achieved.
    # X = removal of a private, otherwise harmless item achieved; assumed eligible in the proposed test.
    # U = result achieved/observable but no internal attainment. O = same time with no event.
    return [p3.Frame(kind='goal',event=letter+str(j),actual=True,belief=True,psychological=letter!='U',
                  channels=(activation,0.,0.,0.)) if letter!='O' else p3.Frame() for j,letter in enumerate(text)]
def history(n,text,activation=1.,initial=0.):
    rows=p3.run(setup(n)+ending(text,activation),initial=p3.State(stock=initial))
    val=rows[-1]['end']
    assert eq(val,(8*n+initial)*.7**(activation*sum(x in 'CX' for x in text)))
    assert eq(p3.replay(rows,initial),val)
    return val
base=(.2,.1)
w=(.01,.005)
eta=p1.Settings().eta
def bid(stock):return tuple(b+s*stock for b,s in zip(base,w))
def probe(n,text,rule):
    # outcomes: maximum willingness to pay effort in a new task C or X.
    # The comparison models start at identical bids for the history of each group.
    if rule=='shared':return bid(history(n,text))
    if rule=='replay':
        rows=p3.run(setup(n)+ending(text),initial=p3.State(stock=0))
        return bid(p3.replay(rows,0))
    v=list(bid(8*n))
    for event in text:
        if event not in 'CX':continue
        i='CX'.index(event)
        if rule=='local':v[i]=base[i]+(1-eta)*(v[i]-base[i])
        elif rule=='reinforce':v[i]+=eta*(1.-v[i])
        elif rule=='fixed':pass
        else:raise ValueError(rule)
    return tuple(v)
def gap(rule,text):
    low,hi=[probe(n,text,rule) for n in (1,5)]
    return tuple(y-x for x,y in zip(low,hi))
def show():
    print('stocks under external success, both histories')
    for event in ['OO','UO','CO','XO','CC','CX','XC']:
        print(event,[round(history(n,event),6) for n in (1,5)])
    for rule in ['fixed','shared','local','reinforce','replay']:
        print(rule)
        for text in ('OO','CO','XO','CC','CX'):
            print(text,'low/high/gap',*[tuple(round(v,5) for v in values) for values in (probe(1,text,rule),probe(5,text,rule),gap(rule,text))])
    for length in range(1,9):
        for a,b in product(range(6),repeat=2):
            v=[probe(n,'C'*length,'reinforce')[0] for n in (a,b)]
            d=[probe(n,'C'*length,'shared')[0] for n in (a,b)]
            assert eq(v[1]-v[0],d[1]-d[0])
    for text in ('OO','CO','XO','CC','CX','XC','UU','CU'):
        for n in range(6):
            assert all(map(eq,probe(n,text,'shared'),probe(n,text,'replay')))
    # Surface measurement: at fixed cost .30 under the high-history condition.
    print('choices C high .30 at pre/post',[(r,[probe(5,s,r)[0]>.30 for s in ('OO','CO')]) for r in ('shared','local','reinforce','fixed')])
if __name__=='__main__':gate();show()
