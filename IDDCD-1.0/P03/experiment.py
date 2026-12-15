"""Constructed P3 scenarios. All outputs are synthetic, deterministic and unitless."""
from pathlib import Path
from dataclasses import replace, asdict
from itertools import product
from math import exp,log
import csv,json,sys
from model import Need,Frame,Config,State,run,pressure,integrate,legacy_probe,replay
GOAL=Frame(kind='goal',event='task',actual=False,belief=True,psychological=True,channels=(1.,0.,0.,0.))
RULES=('base','amp','path','both','direct','saturating')
def challenge(b=.5,x=1.):
    # Single unmet residual of 0.5; restricted share varies. Trace disabled in this phase.
    return Frame(needs=(Need(residual=.5,restricted=2*b),),gap=x)
def opportunity(m=1.):
    # No initial restriction. An independently specified susceptible opportunity.
    return Frame(needs=(Need(residual=.5,link=m),))
def correction(early=True,n=5,m=1.,b=.5):
    return [GOAL if early else Frame(),challenge(b,float(early))]+[opportunity(m)]*n

def factorial():
    rows=[]
    for rule,b,x,m in product(RULES,[0.,.25,.5],[0.,1.],[0.,1.]):
        c=Config(rule=rule)
        a,z=run([challenge(b,x),opportunity(m)],c)
        rows.append(dict(rule=rule,base=b,gap=x,link=m,immediate_P=a['pressure'],
                         immediate_G=a['growth'],next_P=z['pressure'],next_G=z['growth'],
                         next_trace_input=z['pre_trace'],final_stock=z['end']))
    return rows
def recall_trial(n=8,c=Config(),fixed=False,allow=True):
    # For the equal-first-episode comparison, a constant rate is applied to all retrievals.
    frames=[GOAL]
    for _ in range(n):
        frames.extend([Frame(),Frame(kind='recall',event='task',permission=allow,channels=(1.,0.,0.,0.))])
    rows=run(frames,c)
    result=[]
    for j in range(n+1):
        if fixed and j>0:
            r=integrate(result[-1]['end'],0,c.rate*c.recall if allow else 0.)
        else:r=rows[2*j]
        result.append(dict(index=j,start=r['start'],release=r['release'],end=r['end'],
                           released_fraction=r['release']/r['start'] if r['start'] else 0.))
    return result
def sensitivity():
    grid=[]
    for r,a,k,rho in product([.1,.2,.3,.4,.5],[0.,.5,1.,1.5,2.],[0.,.2,.4,.6,.8,1.],[0.,.25,.5,.75,.9]):
        c=Config(amp=a,kappa=k,rho=rho,rate=-log(1-r))
        left=run(correction(True,5),c)
        right=run(correction(False,5),c)
        dif=[x['end']-y['end'] for x,y in zip(left[1:],right[1:])]
        expected=[-100*r+40*.5*(a+k*(1-rho**n)) for n in range(6)]
        grid.append(dict(r=r,alpha=a,kappa=k,rho=rho,diff0=dif[0],diff1=dif[1],
            diff2=dif[2],diff5=dif[5],diff_limit=-100*r+20*(a+k),
            sign_flip_by_2=int(dif[0]<-1e-9 and dif[2]>1e-9),
            sign_flip_by_5=int(dif[0]<-1e-9 and dif[5]>1e-9),
            max_formula_error=max(abs(p-q) for p,q in zip(dif,expected)),
            max_history_error=max(abs(replay(left)-left[-1]['end']),abs(replay(right)-right[-1]['end']))))
    return grid

def legacy():
    # P2 independent-probe design: first slot adds .25 P1 units, followed by goal slots.
    codes=['000','0A0','0B0','A00','B00','AA0','BB0','AB0','BA0','0AA','0BB','0AB','0BA','ABB','BAA']
    out=[]
    for code in codes:
        z=[challenge(.5,0.) if code[0]!='0' else Frame()]
        for i,k in enumerate(code[1:]):
            z.append(replace(GOAL,event=k+str(i),actual=True) if k!='0' else Frame())
        last=run(z,Config(gamma=50.,rate=log(2.)))[-1]['end']
        out.append(dict(code=code,final_D=last,choice_probability=legacy_probe(last)))
    return out

def p1_action(d,bias=.61):
    # Fixed P1 first-round decision, not a repeat of the adaptive loop.
    q_self=.90+.35*(d/100)
    q_peer=.40+bias
    scores=(.95*q_self+.10*q_peer-.04,.10*q_self+.95*q_peer-.04)
    return dict(q_self=q_self,q_peer=q_peer,propose=scores[0],defer=scores[1],
                action='propose' if scores[0]>=scores[1] else 'defer')
def structure_cases():
    # Q15 specifically. A neutral opportunity without an unfulfilled residual is different
    # from one in which a potentially linked need is present.
    out=[]
    for rule in RULES:
        for label,n in [('all_satisfied',Need()),('unlinked_need',Need(residual=.5)),
                 ('linked_need',Need(residual=.5,link=1.)),('linked_but_accepted',Need(residual=.5,link=1.,acceptance=1.,emotional=1.))]:
            for x in (0.,1.):
                c=Config(rule=rule)
                a,b=run([Frame(needs=(Need(),),gap=x),Frame(needs=(n,))],c)
                out.append(dict(rule=rule,scenario=label,x=x,G_now=a['growth'],G_later=b['growth'],
                                total=b['end'],probe=legacy_probe(b['end'])))
    return out

def stability():
    results=[]
    for g,v in product([0.,20.],[0.,-log(.7)]):
        for n in [1,10,100,1000]:
            d=100.
            for _ in range(n):d=integrate(d,g,v)['end']
            exact=100*exp(-v*n)+g*(1-exp(-v*n))/v if v else 100+g*n
            results.append(dict(growth_rate=g,rate=v,rounds=n,stock=d,analytic=exact,
                         abs_error=abs(exact-d),limit='unbounded' if v==0 and g>0 else g/v if v>0 else 100.))
    return results
def settlements():
    result=[]
    for timing,steps in product(['continuous','end'],[1,2,4,8,16,64]):
        d=100.;r=0.
        for i in range(steps):
            z=integrate(d,40.,-log(.7),1./steps,timing=timing)
            d=z['end'];r+=z['release']
        result.append(dict(timing=timing,substeps=steps,growth=40.,release=r,final_stock=d))
    return result
def activation():
    scenarios=[]
    for channel in range(4):
        u=tuple(float(i==channel) for i in range(4))
        for kind in ['maintain','recall']:
            for allow in ([None] if kind=='maintain' else [True,False]):
                frames=[GOAL]+([] if kind=='maintain' else [Frame()])
                frames.append(Frame(kind=kind,event='task',channels=u,permission=allow))
                row=run(frames)[-1]
                scenarios.append(dict(channel=channel,kind=kind,allow=allow,release=row['release'],end=row['end']))
    return scenarios

def write_csv(folder,name,rows):
    with (folder/(name+'.csv')).open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0].keys()))
        w.writeheader()
        for row in rows:
            w.writerow({k:format(v,'.12g') if isinstance(v,float) else v for k,v in row.items()})
def save(dest):
    path=Path(dest);path.mkdir(parents=True,exist_ok=True)
    times=[]
    for group,early,m in [('direct_failure',False,1.),('correction',True,1.),('correction_blocked',True,0.)]:
        for row in run(correction(early,5,m)):
            times.append(dict(group=group,**{k:row[k] for k in ['t','start','gap','pre_trace','base','mediated',
                 'amplified','pressure','growth','release','end']},p_legacy=legacy_probe(row['end'])))
    write_csv(path,'trajectories',times)
    write_csv(path,'factorial',factorial())
    write_csv(path,'no_initial_obstruction',structure_cases())
    write_csv(path,'decision_probe',[dict(group=t['group'],t=t['t'],D=t['end'],p=t['p_legacy'],
           **p1_action(t['end'])) for t in times])
    write_csv(path,'recall',[dict(rule=name,**x) for name,fixed,allow in [('fading',False,True),
              ('equal_strength',True,True),('no_restart',False,False)] for x in recall_trial(12,fixed=fixed,allow=allow)])
    write_csv(path,'activation',activation())
    write_csv(path,'p2_shared',legacy())
    grid=sensitivity()
    write_csv(path,'sensitivity',grid);write_csv(path,'stability',stability())
    write_csv(path,'settlements',settlements())
    # P1 log after scaling D by 100; cumulative effect can be replayed as event history.
    configs={'notice':'Synthetic calculations only. No participant data, no fitting or clinical measure.',
             'settings':asdict(Config()),'correction_script':[asdict(z) for z in correction(True)],
             'no_prior_claim_script':[asdict(z) for z in correction(False)]}
    report={'grid_size':len(grid),'initially_lower':sum(row['diff0']<-1e-9 for row in grid),
            'flips_2':sum(row['sign_flip_by_2'] for row in grid),'flips_5':sum(row['sign_flip_by_5'] for row in grid),
            'max_analytic_error':max(row['max_formula_error'] for row in grid),
            'max_history_error':max(row['max_history_error'] for row in grid),
            'trajectory':{k:[row['end'] for row in times if row['group']==k] for k in ('direct_failure','correction','correction_blocked')},
            'recall_limit':70*exp(-Config().rate*Config().recall/(1-Config().recall)),
            'first_samples':[x['end'] for x in recall_trial(4)],
            'equilibrium_if_simultaneous':20/Config().rate,'continuous_example':settlements()[0],
            'p2_default_count':len(legacy())}
    for key,doc in [('inputs',configs),('summary',report)]:
        (path/(key+'.json')).write_bytes((json.dumps(doc,ensure_ascii=False,indent=2,allow_nan=False)+'\n').encode())
    return report
if __name__=='__main__':
    print(json.dumps(save(sys.argv[1] if len(sys.argv)>1 else 'rerun'),indent=2))
