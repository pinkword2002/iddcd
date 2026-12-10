"""E117: synthetic sequential measurement calibration; Python 3, numpy scipy pandas."""
import os
os.environ['OPENBLAS_NUM_THREADS']='1';os.environ['OMP_NUM_THREADS']='1'
import numpy as np,pandas as pd,json,time
from scipy.special import expit
from scipy.stats import binom
from pathlib import Path
ROOT=Path(__file__).parent
T=240; N=6; S=4; COST=.03; HAZARD=.02
WORLDS=['stable_clean','stable_shared','abrupt','return','staged','all_proxy','nontransfer']
Q=[0,.35,.35,1]; SHARED=[False,False,True,True]; E=.08
ANCHORS=np.array([[.15,.95],[.95,.15],[.15,.15],[.95,.95]])
K=np.arange(9); P=expit((2*K-8)*np.log(.65/.35)); PK=(binom.pmf(K,8,.65)+binom.pmf(K,8,.35))/2
Y=np.array([(a,b) for a in range(N+1) for b in range(N+1)]); NY=len(Y)
TRANS=np.full((S,S),HAZARD/(S-1));np.fill_diagonal(TRANS,1-HAZARD)
def pmf(v,b,s):
    p=v*b; clean=np.array([.05+.9*b,expit(6*(v-.5))]);proxy=np.array([.05+.9*p,expit(6*(p-.5))]);clean=(1-E)*clean+E*.5;proxy=(1-E)*proxy+E*.5
    def f(x):return binom.pmf(Y[:,0],N,x[0])*binom.pmf(Y[:,1],N,x[1])
    return (1-Q[s])*f(clean)+Q[s]*f(proxy) if SHARED[s] else f((1-Q[s])*clean+Q[s]*proxy)
L=np.array([[[pmf(v,b,s) for v,b in [(1,p),(p,1),(np.sqrt(p),np.sqrt(p))]] for p in P] for s in range(S)]).transpose(0,1,3,2)
C=np.array([[pmf(v,b,s) for v,b in ANCHORS] for s in range(S)]).transpose(1,0,2)
J=(L*PK[None,:,None,None]/3).reshape(S,-1,3);D=(2*J-J.sum(-1,keepdims=True)).reshape(S,-1)
def value(w):
    a=(w@D).reshape(-1,len(P)*NY,3);return np.maximum(a.max(-1),0).sum(-1)
G=10; GRID=np.array([(a,b,c,G-a-b-c) for a in range(G+1) for b in range(G-a+1) for c in range(G-a-b+1)])/G
lookup=np.full((G+1,)*4,-1,dtype=int)
for i,g in enumerate(GRID):lookup[tuple(np.rint(g*G).astype(int))]=i
base=value(GRID); VOI=[]; INFO=[]
def entropy(x):return -(x*np.log(np.maximum(x,1e-300))).sum(-1)
for a in range(len(ANCHORS)):
    joint=GRID[:,None,:]*C[a].T[None,:,:]; prob=joint.sum(-1); post=joint/prob[:,:,None]
    VOI.append((prob*value(post.reshape(-1,S)).reshape(len(GRID),NY)).sum(1)-base)
    INFO.append(entropy(GRID)-(prob*entropy(post)).sum(1))
VOI=np.maximum(np.stack(VOI,1),0);INFO=np.maximum(np.stack(INFO,1),0)
def grididx(w):
    x=w*G; z=np.floor(x).astype(int); r=G-z.sum(1); order=np.argsort(-(x-z),axis=1,kind='stable')
    for j in range(S):
        ii=np.flatnonzero(r>j);z[ii,order[ii,j]]+=1
    return lookup[tuple(z.T)]
def streams(seeds):
    rows=[]
    for wi,world in enumerate(WORLDS):
      for seed in seeds:
        rng=np.random.default_rng(np.random.SeedSequence([seed,wi]));r=np.zeros(T,int)
        if world=='stable_shared':r[:]=2
        if world in ['abrupt','nontransfer']:r[80:]=2
        if world=='return':r[80:160]=3
        if world=='staged':r[60:120]=1;r[120:180]=2;r[180:]=3
        if world=='all_proxy':r[:]=3
        rc=np.zeros(T,int) if world=='nontransfer' else r.copy()
        k=rng.choice(9,T,p=PK);typ=rng.integers(0,3,T)
        def draw(probs,u):return np.minimum((u[:,None]>np.cumsum(probs,axis=1)).sum(1),NY-1)
        y=draw(L[r,k,:,typ],rng.random(T)); cal=np.stack([draw(C[a,rc],rng.random(T)) for a in range(len(ANCHORS))],1)
        rows.append((seed,world,r,rc,k,typ,y,cal))
    return rows

def run(rows,method,param=0,detail=False):
    start=time.perf_counter(); B=len(rows); r,rc,k,typ,y,cal=[np.stack([z[i] for z in rows]) for i in range(2,8)]; I=np.arange(B)
    w=np.tile([.85,.05,.05,.05],(B,1)); utility=np.zeros((B,T)); act=np.zeros((B,T),int); correct=np.zeros((B,T),bool); losses=np.zeros((B,T)); regloss=np.zeros((B,T)); regcorrect=np.zeros((B,T),bool)
    for t in range(T):
        if method=='frozen':w[:]=[1,0,0,0]
        elif method=='oracle':w=np.eye(S)[r[:,t]]
        elif t>0 and method!='static_bayes':w=w@TRANS
        likelihood=L[:,k[:,t],y[:,t],:].transpose(1,0,2)/3
        j=(w[:,:,None]*likelihood).sum(1); pred=j/j.sum(1,keepdims=True)
        w=w*likelihood.sum(2);w/=w.sum(1,keepdims=True)
        pick=pred.argmax(1);pmax=pred.max(1);cur=np.maximum(2*pmax-1,0);go=np.zeros(B,bool);anchor=np.zeros(B,int)
        if method in ['periodic','entropy','voi']:
            gi=grididx(w); info=INFO[gi]; vv=VOI[gi]
            if method=='periodic':go[:]=(t%int(param)==0);anchor=info.argmax(1)
            elif method=='entropy':go=entropy(w)>param;anchor=info.argmax(1)
            else:
                anchor=vv.argmax(1);go=np.minimum(param,T-t-1)*vv[I,anchor]>cur+COST
        commit=(~go)&((pmax>.5)|(method=='forced_bayes'));act[:,t]=np.where(go,2,np.where(commit,1,0))
        correct[:,t]=pick==typ[:,t];utility[:,t]=np.where(go,-COST,np.where(commit,np.where(correct[:,t],1.,-1.),0.))
        losses[:,t]=-np.log(np.maximum(pred[I,typ[:,t]],1e-300));regloss[:,t]=-np.log(np.maximum(w[I,r[:,t]],1e-300));regcorrect[:,t]=w.argmax(1)==r[:,t]
        if go.any():
            ii=np.flatnonzero(go); w[ii]*=C[anchor[ii],:,cal[ii,t,anchor[ii]]];w[ii]/=w[ii].sum(1,keepdims=True)
    out=[]
    for i,(seed,world,*_) in enumerate(rows):
      for phase,sl in [('all',slice(None)),('early',slice(0,80)),('middle',slice(80,160)),('late',slice(160,240))]:
        a=act[i,sl];co=correct[i,sl];commit=a==1
        out.append(dict(seed=seed,world=world,method=method,param=param,phase=phase,utility=utility[i,sl].mean(),calibration=(a==2).mean(),abstention=(a==0).mean(),commit=commit.mean(),wrong=(commit&~co).mean(),correct=(commit&co).mean(),forced_accuracy=co.mean(),log_loss=losses[i,sl].mean(),regime_accuracy=regcorrect[i,sl].mean(),regime_log_loss=regloss[i,sl].mean()))
    if detail:return out,act,utility,correct
    return out,time.perf_counter()-start

def main():
    assert np.allclose(L.sum(2),1) and np.allclose(C.sum(-1),1) and np.allclose(PK.sum(),1)
    assert np.max(np.ptp(L[3],axis=-1))<1e-14
    tune=streams(range(117900,117916));test=streams(range(117000,117064));timing=[];tr=[];chosen={}
    for method,params in [('periodic',[4,8,16,32]),('entropy',[.4,.7,1.,1.2]),('voi',[4,8,16,32])]:
      for param in params:
        rr,dt=run(tune,method,param);d=pd.DataFrame(rr);tr.append(dict(method=method,param=param,utility=d[d.phase=='all'].utility.mean(),calibration=d[d.phase=='all'].calibration.mean()));timing.append(dict(split='tune',method=method,param=param,seconds=dt))
      chosen[method]=max([x for x in tr if x['method']==method],key=lambda x:x['utility'])['param']
    pd.DataFrame(tr).to_csv(ROOT/'tuning.csv',index=False)
    results=[];spec=[('frozen',0),('static_bayes',0),('dynamic_bayes',0),('forced_bayes',0),('periodic',chosen['periodic']),('entropy',chosen['entropy']),('voi',chosen['voi']),('oracle',0)]
    for m,p in spec:
      rr,dt=run(test,m,p);results+=rr;timing.append(dict(split='test',method=m,param=p,seconds=dt))
    df=pd.DataFrame(results);df.to_csv(ROOT/'results.csv',index=False);pd.DataFrame(timing).to_csv(ROOT/'timing.csv',index=False)
    metrics=list(df.columns[5:]);all_=df[df.phase=='all'];all_.groupby('method')[metrics].mean().reset_index().to_csv(ROOT/'summary.csv',index=False);all_.groupby(['world','method'])[metrics].mean().reset_index().to_csv(ROOT/'world_summary.csv',index=False);df.groupby(['world','phase','method'])[metrics].mean().reset_index().to_csv(ROOT/'phase_summary.csv',index=False)
    rng=np.random.default_rng(117999);cr=[]
    for world in ['all']+WORLDS:
      sub=all_ if world=='all' else all_[all_.world==world];w=sub.pivot_table(index='seed',columns='method',values='utility')
      for m in ['frozen','dynamic_bayes','forced_bayes','periodic','entropy','oracle']:
        for b,ss in enumerate([w.iloc[:32],w.iloc[32:]]):
          d=(ss.voi-ss[m]).to_numpy();lo,hi=np.quantile(d[rng.integers(0,len(d),(5000,len(d)))].mean(1),[.025,.975]);cr.append(dict(world=world,baseline=m,batch=b+1,difference=d.mean(),lo=lo,hi=hi))
    pd.DataFrame(cr).to_csv(ROOT/'contrasts.csv',index=False)
    for m,p in spec:
      rr,a,u,c=run(test[:8],m,p,True);ref=df[(df.world=='stable_clean')&(df.seed.isin(range(117000,117008)))&(df.method==m)]
      assert np.allclose(pd.DataFrame(rr).utility,ref.utility,atol=1e-14)
      assert np.array_equal(u,np.where(a==2,-COST,np.where(a==1,np.where(c,1.,-1.),0.)))
    audit=dict(test_seeds=64,tune_seeds=16,worlds=len(WORLDS),test_trajectories=len(test)*len(spec),test_steps=len(test)*len(spec)*T,tune_trajectories=len(tune)*12,tune_steps=len(tune)*12*T,shared_test_streams=len(test),replayed_steps=8*len(spec)*T,chosen=chosen,grid_size=len(GRID),max_all_proxy_type_difference=float(np.max(np.ptp(L[3],axis=-1))))
    (ROOT/'audit.json').write_text(json.dumps(audit,indent=2)+'\n');print(audit);print(pd.read_csv(ROOT/'summary.csv').to_string(index=False));print(pd.read_csv(ROOT/'tuning.csv').to_string(index=False))
if __name__=='__main__':main()
