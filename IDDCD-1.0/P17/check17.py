from capabilities import *
from itertools import product
from stage16 import gate,state,select,Q
def graph():
    # Contribution: a student's independent demonstration actually enabled each teacher
    # to see the result. Both teachers sent feedback. What is the student's pre-declared need?
    for rule in ['at_least_one','both','A_only','unrelated']:
        def goal(a,b):
            return {'at_least_one':a or b,'both':a and b,'A_only':a,'unrelated':True}[rule]
        assert goal(1,1)
        # Direct necessity at observed endpoint versus relevance in at least one subset
        # of the two active inputs. No supposed unobserved feedback is added.
        direct=(int(not goal(0,1)),int(not goal(1,0)))
        conditional=(int(any(goal(1,b)>goal(0,b) for b in (0,1))),
             int(any(goal(a,1)>goal(a,0) for a in (0,1))))
        d={x:True for x in 'SAB'}
        results=[]
        for a,b in [direct,conditional]:
            edges={('S','A'):1,('S','B'):1,('A','S'):a,('B','S'):b,('A','B'):0,('B','A'):0}
            results.append([m1.scope_event('SAB',d,edges,strict=strict) for strict in (False,True)])
        print(rule,'S satisfaction TT/TF/FT/FF', [int(goal(*pair)) for pair in [(1,1),(1,0),(0,1),(0,0)]], 'direct/conditional',direct,conditional,'weak strict for each',results)
    # In fixed relation, the achievement of one party may fulfill the other's expressed target.
    for kind,student,teacher,from_student,from_teacher in [
        ('seen and received', True,True,1,1),
        ('common award',True,True,0,0),
        ('compulsory only',False,False,0,0),
        ('subjective unknown',None,True,1,1),
        ('feedback only one way',True,True,0,1)]:
        goals=dict(T=teacher,S=student,K=False)
        e={('T','S'):from_teacher,('S','T'):from_student}
        print(kind,'weak/strict/larger',m1.scope_event('ST',goals,e),m1.scope_event('ST',goals,e,True),m1.scope_event('STK',goals,e))
def timing():
    # tokens = (linked interaction id, time of completed outcome). 
    # same time and same time window are separate conventions.
    def compare(t,s):
        return bool(t and s), bool(set(t)&set(s)), any(x==y for x,_ in t for y,_ in s)
    for student in [[(1,1)],[(1,2)],[(2,1)],[(2,2)],[]]:
        print('teacher 1/1, student',student,'aggregated / simultaneous / linked within time window',compare([(1,1)],student))
def orientation():
    # S=student wants their solution recognized, T wants to see an independent demonstration.
    # Believed chance of satisfying two linked aims. Alternative: existing unlinked opportunity at .4 on both.
    w=[gate(1,0),gate(1,1,Q(0)),gate(0,1)]
    choices=[{'exchange':(1,1),'else':(.4,.4)},{'exchange':(.9,.6),'else':(.2,.1)}]
    ct=Counter()
    for ws,wt in product(w,w):
        yes=(select(ws,choices[0])==select(wt,choices[1])=='exchange')
        for delivered in (False,True):
            r=m1.scope_event('ST',dict(S=yes and delivered,T=yes),{('S','T'):1,('T','S'):1},True)
            assert r==delivered
            ct[delivered,r]+=1
    print('orientation pairs, delivered-candidate',ct)
def robustness(rows):
    blocks=[]
    for grade,cap,idx in product((.6,.7,.8),(.6,.7,.8),range(3)):
        ct=summary(rows,grade,cap,exam=idx)['all']
        blocks.append(ct)
    print('all combinations',len(blocks),'min in each quadrant',[(k,min(ct[k] for ct in blocks)) for k in product((True,False),repeat=2)])
    obs=Counter()
    for name,seed,b,s,a,r,n in rows:
        pre=b&(s[1:]>=.7).all(0)
        post=a&(r[1:]>=.7).all(0)
        gain=bool((post&~pre).any())
        good=bool((r[0,:2]>=.7).all())
        if good and not gain:
            obs['known AB already']+=int(all(pre[:2]))
            obs['saved nothing new']+=int((a==b).all())
            obs['all 3 known']+=int(pre.all())
        if gain and not good:
            obs['new A or B plus no approval']+=int(any((post&~pre)[:2]))
    print(obs)
    # chronological comparison: before lesson vs after; no reports are measured.
    print('if teacher cannot deliver, all positive events lose one criterion:', sum(summary(rows)['all'][True,x] for x in (True,False)))
if __name__=='__main__':graph();timing();orientation();robustness(study())
