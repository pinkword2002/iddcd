from itertools import product
from fractions import Fraction as R
from continuity import pair,missing
# One unit of recognition standard is expressed relative to the same feedback scale.
# At t0, desired threshold L and initial teacher evidence L. 
# Counterfactuals isolate threshold, source priority, and belief credibility.
def generate(L,rho,t):
    x=rho**t
    g,v=pair(t,L,rho)
    # Each tuple contains standard, teacher's source weight, teacher evidence, alternate source weight.
    return ((v[0],R(1),L,R(1)),(L,R(1),g[1],R(1)),(L,x,L,R(1)))
def observe(state,L):
    tau,w,x,ws=state
    y=missing(tau,w*x)
    verified=missing(tau,w*L)
    alternate=missing(tau,ws*L)
    return y,verified,alternate

def test():
    count=0
    for i,j in product(range(1,11),range(1,20)):
        L=R(i,20);r=R(j,20)
        for t in range(1,33):
            rows=[observe(z,L) for z in generate(L,r,t)]
            assert len({r[0] for r in rows})==1
            assert len({r[:2] for r in rows})==2
            assert len({(r[0],r[2]) for r in rows})==2
            assert len(set(rows))==3
            count+=1
    print('points',count,'pairs of curve parameters',count//32)
    print('baseline, same teacher with verified original evidential strength, equally credible alternate source')
    for q in generate(R(1,2),R(4,5),5):
        print([float(x) for x in observe(q,R(1,2))])
    # Nonzero threshold shift need not cross an endorsement level.
    example=[(R(1,2),R(9,10)),(R(3,4),R(9,10))]
    assert all(missing(a,b)==0 for a,b in example)
    print('surplus case checked')

if __name__=='__main__':test()
