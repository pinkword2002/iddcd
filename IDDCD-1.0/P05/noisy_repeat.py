from triggers import *
def stress(p,budget,rep):
    exacts=0;stopped=0;meanflips=0;met=0;total=0
    for latch,i,letter in product([False,True],range(30),ALPHA):
        s=130000+3*i+letter
        env=instr(i,letter,latch)
        rng=Random(s+6752586+int(latch)*173071)
        count=0
        def receive(w,x,g):
            nonlocal count
            count+=1
            y=env.pred(w,x)
            if count>513 and rng.random()<p:y=-y
            return y==g
        q=CheckOld(receive,512,s)
        q.learn()
        assert q.trials==512
        q.limit=budget
        w=(letter,)*13;x=0
        y=q.ask(w,x)
        assert q.trials==513 and y!=q.m.pred(w,x)
        try:
            q.repeat=rep
            q.fork(w,x,y)
            rnd=Random(s+975432)
            while q.trials<budget:
                w=tuple(rnd.choices(ALPHA,k=rnd.randrange(4,13)))
                x=rnd.randrange(32)
                y=q.ask(w,x)
                if y!=q.m.pred(w,x):q.fork(w,x,y)
        except End:pass
        assert q.trials==count
        exacts+=exact(env,q.m);stopped+=q.fail=='inconsistent'
        met+=scorelabel(q,env) is not None
        total+=1
    print('P(flipped after trigger)',p,budget,rep,'total',total,'final exact',exacts,'ever exact',met,'halted due to inconsistency',stopped)
for p,bud,r in [(0,1024,3),(.01,1024,3),(.01,2046,1),(.01,2046,3),(.05,2046,3)]:stress(p,bud,r)
