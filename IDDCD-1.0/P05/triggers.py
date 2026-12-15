from revisit import *
def instr(i,letter,latch):
    m=threshold(13,14+i,letter)
    if latch:
        m=FSM(m.T[:-1]+((13,13,13),),m.O)
    return m
class Original(Agent):
    pass
def run_extra(m,seed,letter,kind,budget):
    cls=CheckOld if kind in ('review','widen') else Agent
    g=cls(feedback_for(m),512,seed)
    g.learn()
    assert len(g.memory)==512 and g.maxlen==12 and g.m.n==1
    g.limit=budget
    rnd=Random(seed+975432)
    def rs():
        if kind=='widen':
            for k in range(1,21):
                for a in ALPHA:yield (a,)*k,0
        elif kind!='normal':
            yield (letter,)*13,0
        while True:
            yield tuple(rnd.choices(ALPHA,k=rnd.randrange(4,13))),rnd.randrange(32)
    try:
        for w,x in rs():
            y=g.ask(w,x)
            if y!=g.m.pred(w,x):
                if g.mark is None:g.mark=g.trials
                g.fork(w,x,y)
            if g.trials>=budget:break
    except End:pass
    return g
def batch():
    rows=[]
    for latch in [False,True]:
        for i,letter in product(range(30),ALPHA):
            s=130000+3*i+letter
            env=instr(i,letter,latch)
            other=instr(i,letter,not latch)
            # observational equivalence for 512 ordinary probes and the trigger, then divergence
            base=fit(env,s,512)
            assert all(other.pred(w,x)==v for (w,x),v in base.memory.items())
            w=(letter,)*13
            assert env.terminal(w)==other.terminal(w)!=env.terminal(())
            assert env.terminal(w+((letter+1)%3,))!=other.terminal(w+((letter+1)%3,))
            assert len(indistinguishable(env,other))==14
            row={'kind':int(latch)}
            for mode in ['normal','trigger','review','widen']:
                g=run_extra(env,s,letter,mode,1024)
                hit=scorelabel(g,env)
                row[mode]=(int(hit is not None),g.m.n,hit,g.mark,g.maxlen)
                if hit:proof(env,g.m)
            rows.append(row)
    for group in (0,1,2):
        rr=[r for r in rows if group==2 or r['kind']==group]
        for mode in ['normal','trigger','review','widen']:
            ok=[r[mode] for r in rr if r[mode][0]]
            print(group,len(rr),mode,'exact',len(ok),'mean states',round(mean(z[mode][1] for z in rr),2),
                'extra min/median/max',tuple(f(z[2]-513 for z in ok) for f in [min,median,max]) if ok else '-',
                'max probe len',max(z[mode][-1] for z in rr))
if __name__=='__main__':batch()
