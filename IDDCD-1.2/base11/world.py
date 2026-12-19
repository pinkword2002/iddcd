"""Small action-conditioned latent transition predictor, NumPy only.
Inspired by joint embedding prediction. No pretrained Meta weights.
A frozen target of the current SGD update receives an EMA after each batch.
Two readouts of feedback are fitted separately after representation learning."""
import numpy as np
from prediction import fit
from dynamics import sigmoid

def bias(x):
    return np.column_stack((np.ones(len(x)),x))

def polar(w):
    u,_,v=np.linalg.svd(w,full_matrices=False)
    return u@v

class World:
    def normalize(self,x):
        return np.clip((x-self.mu)/self.scale,-4.,4.)
    def target(self,x):
        return np.tanh(self.normalize(x)@self.teacher)
    def latent(self,x,action):
        a=np.broadcast_to(np.asarray(action,float).reshape(-1,1),(len(x),1))
        z=np.tanh(self.normalize(x)@self.enc)
        return np.column_stack((np.ones(len(x)),z,a,a*z))@self.head
    def train(self,x,action,xnext,seed=60912,dim=12,epochs=15):
        if dim>min(x.shape): raise ValueError('excessive latent dimension')
        rng=np.random.default_rng(seed)
        self.mu=x.mean(0)
        self.scale=np.maximum(.05,x.std(0))
        X,Y=self.normalize(x),self.normalize(xnext)
        self.enc=polar(rng.normal(size=(X.shape[1],dim)))
        self.teacher=self.enc.copy()
        self.head=rng.normal(0,.04,(2*dim+2,dim))
        for _ in range(epochs):
            perm=rng.permutation(len(X))
            for start in range(0,len(X),256):
                j=perm[start:start+256]
                ctx=X[j]
                a=action[j].reshape(-1,1)
                z=np.tanh(ctx@self.enc)
                # Observed next event is used only as the training target.
                stop=np.tanh(Y[j]@self.teacher)
                u=np.column_stack((np.ones(len(j)),z,a,a*z))
                grad=(u@self.head-stop)/len(j)
                dz=grad@self.head[1:dim+1].T+a*(grad@self.head[dim+2:].T)
                self.head-=.085*(u.T@grad+.0001*self.head)
                self.enc=polar(self.enc-.018*(ctx.T@(dz*(1-z*z))))
                self.teacher=.99*self.teacher+.01*self.enc
        return self
    def calibrate(self,x,spoke,feedback):
        x=x[spoke]
        y=feedback[spoke]
        def probe(X):return np.stack([fit(bias(X),col) for col in y.T],axis=1)
        self.direct=probe(self.normalize(x))
        self.observed=probe(self.history_features(x))
        self.probe=probe(self.latent(x,1))
        return self
    def history_features(self,x):
        # Delta and Beta summaries, last observed supplies, participation and count.
        # All are computable from warm history and actions with their feedback.
        return self.normalize(x)[:,[2,3,11,12,13,14,15,16]]
    def history(self,x):
        return sigmoid(bias(self.history_features(x))@self.observed)
    def conditional(self,x):
        """Expected binary supplies conditional on speaking. Silence supplies zero by task design."""
        return sigmoid(bias(self.normalize(x))@self.direct),sigmoid(bias(self.latent(x,1))@self.probe)
    def save(self,path):
        np.savez_compressed(path,**vars(self))
    @classmethod
    def load(cls,path):
        w=cls()
        with np.load(path,allow_pickle=False) as archive:
            for k in ('mu','scale','enc','teacher','head','direct','probe','observed'):setattr(w,k,archive[k])
        return w
