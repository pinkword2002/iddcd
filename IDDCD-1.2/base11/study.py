"""Fit on separate procedurally generated worlds, then test on 1.1 B's original schedule."""
import csv
from pathlib import Path
import numpy as np
from learner import Student, Policy, Meta, EXPERTS
from world import World
from iddcd import growth as g
from iddcd.engine import prime, N
import classroom

DEST=Path(__file__).resolve().parent/'results'
DEST.mkdir(exist_ok=True)
BONUS=.12

def save(name,rows):
    with open(DEST/(name+'.csv'),'w',newline='',encoding='utf-8-sig') as f:
        out=csv.DictWriter(f,fieldnames=rows[0].keys())
        out.writeheader()
        out.writerows(rows)

def course(seed,n,t=24,assessment=False):
    """External simulator. Practice order does not depend on feedback in this task.
    Precompute per-practice outcomes without exposing the table to the learner."""
    rng=np.random.default_rng(seed)
    right=np.zeros((n,t+1))
    scores=np.full((n,t+1),.5) if assessment else None
    for k in range(n):
        case=g.Case(int(rng.integers(15)),int(rng.choice([-1,1])),seed*1000+k)
        learner=g.Learner()
        for u,(x,y) in enumerate(case.history()[:t],1):
            pred=learner.act(x)
            good=bool(y==pred)
            right[k,u]=good
            learner.observe(x,pred,good)
            if assessment and learner.rule is not None and scores[k,u]==.5:
                scores[k,u:]=g.evaluate(learner,case)

    warm=np.array([prime(rng.random(12)<p) for p in rng.uniform(.15,.85,n)])
    change=rng.random(n)<.4
    level=rng.uniform(.15,.9,n)
    rate=np.where((np.arange(t)[:,None]>=t//2)&change,1-level,level)
    return dict(right=right,warm=warm,reply=rng.random((t,n)),draw=rng.random((t,n)),rate=rate,
                case=np.arange(n),score=scores)

def archive(pre,rate=.75):
    right,scores,warm,draw,reply=pre
    return dict(right=right,warm=warm,reply=reply[:24],draw=draw[:24],
                rate=np.broadcast_to(rate,(24,len(warm))),case=np.arange(len(warm))//2,score=scores)

def simulate(data,policy=Policy(),world=None,prior=None,forced=None,designated=True,record=False):
    n=len(data['warm'])
    t=len(data['draw'])
    s=Student(data['warm'],policy,world,prior)
    k=np.zeros(n,int)
    log=[]
    for j in range(t):
        a=s.decide()
        speak=(data['draw'][j]<a['p']) if forced is None else forced[j].copy()
        k+=speak
        reply=speak&(data['reply'][j]<data['rate'][j])
        good=speak&(data['right'][data['case'],k]>0)
        h=np.column_stack([reply,good]).astype(float)
        z=h[:,0] if designated else 0.
        f=s.feedback(speak,h,z)
        row=dict(p=a['p'],spoke=speak,y=h,expected=a['expected'],closing=f['closing'],bonus=a['intrinsic'])
        if record:
            row.update(x=a['obs'],xnext=s.observation(),forecasts=a['forecasts'],opening=a['opening'],
                       value=a['value'],growth=f['growth'],release=f['release'],activation=a['act'])
        log.append(row)
    result={name:np.stack([r[name] for r in log]) for name in log[0]}
    result['attempts']=k
    if data['score'] is not None:
        result['accuracy']=data['score'][data['case'],k]
        result['passed']=result['accuracy']==1.
    return result

def development(seed,n,world=None):
    assert 0< n <= 999 and seed>=701
    d=course(seed,n)
    forced=d['draw']<.62
    r=simulate(d,world=world,forced=forced,record=True)
    return {k:np.concatenate(r[k]) for k in ['x','xnext','spoke','y','forecasts']}

def prepare():
    train=development(701,512)
    w=World().train(train['x'],train['spoke'],train['xnext'])
    cal=development(702,256)
    w.calibrate(cal['x'],cal['spoke'],cal['y'])
    w.save(DEST/'world.npz')
    meta=Meta()
    rows=[]
    for task in range(8):
        d=development(710+task,96,w)
        query=d['spoke']&(d['x'][:,14]>=4/12)
        ll=meta.finish_task(d['forecasts'][query],d['y'][query])
        for i,k in enumerate(EXPERTS):
            rows.append(dict(task=task+1,expert=k,n=int(query.sum()),reply_loss=ll[i,0],correct_loss=ll[i,1],
                             reply_weight=meta.prior()[i,0],correct_weight=meta.prior()[i,1]))
    save('meta',rows)
    prior=meta.prior()
    np.savetxt(DEST/'prior.csv',prior,delimiter=',',header='reply,correct',comments='')
    # Calibrate an incentive independent of uncertainty to match *development* participation.
    d=course(720,480)
    target=simulate(d,Policy('meta',BONUS),w,prior)['attempts'].mean()
    controls={}
    for how in ('flat','count'):
        lo,hi=0.,BONUS
        for _ in range(14):
            mid=(lo+hi)*.5
            v=simulate(d,Policy('meta',mid,incentive=how),w,prior)['attempts'].mean()
            if v<target:lo=mid
            else:hi=mid
        controls[how]=(lo+hi)/2
    save('matched',[dict(control=k,bonus=v,target_attempts=target,
          achieved=simulate(d,Policy('meta',v,incentive=k),w,prior)['attempts'].mean()) for k,v in controls.items()])
    return w,prior,controls

def scoring(pre,w,prior):
    rows=[]; quality=[]
    for setting,rate in [('fixed',.75),('reversal',np.where(np.arange(24)[:,None]<12,.85,.15))]:
        d=archive(pre,rate)
        # 16 predetermined attempts and 8 silences per sequence. Counterfactual outcomes
        # of silent rounds never enter any forecast.
        mask=np.broadcast_to((np.arange(24)%3!=2)[:,None],d['draw'].shape)
        r=simulate(d,world=w,forced=mask,record=True)
        for label in (*EXPERTS,'uniform','meta','history'):
            pred=r['forecasts'][mask]
            if label in EXPERTS:q=pred[:,EXPERTS.index(label)]
            elif label=='history':q=w.history(r['x'][mask])
            elif label=='uniform':q=pred.mean(1)
            else:q=(pred*prior).sum(1)
            q=np.clip(q,1.e-6,1-1.e-6)
            y=r['y'][mask]
            loss=-(y*np.log(q)+(1-y)*np.log1p(-q))
            br=(y-q)**2
            rows.append(dict(setting=setting,model=label,n=len(y),reply_nll=loss[:,0].mean(),
                           correct_nll=loss[:,1].mean(),mean_nll=loss.mean(),brier=br.mean()))
        x=r['x'].reshape(-1,r['x'].shape[-1])
        ycode=w.target(r['xnext'].reshape(x.shape))
        pred=w.latent(x,mask.ravel())
        other=w.latent(x,~mask.ravel())
        quality.append(dict(setting=setting,n=len(x),mse=np.mean((pred-ycode)**2),
               reversed_action_mse=np.mean((other-ycode)**2),copy_mse=np.mean((w.target(x)-ycode)**2),
               latent_std_min=pred.std(0).min(),target_std_min=ycode.std(0).min()))
    save('forecast',rows)
    save('embedding',quality)

def compare(pre,w,prior,controls):
    d=archive(pre)
    old=classroom.simulate(pre,'stock')
    baseline=simulate(d)
    for k,l in [('p','p'),('spoken','spoke'),('level','closing'),('tries','attempts'),('passed','passed')]:
        np.testing.assert_allclose(old[k],baseline[l][-1] if l=='closing' else baseline[l],rtol=0.,atol=1.e-12)
    assert [int(baseline['passed'][i::2].sum()) for i in [0,1]]==[1514,398]
    models={'base':Policy(),'history':Policy('history'),'history_plus':Policy('history',BONUS),'explore':Policy('delta',BONUS),
            'beta':Policy('beta'),'direct':Policy('direct'),'latent':Policy('latent'),
            'uniform':Policy('uniform'),'meta':Policy('meta'),'combined':Policy('meta',BONUS),
            **{k+'_plus':Policy(k,BONUS) for k in ('direct','latent','uniform','switch','beta')},
            **{k:Policy('meta',v,incentive=k) for k,v in controls.items()}}
    rows=[]; example=[]; raw={}
    for case in ('standard','z_off','reversal','same12'):
        sample=archive(pre,np.where(np.arange(24)[:,None]<12,.85,.15) if case=='reversal' else .75)
        mask=None if case!='same12' else np.broadcast_to(np.arange(24)[:,None]%2==0,sample['draw'].shape)
        base=None
        for name,cfg in models.items():
            r=simulate(sample,cfg,w,prior,forced=mask,designated=case!='z_off',
                       record=case=='standard' and name in ('base','direct_plus','combined','history_plus'))
            if base is None:base=r
            if case=='same12':
                np.testing.assert_array_equal(r['accuracy'],base['accuracy'])
            if case=='standard':
                raw[name+'_pass']=r['passed']
                raw[name+'_attempts']=r['attempts']
                if name in ('base','direct_plus','combined','history_plus'):
                    for i in (0,1):
                        for t in range(24):
                            example.append(dict(case=1,group='AB'[i],model=name,t=t+1,
                                need1=r['activation'][t,i,0],need2=r['activation'][t,i,1],
                                expect_reply=r['expected'][t,i,0],expect_correct=r['expected'][t,i,1],
                                net=r['value'][t,i],bonus=r['bonus'][t,i],p=r['p'][t,i],
                                draw=d['draw'][t,i],speak=int(r['spoke'][t,i]),
                                reply=int(r['y'][t,i,0]) if r['spoke'][t,i] else '',
                                correct=int(r['y'][t,i,1]) if r['spoke'][t,i] else '',
                                opening=r['opening'][t,i],growth=r['growth'][t,i],release=r['release'][t,i],
                                closing=r['closing'][t,i]))
            for group,idx in [('A',slice(0,None,2)),('B',slice(1,None,2)),('all',slice(None))]:
                ok=r['passed'][idx];ref=base['passed'][idx]
                rows.append(dict(setting=case,model=name,group=group,n=len(ok),passed=int(ok.sum()),
                  rate=ok.mean(),gain=int((ok&~ref).sum()),lost=int((ref&~ok).sum()),
                  attempts=r['attempts'][idx].mean(),new_accuracy=r['accuracy'][idx].mean(),
                  replies=r['y'][:,idx,0].sum(0).mean(),correct=r['y'][:,idx,1].sum(0).mean(),
                  final_D=r['closing'][-1,idx].mean(),mean_bonus=r['bonus'][:,idx].mean()))
    save('actions',rows)
    save('case1',example)
    np.savez_compressed(DEST/'paired.npz',**raw)
    return rows

if __name__=='__main__':
    world,weights,controls=prepare()
    pre=classroom.prepared()
    scoring(pre,world,weights)
    compare(pre,world,weights,controls)
    print('Archived classroom and agreed-practice checks passed.')
