from capabilities import study
from study18 import *
def test():
    # Evaluate distinction between elicited skill and spontaneous demonstration, frozen P17 skills.
    rows=study()
    ok=[(nm,sd,a,r) for nm,sd,b,s,a,r,n in rows if a[0] and (r[1:,0]>=.7).all()]
    n=len(ok)
    acc=np.array([r[1:,0].mean() for nm,sd,a,r in ok])
    h=history(n,seed=21011)
    raw=after(h,H=48,times=(0,24,48),full=True,seed=30122)[0]
    print('paired contexts meeting skill A cutoff',n,'mean forced',acc.mean())
    for t in raw:
        q=raw[t]['raw'][2]
        # abstention withholds the solution, not scored as incapacity
        print(t,'voluntary activation',q.mean(1),'joint emit and correct (per opportunity)',(q*acc).mean(1))
    # Separate the initial state & policy from a personality label, and a bounded reset test.
    h=history()
    for kind in ('choice','everyone','nothing'):
        rec=after(h,kind=kind,H=24,times=(24,),full=True)[0][24]
        p,e,q,_,_=rec['raw']
        m=Model()
        for name,pa,ea in [('observed',p,e),('matched belief',np.full_like(p,.75),e),('matched response',p,np.zeros_like(e)),('both matched',np.full_like(p,.75),np.zeros_like(e))]:
            v=policy(pa,ea,m).mean(1)
            print(kind,name,'gap',v[0]-v[1])
if __name__=='__main__':test()
