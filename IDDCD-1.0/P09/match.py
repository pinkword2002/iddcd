from generalize import *
from core import End
from math import isclose
from collections import Counter
class Gate(Agent):
    def __init__(self,receive,seed,grade,req,limit=256):
        super().__init__(receive,limit=limit,seed=seed);self.exam=grade;self.req=req;self.ok=False
    def build(self):
        super().build()
        if self.exam(self.m)>=self.req:
            self.ok=True
            raise End
def compare():
    cases=suite();A=[];S=[]; 
    for m,s in cases:
        a=fit(m,s,256)
        assert a.published[0][0]<8
        A.append(a)
        S.append(natural(m,s))
    conditions=run()
    for extra in (32,64,128):
        values=[]
        for (m,s),a,u in zip(cases,A,S):
            new=fit(m,s,limit=a.published[0][0]+extra)
            assert new.m==a.budget(a.published[0][0]+extra)
            values.append((int(exact(m,new.m)),acc(new.m,u)))
        print('matched additional',extra,'exact',sum(row[0] for row in values),'new-item accuracy',mean(row[1] for row in values))
    for (ncontext,q),rows in conditions.items():
        for j,((m,s),a,row) in enumerate(zip(cases,A,rows)):
            questions=examiner(s,7119101,20)
            test=[(w if i<ncontext else (),x) for i,(w,x) in enumerate(questions)]
            assess=lambda model:sum(int(model.pred(w,x)==m.pred(w,x)) for w,x in test)
            live=Gate(feedback_for(m),s,assess,q//5)
            live.learn()
            assert live.ok and live.trials==row[5] and live.m==a.budget(row[5])
            assert set(test).isdisjoint(set((w,x) for w,x in a.memory if len(w)>0))
            assert acc(live.m,S[j])==row[2]
            assert all(y==m.pred(w,x) for (w,x),y in live.memory.items())
        # Randomly exchange the same total supply of trial counts across tasks; exact mean over all assignments.
        budgets=Counter(r[4] for r in rows)
        correct,V=0,0
        for j,((m,s),a) in enumerate(zip(cases,A)):
            tab={model:(exact(m,model),acc(model,S[j])) for t,model in a.published}
            for ct,wgt in budgets.items():
                eq,v=tab[a.budget(ct+a.published[0][0])]
                correct+=wgt*eq;V+=wgt*v
        print('live checked',ncontext,q,'total additional used',sum(r[4] for r in rows),'randomly reassign same trial counts',correct/(400**2),V/(400**2))
if __name__=='__main__':compare()
