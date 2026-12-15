from access16 import *
# A history filter generating the same conditional probabilities as M1 without
# using any lagged categorical label.
def direct(v):
    return .105*sum(d*sum(.7**j*.65**(i-j) for j in range(i+1)) for i,d in enumerate(v[::-1]))
def history():
    n=0;maximum=0
    for inputs in product(((-1,0),(0,-1),(0,0),(0,1),(1,0)),repeat=5):
        a=m1.Agent((.5,.5))
        b=[]
        for dn,c in inputs:
            a.needs=(.5+dn/2,.5-dn/2); a.c=c
            b.append(dn+.3*c)
            a.orient()
        # Independent next trial with current needs held equal
        a.needs=(.5,.5);a.orient();b.append(0)
        z=direct(b)
        target=m1.distribution(a)[2][0]
        estimate=1/(1+m1.exp(-1.2*tanh(z)))
        maximum=max(maximum,abs(estimate-target))
        assert isclose(target,estimate,abs_tol=1e-12)
        n+=1
    print('replay vs M1',n,'max discrepancy',maximum)
def change():
    # A new condition reverses outcomes; no new experience before testing, P11 mapping
    # maintained by the evaluator. No interpretation of subjective awareness.
    data=list(cases())
    for label in ('explicit no report','compiled no report','frozen auto','adaptive auto'):
        correct=Counter()
        for x,y in data:
            i,j,a,b,d,marg=x
            route='two' if label.startswith('explicit') else ('compiled' if label.startswith('compiled') else 'auto')
            before=pipeline(x,route,report=False)
            after=pipeline((i,j,a,b,d if label=='frozen auto' else -d,marg),route,report=False)
            for k,r,t in [('before',before,y),('after',after,1-y)]:
                assert not r[1]
                correct[k]+=int((r[0]=='J')==bool(t))
        print(label,correct)
def tipping():
    for n in (1,5):
        for end in ('OO','CO'):
            d=prior.history(n,end)/100
            print(n,end,'D (P1)',d,'weight to flip',(.60-.48)/d)
    for ns,no in product(range(101),repeat=2):
        if ns==0 or no==0:continue
        gains=[(ns/100+w*.35>no/100) for w in (.08,.4,.28)]
        if gains==[False,True,False]:
            assert abs((no-ns)/100-.12)<=.025
if __name__=='__main__':history();change();tipping()
