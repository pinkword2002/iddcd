"""Mechanism probes. Counts are simulations, not people."""
from pathlib import Path
import copy,csv,json
import numpy as np
from .dynamics import Parameters,initiate,Person,orientation,mutual
from .rules import Environment,Pathway,RuleBank,practice,rehearse,K,F,T
from .state import interval
from .community import Community,Design


def save_csv(path,rows):
    with open(path,'w',encoding='utf-8',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=rows[0].keys());writer.writeheader();writer.writerows(rows)


def prior(w,nsteps):
    # Identical former 1.1-D Search solver on the first offer of each pool.
    import sys
    p=str(Path(__file__).resolve().parents[1]/'base11')
    sys.path.insert(0,p)
    try:
        from structures import Search,TRAIN,all_values,SEALED
        assert np.array_equal(all_values(TRAIN),F) and np.array_equal(all_values(SEALED),T)
        b=Search(w.n)
        for t in range(nsteps):
            i=w.pool[:,t,0]; x=TRAIN[i]
            pred=b.attempt(x)
            good=w.evaluate(np.full(w.n,t),i,pred)
            b.observe(x,pred,good,np.ones(w.n,bool))
        k,s=b.active_rule()
        return (T[:,k]*s==T[:,w.key]*w.sign).mean(0),b.rule>=0
    finally:
        sys.path.remove(p)


def drive_grid():
    rows=[]
    for a in (0.,.25,.5,1.):
        for u in (0.,.5,1.):
            for cost in (.15,.30,.60):
                for name,rho,gain,lapse in [('none',0.,0.,0.),('via',0.,.4,0.),
                          ('mixed',.5,.4,0.),('direct',1.,.4,0.),('lapse',0.,0.,.0474258732)]:
                    p,q=initiate(.32*a,a,u,direct=rho,gain=gain,cost=cost,lapse=lapse)
                    rows.append(dict(activation=a,novelty=u,cost=cost,route=name,p=float(p),intent=float(q)))
    return rows


def mechanism_summary(out):
    # All rows are declared settings. Two equivalent scores at fixed activation.
    u=np.linspace(0,1,100)
    via=initiate(.16,.5,u,direct=0.,gain=.8)[0]
    direct=initiate(.16,.5,u,direct=1.,gain=.4)[0]
    mixed=initiate(.16,.5,u,direct=.5,gain=.4/.75)[0]
    # The alternative direct route is exactly reproduced by a latent scalar variable.
    def score(p):
        return float(np.max(np.abs(p-direct)))
    direct_vs_hidden=initiate(.16+.4*u,.5,u,gain=0.)[0]
    # For rank tests a deficit-dependent signal and an independent signal
    # are unidentifiable when the activation never varies.
    fixed=np.stack([u,.5*u],1)
    crossed=np.vstack([np.stack([u,a*u],1) for a in (0.,.5,1.)])
    rows=drive_grid();save_csv(out/'drive.csv',rows)
    return dict(max_difference_fixed_activation=max(score(via),score(mixed)),
                hidden_alias=score(direct_vs_hidden),rank_fixed=int(np.linalg.matrix_rank(fixed)),
                rank_varied=int(np.linalg.matrix_rank(crossed)),rows=len(rows))


def skill_study(out,blocks,n):
    trials=[]
    designs=[('clean',2,0),('pair',2,.05),('triple',3,.05),('noisy',2,.15),('null',2,.5)]
    ways={'random':Pathway('random'),'coverage':Pathway('coverage'),'active':Pathway(),
          'no_compile':Pathway(compile_on=False),'no_access':Pathway(access=False),
          'no_report':Pathway(report=False),'auto_equal':Pathway(compile_on=False,access=False,bypass=True),
          'low_resource':Pathway(slots=1)}
    for setting,k,noise in designs:
        for i in range(blocks):
            w=Environment(n,39100+i,k,noise,random=setting=='null')
            # Prior is evaluated at a common fixed effort in real examples.
            if setting!='null':
                acc,adopt=prior(w,20)
                trials.append(dict(setting=setting,block=i,policy='base11',count=20,accuracy=float(acc.mean()),
                  passed=float((acc==1).mean()),issued=float(adopt.mean()),work=0,probes=0))
            for name,path in ways.items():
                a=RuleBank(n,path)
                work=0
                for t in range(1,25):
                    ix=a.choose(w.offer(a.seen),np.full(n,path.slots))
                    pred=a.predict(ix)
                    a.update(ix,pred,w.evaluate(a.seen,ix,pred),np.ones(n,bool))
                    work+=int(a.last_query_cost.sum())
                    if t not in (8,12,14,16,18,20,22,24):continue
                    acc=w.transfer(a)
                    # No stable label in the null task; only false commitment is defined.
                    trials.append(dict(setting=setting,block=i,policy=name,count=t,
                        accuracy=float(acc.mean()) if setting!='null' else '',
                        passed=float((acc==1).mean()) if setting!='null' else '',
                        issued=float(a.licensed.mean()),work=work/n,probes=a.ws.spent.mean()))
    save_csv(out/'skill_blocks.csv',trials)
    result=[]
    for setting,k,noise in designs:
        for name in (['base11'] if setting!='null' else [])+list(ways):
            for count in (8,12,14,16,18,20,22,24):
                tab=[r for r in trials if r['setting']==setting and r['count']==count]
                rows=[r for r in tab if r['policy']==name]
                if not rows:continue
                base=[r for r in tab if r['policy']=='random']
                metric='issued' if setting=='null' else 'passed'
                d=interval([r[metric]-b[metric] for r,b in zip(rows,base)])
                result.append(dict(setting=setting,policy=name,count=count,
                   accuracy='' if setting=='null' else float(np.mean([r['accuracy'] for r in rows])),
                   passed='' if setting=='null' else float(np.mean([r['passed'] for r in rows])),
                   issued=float(np.mean([r['issued'] for r in rows])),work=rows[0]['work'],
                   diff=d['mean'],low=d['low'],high=d['high']))
    save_csv(out/'skills.csv',result)
    return result


def joint_study(out,blocks,n):
    experiments={'via':(Parameters(direct=0),None),'mixed':(Parameters(),None),
        'direct':(Parameters(direct=1),None),'off':(Parameters(bonus=0),None),
        'trace':(Parameters(stock='trace'),None),'no_balance':(Parameters(stock='off'),None),
        'no_report':(Parameters(),Pathway(report=False)),
        'no_compile':(Parameters(),Pathway(compile_on=False)),
        'random':(Parameters(),Pathway('random'))}
    rows=[]
    for i in range(blocks):
        for name,(p,path) in experiments.items():
            w=Community(n,Design(seed=65100+i,context_change=True),p,path)
            w.run()
            result=w.env.transfer(w.rules)
            rows.append(dict(policy=name,block=i,tries=w.rules.seen.mean(),pairs=w.joint.mean(),
                  passed=(result==1).mean(),accuracy=result.mean(),closing=w.agent.stock.mean()))
    save_csv(out/'community_blocks.csv',rows)
    summary={}
    for name in experiments:
        sub=[r for r in rows if r['policy']==name]
        base=[r for r in rows if r['policy']=='off']
        summary[name]={k:float(np.mean([r[k] for r in sub])) for k in ('tries','pairs','passed','accuracy','closing')}
        summary[name]['vs_off']=interval([r['passed']-b['passed'] for r,b in zip(sub,base)])
    return summary


def development(out,blocks,n):
    # Same training sequence with and without a later replay, no extra answers.
    stats=[]
    for i in range(blocks):
        w=Environment(n,78100+i,3,.05)
        a,_=practice(w,20,Pathway('random',compile_on=False))
        before=w.transfer(a)
        erased=copy.deepcopy(a)
        erased.clear_episodes()
        no_trace=rehearse(erased)[0]
        changed,new=rehearse(a)
        after=w.transfer(a)
        a.clear_episodes()
        offline=w.transfer(a)
        blocked=w.transfer(a,recall=False)
        stats.append(dict(block=i,before=(before==1).mean(),after=(after==1).mean(),
            diff=(after==1).mean()-(before==1).mean(),issued=changed.mean(),
            without_memory=no_trace.mean(),after_erasing=(offline==1).mean(),
            blocked_accuracy=blocked.mean(),restored=(w.transfer(a)==1).mean()))
    save_csv(out/'replay.csv',stats)
    return {k:interval([r[k] for r in stats]) for k in stats[0] if k!='block'}


def cases(out):
    bank=[]
    for response in (.25,.75):
        for kind in ('via','mixed','direct'):
            for gate in ('standard','no_report','no_compile','low'):
                for seed in (121921,121928,121935):
                    dg=Design(seed=seed,response=response,slots=1 if gate=='low' else 2)
                    p=Parameters(direct={'via':0,'mixed':.5,'direct':1}[kind])
                    path=Pathway(slots=dg.slots,compile_on=gate!='no_compile',report=gate!='no_report')
                    w=Community(1,dg,p,path)
                    events=w.run(trace=True)
                    bank.append(dict(response=response,kind=kind,gate=gate,seed=seed,
                           test=float(w.env.transfer(w.rules)[0]),events=events))
    (out/'traces.json').write_text(json.dumps(bank,ensure_ascii=False,allow_nan=False,separators=(',',':'))+'\n')
    return len(bank)


def run(out,blocks=12,n=128):
    out=Path(out)
    out.mkdir(exist_ok=True,parents=True)
    rep={'blocks':blocks,'agents_per_block':n,'drive':mechanism_summary(out)}
    skills=skill_study(out,blocks,n)
    rep.update(community=joint_study(out,blocks,n),replay=development(out,blocks,n),traces=cases(out))
    (out/'simulation.json').write_text(json.dumps(rep,indent=2,allow_nan=False)+'\n')
    return rep
