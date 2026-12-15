from p6 import *
from math import prod
# Enumerate the fixed choices up to 8 probes as an exact control.
# Different signal types index disjoint families. The zero response class includes the static environment.
def groupcount(n):
    res=Counter()
    fixed={}
    for sub in combinations(range(16),n):
        word=sum(1<<j for j in sub)
        outputs=Counter(word&row for row in LOCAL)
        nz=sum(1 for y in outputs if y)
        unique=sum((v==1 and y!=0) for y,v in outputs.items())
        empty=int(0 not in outputs)
        res[nz,unique,empty]+=1
        fixed[nz,unique,empty]=sub
    assert sum(res.values())==comb(16,n)
    return res,fixed
LOCAL=[sum(TARGET[j][i]<<j for j in range(16)) for i in range(1,17)]
def schedule(n,groups):
    count=hit=bestguess=0;maxu=maxg=0;example=None
    for a in range(n+1):
        for b in range(n+1-a):
            c=n-a-b
            G=[groups[k] for k in (a,b,c)]
            for row in product(*(z[0].items() for z in G)):
                weight=prod(v for k,v in row)
                classes=1+sum(k[0] for k,v in row)
                ident=sum(k[1] for k,v in row)+int(all(k[2] for k,v in row))
                hit+=ident*weight;bestguess+=classes*weight;count+=weight
                if ident>maxu:
                    maxu=ident
                    example=tuple(tuple(A[16*i+j].nm() for j in G[i][1][k]) for i,(k,_) in enumerate(row))
                maxg=max(maxg,classes)
    assert count==comb(48,n)
    if n<=3:
        checks=[]
        for l in combinations(range(48),n):
            sizes=Counter(tuple(TARGET[j][i] for j in l) for i in range(49))
            checks.append((len(sizes),sum(1 for v in sizes.values() if v==1)))
        assert sum(a for a,b in checks)==bestguess and sum(b for a,b in checks)==hit
    print('k',n,'num',count,'random unique',hit/count/49,'random guess',bestguess/count/49,'max unique',maxu,'max guess',maxg, 'example',example)
def controls():
    total=0;decisions=0;changed=0;replays=[]
    for t in range(49):
        m,tr=run(t,limit=16)
        x,tr2=run(t,strategy='deficit',limit=16)
        assert tr2==tr
        observed=ALL
        for i,y,b,a in tr:
            assert b==observed
            assert a==b&MASK[i] if y else a==b&~MASK[i]
            for j in range(-1,48):
                assert abs(info(b,j)-discrepancy(b,j))<1e-10
            # Replay the same sensory record without an action selection mechanism
            observed=sum(1<<v for v,h in enumerate(TRUE) if (observed>>v)&1 and sig(h,A[i].word())==y)
            assert a==observed
            decisions+=1
        assert observed==(1<<t)
        replays.append(t)
        # Test all unseen words living in another prefix and all 32 held out P4 cards, separately.
        for w in SUFFIX:
            for card in range(32,64):
                assert Y[14+sig(TRUE[observed.bit_length()-1],w)][card]==E[t].pred(w,card)
                total+=1
        changed+=any(pp(before,MASK[j],None)>.5 and v==0 or pp(before,MASK[j],None)<=.5 and v==1 for j,v,before,after in tr)
    print('replay',len(replays),'decisions',decisions,'testpoints',total,'at least one incorrect',changed)
    # Blind seed. Probability of activation as a function of initial belief under the specified price.
    lo=0;hi=1.
    for _ in range(60):
        z=(lo+hi)/2
        if h2(z/3)>.1:hi=z
        else:lo=z
    print('q*',hi)
    G=[groupcount(k) for k in range(9)]
    for k in range(9):schedule(k,G)
if __name__=='__main__':controls()
