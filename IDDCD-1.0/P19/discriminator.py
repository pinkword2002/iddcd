from synthesis import *
def contrast(x,y,suffix=4):
    assert len(x)==len(y)==12 and sum(x)==sum(y)==6 and x[-suffix:]==y[-suffix:]
    h=np.array([x,y]).T[:,:,None].astype(bool)
    p,e=train(h)
    u=(.7*(.8+e)/2*p+.3*.4*.5)
    z=1/(1+np.exp((.3-u)/.1))
    return p.flatten(),e.flatten(),u.flatten(),z.flatten()
def summary():
    # Temporal-only held-out experiment: equal numbers of massed favorable responses, last four replies identical.
    a=[1]*4+[0]*4+[1,0,0,1]
    b=[0]*4+[1]*4+[1,0,0,1]
    p,e,u,z=contrast(a,b)
    dt=Inputs()
    dt.h=np.broadcast_to(np.array([a,b]).T[:,:,None].astype(bool),dt.h.shape)
    dt.v0,dt.e0=train(dt.h)
    print('sequences',a,b,'p e u prob',p,e,u,z)
    for reset in ('','v','e','ev'):
        sim=simulate(dt,Config(reset=reset),times=(24,))[24]
        print('reset',reset,'first',sim['first'],'speak',sim['show'],'cap',sim['learn'])
        if not reset:assert np.allclose(sim['first'],z)
    sign=[];n=0
    for sub in product((0,1),repeat=4):
        if sum(sub)!=2:continue
        a[-4:]=sub;b[-4:]=sub
        p,e,u,z=contrast(a,b)
        print('end',sub, z)
        for eta,alpha,cost,temp in product((.15,.3,.45),(.05,.1,.2),(.2,.3,.4),(.05,.1,.2)):
            h=np.array([a,b]).T[:,:,None].astype(bool)
            p,e=train(h,Model(eta=eta,alpha=alpha))
            u=.7*(.8+e)/2*p+.3*.4*.5
            r=1/(1+np.exp((cost-u)/temp))
            sign.append(float(r[1,0]-r[0,0]))
    print('parameter scan',len(sign),np.sum(np.array(sign)>0),np.quantile(sign,[0,.5,1]))
if __name__=='__main__':summary()
