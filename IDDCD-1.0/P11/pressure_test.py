from transfer import *
import numpy as np
def inspect():
    # signed outcome. One training observation of each class is swapped.
    X=np.array(g.TRAIN)
    T=np.array(g.TEST)
    phi=np.array([g.features(x) for x in g.TRAIN])
    psi=np.array([g.features(x) for x in g.TEST])
    adj=((X@T.T)==4).astype(int)
    assert (adj.sum(0)==6).all()
    count=Counter()
    for k,s in it.product(range(15),(-1,1)):
        old=phi[:,k]*s
        true=psi[:,k]*s
        neigh_clean=(old@adj+6)/12
        assert np.allclose(np.clip(3*neigh_clean-1,0,1),(1+true)/2)
        pairs=np.array(list(it.product(np.where(old==1)[0],np.where(old==-1)[0])))
        z=np.tile(old,(len(pairs),1))
        z[np.arange(len(pairs))[:,None],pairs]*=-1
        assert (z.sum(1)==0).all()
        # find which relation is most predictive based only on past outcomes
        learned=z@phi
        which=np.argmax(np.abs(learned),1)
        corr=learned[np.arange(len(z)),which]
        assert (np.abs(corr)==28).all() and (which==k).all()
        strength=psi.T[which]*corr[:,None]
        assert (np.sign(strength)==true).all()
        near=z@adj
        # Compare choices for every item and history. Same normalized cost 0.75
        assert np.max(abs(z@X))<=4
        v=(1+strength/32)/2
        u=(1+near/6)/2
        alt=np.clip(3*u-1,0,1)
        count['tested']+=u.size
        count['relation']+=int((v>.75).sum())
        count['near']+=int((u>.75).sum())
        count['sharp-near']+=int((alt>.75).sum())
        count['tie+']+=int(((u==.5)&(v>.75)).sum())
        count['tie-']+=int(((u==.5)&(v<.75)).sum())
        count['disagree']+=int(((v>.75)!=(alt>.75)).sum())
        count['same history has both tie+ and tie-']+=int((((u==.5)&(v>.75)).any(axis=1)&((u==.5)&(v<.75)).any(axis=1)).sum())
        assert np.allclose(v.mean(1),.5)
    print(count)
if __name__=='__main__':inspect()
