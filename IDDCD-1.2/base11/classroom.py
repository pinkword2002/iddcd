"""Loop the new rules through the archived P19 practice/curriculum experiment."""
import numpy as np
from iddcd.engine import N, Skill, histories, prime, Config, design
from dynamics import Process, Rules, sigmoid


def prepared():
    right=np.zeros((N,33))
    scores=np.full((N,33),.5)
    for i in range(N):
        skill=Skill(i)
        for k in range(1,33):
            right[i,k]=skill.practice()
            scores[i,k]=skill.accuracy
    warm=np.array([[prime(h) for h in histories(i,Config())] for i in range(N)])
    # Flatten in case order, A then B. Draws shared by A/B and all variants.
    draws=[np.repeat(np.array(design()[name]).reshape(32,N),2,axis=1) for name in ('choice','reply')]
    return right,scores,warm.reshape(2*N,2),*draws


def simulate(pre,mode,refill=.3,z_enabled=True,turns=24,threshold=.08):
    right,scores,warm,draw,reply=pre
    n=len(warm)
    ix=np.arange(n)//2
    v=np.full((n,2),.5)
    e=np.zeros_like(v)
    v[:,0],e[:,0]=warm.T
    need=np.full_like(v,.8)
    tries=np.zeros(n,int)
    legacy=mode=='legacy'
    if not legacy:
        process=Process(n,Rules(mode='stock' if mode=='no_shift' else mode,
                                threshold=threshold,mutation=0. if mode=='no_shift' else .14))
    events=[]
    for j in range(turns):
        if legacy:
            act=need
            effort=need
        else:
            state=process.start(need,susceptibility=[1.,.55])
            act=state['act']
            effort=state['effort']
        drive=np.maximum(0,.5*effort+.5*e)
        if not legacy:
            drive=np.maximum(0,.5*effort+.5*np.minimum(1.,act/.10)*e)
        prob=sigmoid(((drive*v)@np.array([.7,.3])-.30)/.10)
        spoke=draw[j]<prob
        tries+=spoke
        h=np.column_stack([spoke&(reply[j]<.75),spoke&(right[ix,tries]>0)]).astype(float)
        e+=.1*((2*h-1)*(.5*act+.5*drive)-e)*spoke[:,None]
        v+=.3*(h-v)*spoke[:,None]
        if legacy:
            latent=np.zeros(n)
            react=np.zeros(n,bool)
        else:
            # Permissive proxy: a genuine reply is marked as a designated experienced
            # outcome. In the strict scenario NONE are marked. No claim about pupils.
            z=h[:,0] if z_enabled else 0.
            result=process.finish(h,accept_cog=.75,accept_em=.7,attained=z)
            latent=result['closing']
            react=((need==0)&(act>0)).any(axis=1)
        events.append((prob,spoke,react,latent))
        need=np.minimum(1.,need*(1-h)+refill)
    return dict(p=np.stack([r[0] for r in events]),spoken=np.stack([r[1] for r in events]),
                reactivated=np.stack([r[2] for r in events]),level=events[-1][3],
                tries=tries,passed=scores[ix,tries]==1.)


def run_classroom():
    pre=prepared()
    rows=[]
    for refill in (.3,0.):
        ref=simulate(pre,'legacy',refill)
        if refill==.3:
            counts=[int(ref['passed'][i::2].sum()) for i in (0,1)]
            if counts!=[858,52]:
                raise RuntimeError(f'P19 mismatch: {counts}')
        for z in (True,False):
            if z:
                options=['legacy','off','trace','stock','no_shift','replay']
            else:
                options=['off','stock','trace']
            for mode in options:
                a=ref if mode=='legacy' else simulate(pre,mode,refill,z)
                if mode=='stock':
                    primary=a
                if mode=='replay':
                    np.testing.assert_allclose(a['p'],primary['p'],atol=1e-12,rtol=0.)
                    np.testing.assert_array_equal(a['spoken'],primary['spoken'])
                for g,label in enumerate('AB'):
                    ok=a['passed'][g::2]
                    orig=ref['passed'][g::2]
                    rows.append(dict(refill=refill,designated=int(z),mode=mode,group=label,n=N,
                        mean_speech=a['tries'][g::2].mean(),pass_count=ok.sum(),pass_rate=ok.mean(),
                        gained_vs_original=(ok&~orig).sum(),lost_vs_original=(~ok&orig).sum(),
                        zero_base_reactivated_rounds=a['reactivated'][:,g::2].sum()))
    return rows


def threshold_scan():
    pre=prepared()
    rows=[]
    for threshold in (0.,.04,.08,.16,.32,.50):
        a=simulate(pre,'stock',0.,threshold=threshold)
        for g,label in enumerate('AB'):
            rows.append(dict(threshold=threshold,group=label,reactivated=a['reactivated'][:,g::2].sum(),
                             rounds=N*24,mean_speech=a['tries'][g::2].mean(),
                             passes=a['passed'][g::2].sum()))
    return rows
