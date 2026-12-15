"""P8 internal calculations, constructed cases and invariance checks."""
from dataclasses import replace
from fractions import Fraction as F
from itertools import product
from math import isclose
import model as p1
import p3
def fr(v):return F(str(v))
def delivery(h=1.,b=1.):
    return p1.Response(1,1,b,(h,0.),(0.,0.),(1.,1.),(1.,1.))
def neutral(no=0.):return p1.Response(0,0,0.,(no,0.),(0.,0.),(1.,1.),(1.,1.))
def scene(h=1.,u=0.,bias=0.,grant=True):
    return p1.Scene((bias,0.),(u,0.),(delivery(h) if grant else neutral(),neutral()),(1.,0.),(0.,.04) if grant else (.04,0.))
def p1_steer():
    n=0
    # One fully attained episode. No new input. Verify quiet after-effects, not an empirical estimate.
    for need,initial,v,adjust in product((.1,.3,.5,.7,.9,1.),(0.,1.,10.),(0.,.25,.50,1.),(-1.,0.,.4,1.)):
        s=p1.State((need,0.),((1.,0.),(0.,0.)),initial)
        s,r,e=p1.turn(s,scene())
        assert s.needs==(0.,0.) and r['remaining']==(0.,0.)
        s=replace(s,expected=((v,0.),(0.,0.)))
        for t in range(32):
            s,r,e=p1.turn(s,scene(grant=False,bias=adjust))
            assert r['priority']==(0.,0.) and r['action']=='defer' and s.needs==(0.,0.)
        n+=1
    print('P1 complete episode, no exogenous change',n,'grid histories times 32 ticks all zero.')
def p3_recall():
    frs=[p3.Frame(kind='goal',event='r',actual=True,belief=True,psychological=True,channels=(1.,0.,0.,0.))]
    for _ in range(3):
        frs.extend([p3.Frame(kind='quiet'),p3.Frame(kind='recall',event='r',actual=False,permission=True,channels=(1.,0.,0.,0.),needs=(p3.Need(residual=0.),))])
    d=p3.run(frs)
    assert all(l['pressure']==l['growth']==0 for l in d)
    print('P3 recall',[(l['kind'],round(l['end'],4)) for l in d])
def pair(t,L=F(1,2),rho=F(4,5)):
    # Conceptual alternative A: effective supply decays. B: desired standard changes.
    # Both start at the same level. Both remain inside [0,1] in the grid below.
    return [(L,L*rho**t),(L+L*(1-rho**t),L)]
def missing(a,b):return max(F(0),a-b)
def study():
    s=p1.State((.5,0.),((1.,0.),(0.,0.)),0.)
    s,r,_=p1.turn(s,scene())
    assert s.needs==(0.,0.)
    outs=[]
    for t in range(9):
        z=pair(t)
        ra,rb=[missing(a,b) for a,b in z]
        assert ra==rb
        assert isclose(float(ra),s.needs[0],abs_tol=1e-14)
        resupply=[float(missing(a,F(1,2))) for a,b in z]
        retarget=[float(missing(F(1,2),b)) for a,b in z]
        outs.append((t,float(ra),resupply,retarget))
        # Map the positive changes in the two candidate trajectories onto the old zero-satisfaction rule.
        delta=missing(*pair(t+1)[0])-ra
        s,r,_=p1.turn(s,scene(grant=False,u=float(delta)))
    print('t, either gap, restore original effective support, restore original standard',outs)
    assert outs[5]==(5,.33616,[0.,.33616],[.33616,0.])
    total=0
    for L,rho in product([F(i,20) for i in range(1,11)],[F(i,20) for i in range(1,21)]):
        for t in range(1,33):
            a,b=pair(t,L,rho)
            assert all(0<=z<=1 for z in a+b)
            assert missing(*a)==missing(*b)
            assert missing(a[0],L)==missing(L,b[1])==0
            assert missing(b[0],L)==missing(L,a[1])==missing(*a)
            if rho<1:assert missing(*a)>0
        total+=1
    print('Matched curves:',total,'over 32 periods, exact rational equality')
def accounting():
    # Eight identical coverage periods, completely maintained. Each renewal costs the same.
    # Raw renewal counting is a counterfactual extension, not the P7 fixed-opportunity score.
    for span in (1,2,4,8):
        n=0;good=0;left=0
        for j in range(8):
            if not left:
                left=span;n+=1
            good+=int(left>0)
            left-=1
        print('coverage length',span,'renewals',n,'covered',good,'net renewal score',n-.1*n,'net coverage score',good-.1*n)
        assert good==8
    # More event counting can reward creating deficits, via the stock identity.
    n=0
    for seq in product(product((0.,.5,1.),(0.,.2,.45)),repeat=4):
        x=F(1,2);total_met=total_input=F(0)
        for h,u in seq:
            met=fr(h)*x; total_met+=met
            z=x-met; accepted=min(fr(u),1-z)
            x=z+accepted;total_input+=accepted
        assert total_met==F(1,2)-x+total_input
        n+=1
    print('P1 conservation of need relief:',n,'sequences')
if __name__=='__main__':
    p1_steer();p3_recall();study();accounting()
