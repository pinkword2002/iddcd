from core import *
import time
def show(tag,rows):
    print(tag,'N',len(rows),'  ',{k:round(mean(x[k] for x in rows),5) for k in rows[0]})
def group(name,rows,field='n'):
    for n in sorted({r[field] for r in rows}):
        show(name+' '+str(n),[z for z in rows if z[field]==n])
    show(name+' all',rows)
def transfer(o,t,seed,alter=False):
    # inject entirely new readout for each latent state, changing the signal semantics in condition 2
    rng=Random(seed+324809)
    old=set(j//2 for j in o.O)
    out=tuple(2*k+rng.randrange(2) for k in rng.sample(sorted(set(range(7,22))-old),o.n))
    T=tuple((r[1],r[2],r[0]) for r in o.T) if alter else o.T
    env=FSM(T,out)
    # give the retained program only membership actions on its own learned representatives
    update=Agent(feedback_for(env),64,seed+439000)
    transferred=t.relabel([update.classify(w) for w in t.R])
    cost=update.trials
    assert cost<=48
    cold=fit(env,seed+439000,limit=256)
    tests=natural(env,seed+201003,80)
    # reserved random validation using new training questions, never the long test
    rng=Random(seed+133719)
    val=[(tuple(rng.choices(ALPHA,k=rng.randrange(13,21))),rng.randrange(32)) for _ in range(16)]
    rejected=any(env.pred(w,x)!=transferred.pred(w,x) for w,x in val)
    return dict(n=o.n,change=int(alter),cost=cost,prior_acc=acc(t,tests),tr_eq=exact(env,transferred),tr_acc=acc(transferred,tests),
              cold_eq=exact(env,cold.budget(64)),cold_acc=acc(cold.budget(64),tests),
              cold128_eq=exact(env,cold.budget(128)),cold128_acc=acc(cold.budget(128),tests),
              cold256_eq=exact(env,cold.budget(256)),cold256_acc=acc(cold.budget(256),tests),
              reject=int(rejected),wrong_not_rejected=int(not rejected and not exact(env,transferred)))
def main():
    cases=suite()
    base=[];tr=[[],[]];alltimes=[];counts=Counter()
    for m,s in cases:
        a=fit(m,s,limit=512)
        t=a.m
        assert a.fail is None and a.maxlen<20
        paired=pairset(m,s)
        assert all(w[-12:]==z[-12:] and j==(k^1) for (w,j),(z,k) in zip(paired[::2],paired[1::2]))
        ordinary=natural(m,s)
        cost=scorelabel(a,m)
        if cost is not None:alltimes.append(cost)
        row=dict(n=m.n,ok=exact(m,t),n_found=t.n,initacc=acc(a.published[0][1],ordinary),
            pair=acc(t,paired),natural=acc(t,ordinary),static=acc(a.published[0][1],paired),
            erased=acc(t,[(w[-12:],j) for w,j in paired]),first=a.mark,
            solves=cost if cost else 513,tests=len(a.probes),peak=a.maxlen,
            nonempty=int(any(z[0] for z in a.probes)))
        assert row['static']==row['erased']==.5
        for b in [32,64,128,256,512]:row['eq'+str(b)]=int(exact(m,a.budget(b)))
        base.append(row);counts[(m.n,t.n)]+=1
        for i in [0,1]:tr[i].append(transfer(m,t,s,i))
    group('Base',base)
    print('total cost to exact min / median / max',min(alltimes),median(alltimes),max(alltimes),'max trained history',max(r['peak'] for r in base),counts)
    group('Reuse',tr[0]);group('Swap',tr[1])
    for n in [2,4,6,8]:
        seq=[x['solves'] for x in base if x['n']==n]
        print(n,min(seq),median(seq),max(seq))
    for e,s in cases:
        if e.n!=4:continue
        if e.O[0]==e.terminal((0,)) and e.terminal((0,1))!=e.terminal((1,)):
            a=fit(e,s)
            print('Working example',e,s,a.m,a.logs,a.mark,scorelabel(a,e))
            print('example 1', [(w,e.pred(w,63)) for w in [(),(0,),(1,),(0,1)]])
            break
if __name__=='__main__':main()
