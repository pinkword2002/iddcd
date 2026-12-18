"""A novel goal with no prior practice measures the predicted transfer."""
from dynamics import Process, Rules, sigmoid


def probe(mode,z,delay):
    agent=Process(1,Rules(mode=mode))
    # A shortage in goal 1. Goal 2 remains dormant for the entire conditioning phase.
    agent.start([1,0],susceptibility=[1,0])
    agent.finish([0,0])
    agent.start([1,0],susceptibility=[1,0])
    agent.finish([1.8,0],attained=z)
    for _ in range(delay):
        agent.start([0,0],susceptibility=0.)
        agent.finish([0,0])
    x=agent.start([0,0],susceptibility=[0,1])
    # Hypothetical binary probe set at cost 1, common intercept and gain in both arms.
    return float(x['act'][0,1]),float(sigmoid(4*x['effort'][0,1]-1))


def contrast():
    rows=[]
    for delay in (0,1,4,12):
        for mode in ('stock','replay','trace','off'):
            a,p=probe(mode,0,delay)
            b,q=probe(mode,1,delay)
            rows.append(dict(delay=delay,mode=mode,activation_without=a,activation_with=b,
                       p_without=p,p_with=q,change_pp=100*(q-p)))
    return rows


def example():
    model=Process(1)
    events=[('rest',[0,0],[0,0],0,[1,1]),('hidden',[1,0],[0,0],0,[1,0]),
            ('goal_only',[1,0],[1.8,0],0,[1,0]),('cross',[0,0],[0,0],0,[0,1]),
            ('simultaneous',[0,1],[0,0],1,[0,1]),('latent',[0,0],[0,0],0,[0,0]),
            ('return',[0,0],[1.8,1.8],1,[1,1])]
    rows=[]
    import numpy as np
    for t,(name,cue,supply,z,sus) in enumerate(events,1):
        model.start(cue,susceptibility=sus,awareness=int(name!='hidden'))
        r=model.finish(supply,attained=z)
        row=dict(t=t,event=name,z=z)
        for key in ('opening','growth','release','closing'):
            row[key]=r[key][0]
        for key in ('act','reported','satisfaction','pressure','next_mutation','next_habit'):
            for j,value in enumerate(r[key][0],1):
                row[f'{key}_{j}']=value if np.isfinite(value) else ('NA' if key=='satisfaction' else 'hidden')
        rows.append(row)
    return rows
