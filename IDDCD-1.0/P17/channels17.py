from capabilities import *
def run():
    stats=Counter();samples=Counter()
    for wn in P['worlds']:
        for seed in SEEDS:
            w=m1.make_world(seed,wn)
            x,y,n=hidden(w)
            results=[]
            for method in ('dynamic','no_access'):
                agent,t=m1.learn(w,method,CFG)
                stored,scores=evaluate(agent,x,y)
                reached=bool((scores[0,:2]>=.7).all())
                # feedback delivered and experienced is explicitly assumed, no introspection required
                linked=m1.scope_event('TS',{'T':reached,'S':reached},{('S','T'):1,('T','S'):1},True)
                results.append((linked,agent.stored))
            stats[results[0][0],results[1][0]]+=1
            samples[tuple(results[0][1])==tuple(results[1][1])]+=1
    print('M1 prior internal c active vs signal silenced',stats,'same rules',samples)
if __name__=='__main__':run()
