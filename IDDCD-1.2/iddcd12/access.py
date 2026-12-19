"""Functional channels within one consciousness system. No phenomenal claims."""
import numpy as np


class Workspace:
    """U may emit proposals, P selects / transforms, A can reuse compiled content.
    Attention sets budgets and priorities. Reporting is observational only.
    """
    def __init__(self,n,slots=2,compile_on=True,access_on=True,report=True):
        if not isinstance(slots,int) or not 0<=slots<=3:raise ValueError('slots')
        self.n=n
        self.slots=slots
        self.compile_on=compile_on
        self.access_on=access_on
        self.report=report
        self.contents={}
        self.last={}
        self.spent=np.zeros(n,int)

    def transfer(self,items,priorities,eligible,capacity=None):
        """items are (name, value, transform) triples. No previous item is erased.
        A new result from A must use this same operation to be accessible again.
        """
        names=[i[0] for i in items]
        if len(set(names))!=len(names):raise ValueError('duplicate key')
        pr=np.asarray(priorities,float)
        if pr.shape!=(self.n,len(items)) or not np.all(np.isfinite(pr)):
            raise ValueError('priority array')
        allowed=np.broadcast_to(eligible,pr.shape).astype(bool)
        budget=np.full(self.n,self.slots) if capacity is None else np.minimum(self.slots,capacity)
        if np.any(budget<0):raise ValueError('budget')
        rank=np.argsort(np.argsort(-np.where(allowed,pr,-np.inf),axis=1,kind='stable'),axis=1,kind='stable')
        admitted=(rank<budget[:,None])&allowed&bool(self.compile_on)
        self.spent+=admitted.sum(1)
        packet={}
        for j,(key,value,transform) in enumerate(items):
            arr=np.broadcast_to(np.asarray(value,float),(self.n,))
            m=admitted[:,j]
            encoded=np.full(self.n,np.nan)
            if np.any(m):encoded[m]=transform(arr[m])
            mask=m&bool(self.access_on)
            packet[key]=np.where(mask,encoded,np.nan)
            old=self.contents.get(key,np.full(self.n,np.nan))
            self.contents[key]=np.where(mask,encoded,old)
            self.last[key]=encoded  # P can transform without access in A
        return packet

    def read(self,name):
        return self.contents.get(name,np.full(self.n,np.nan)).copy()

    def say(self,name):
        return self.read(name) if self.report else np.full(self.n,np.nan)

    def reflection(self,raw,cycles):
        # Access to a result, awareness of a judgment and its next-order evaluation
        # are separate events. The signed magnitude is a proxy for confidence.
        if not 0<=cycles<=16:raise ValueError('depth')
        x=np.broadcast_to(np.asarray(raw,float),(self.n,))
        allowed=np.ones((self.n,1),bool)
        for t in range(cycles+1):
            key=f'level{t}'
            x=self.transfer([(key,x,np.tanh)],np.ones((self.n,1)),allowed)[key]
            allowed=np.isfinite(x[:,None])
        return x
