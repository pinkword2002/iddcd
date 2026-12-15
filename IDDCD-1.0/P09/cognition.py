from fractions import Fraction as R
from math import isclose
from itertools import product
from collections import Counter
from continuity import pair,missing
def prior9():
    # "will this work meet an independent criterion?" is separate from teacher esteem.
    # Prior odds 1; equal odds threshold 9 gives minimum probability 9/10.
    def above(pgood,pfalse,n,goal,clusters=None):
        independent=n if clusters is None else min(clusters,n)
        x=pgood**independent;y=pfalse**independent
        return x/(x+y)>=goal
    def wanted(true,false,goal,nind=None):
        return next((n for n in range(1,33) if above(true,false,n,goal,nind)),None)
    true=R(9,10);goal=R(9,10)
    f=(R(1,10),R(3,10),R(9,20))
    seq=[wanted(true,e,goal) for e in f]
    assert seq==[1,2,4]
    print('constant goal changing selectivity',seq)
    print('copied approvals for final case',wanted(true,f[-1],goal,1))
    print('confidence given four distinct weak positives',R(2**4,1+2**4))
    goals=[R(9**k,1+9**k) for k in seq]
    assert [wanted(true,f[0],t) for t in goals]==seq
    print('constant selectivity changing goal',seq,goals)
    print('after credibility restored:',wanted(true,f[0],goal),wanted(true,f[0],goals[-1]))
    for p,n,t in product(f,range(1,10),(goal,*goals)):
        assert above(true,p,n,t)==((true/p)**n>=t/(1-t))
    # If many rely on the same underlying report, an all-positive sequence supplies less evidence.
    # rho chance of a common report copied to everybody; otherwise conditionally independent.
    for rho in [R(0),R(1,20),R(1,10),R(1,5),R(1,2),R(1)]:
        def posterior(n):
            x=rho*true+(1-rho)*true**n
            y=rho*f[-1]+(1-rho)*f[-1]**n
            return x/(x+y)
        print('common',rho,'n=4',float(posterior(4)),'best',float(max(posterior(j) for j in range(1,101))))
def update(x,cap,a,s,ref):
    q,r,c=x
    return q+a*s*(cap-q),r+a*(ref-r) if ref is not None else r,c+a*s*(ref-c) if ref is not None else c
def standards():
    cnt=0
    for i,j in product(range(1,11),range(1,21)):
        L=R(i,20);a=R(j,20)
        x=(L,)*3
        for t in range(1,33):
            x=update(x,2*L,a,1,2*L)
            assert len(set(x))==1
            assert x[0]==pair(t,L,1-a)[1][0]
        cnt+=1
    print('P8 matched',cnt,'x32')
    for s,g in product((0,1),(0,1)):
        x=(R(1,2),)*3
        for i in range(5):x=update(x,R(1),R(1,5),s,R(1) if g else None)
        print('satisfied, reference',s,g,[float(e) for e in x])
    for alpha in (R(1,5),R(1,2),R(1)):
        x=R(1,2)
        for z in (R(1,2),)*32:x=(1-alpha)*x+alpha*z
        assert x==R(1,2)
if __name__=='__main__':prior9();standards()
