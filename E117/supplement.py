"""Post-hoc sensitivity: tune hazard on independent original tuning seeds; paired calibration transfer counterfactual."""
import experiment as e
import numpy as np,pandas as pd
from pathlib import Path
R=Path(__file__).parent
# Tuning seeds and test seeds are disjoint, but supplement is exploratory after main experiment.
tune=e.streams(range(117900,117916));test=e.streams(range(117000,117064));tr=[]
for h in [.002,.005,.01,.02,.05,.1]:
    e.TRANS[:]=h/(e.S-1);np.fill_diagonal(e.TRANS,1-h)
    rr,_=e.run(tune,'dynamic_bayes');d=pd.DataFrame(rr);tr.append(dict(hazard=h,utility=d[d.phase=='all'].utility.mean()))
best=max(tr,key=lambda x:x['utility'])['hazard'];pd.DataFrame(tr).to_csv(R/'hazard_tuning.csv',index=False)
e.TRANS[:]=best/(e.S-1);np.fill_diagonal(e.TRANS,1-best)
rr,_=e.run(test,'dynamic_bayes');d=pd.DataFrame(rr);d.method='hazard_tuned';d.param=best
# Same fixed main hazard for matched calibration budget and paired mismatch.
e.TRANS[:]=e.HAZARD/(e.S-1);np.fill_diagonal(e.TRANS,1-e.HAZARD)
rr,_=e.run(test,'periodic',20);p=pd.DataFrame(rr);p.method='periodic20';d=pd.concat([d,p],ignore_index=True)
main=pd.read_csv(R/'results.csv');df=pd.concat([main,d],ignore_index=True);d.to_csv(R/'supplement.csv',index=False)
metrics=list(d.columns[5:]);df[df.phase=='all'].groupby('method')[metrics].mean().reset_index().to_csv(R/'supplement_summary.csv',index=False)
# Calibration channel alone changed, all target outcomes and random calibration uniforms held fixed.
paired=[];wi=e.WORLDS.index('abrupt')
for row in test:
    seed,world,r,rc,k,typ,y,cal=row
    if world!='abrupt':continue
    rng=np.random.default_rng(np.random.SeedSequence([seed,wi]));rng.choice(9,e.T,p=e.PK);rng.integers(0,3,e.T);rng.random(e.T)
    alt=np.stack([np.minimum((rng.random(e.T)[:,None]>np.cumsum(e.C[a,np.zeros(e.T,int)],axis=1)).sum(1),e.NY-1) for a in range(len(e.ANCHORS))],1)
    assert np.array_equal(cal[:80],alt[:80])
    paired.append((seed,world,r,np.zeros(e.T,int),k,typ,y,alt))
rr,_=e.run(paired,'voi',4);alt=pd.DataFrame(rr);alt.method='voi_mismatched';orig=main[(main.world=='abrupt')&(main.method.isin(['voi','dynamic_bayes']))];pc=pd.concat([orig,alt],ignore_index=True);pc.to_csv(R/'paired_transfer.csv',index=False);pc.groupby(['phase','method'])[metrics].mean().reset_index().to_csv(R/'paired_transfer_summary.csv',index=False)
# Seed-level bootstrap, equal weighting of worlds.
rng=np.random.default_rng(117987);cr=[]
for name,wide,a,b in [('overall_hazard',df[df.phase=='all'].pivot_table(index='seed',columns='method',values='utility'),'voi','hazard_tuned'),('matched_rate',df[df.phase=='all'].pivot_table(index='seed',columns='method',values='utility'),'voi','periodic20'),('transfer_middle',pc[pc.phase=='middle'].pivot(index='seed',columns='method',values='utility'),'voi_mismatched','voi'),('transfer_middle_regime',pc[pc.phase=='middle'].pivot(index='seed',columns='method',values='regime_accuracy'),'voi_mismatched','voi')]:
    for i,w in enumerate([wide.iloc[:32],wide.iloc[32:]]):
        x=(w[a]-w[b]).to_numpy();lo,hi=np.quantile(x[rng.integers(0,len(x),(5000,len(x)))].mean(1),[.025,.975]);cr.append(dict(contrast=name,batch=i+1,difference=x.mean(),lo=lo,hi=hi))
pd.DataFrame(cr).to_csv(R/'supplement_contrasts.csv',index=False)
print('hazard',best);print(pd.read_csv(R/'supplement_summary.csv')[['method','utility','calibration','wrong','regime_accuracy']].to_string(index=False));print(pd.read_csv(R/'paired_transfer_summary.csv')[['phase','method','utility','regime_accuracy','calibration']].to_string(index=False));print(pd.DataFrame(cr).to_string(index=False))
