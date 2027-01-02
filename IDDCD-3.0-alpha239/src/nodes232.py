"""Local experts discovered online by a bounded split / compete / merge rule.

The outcome is agreement on a paid return visit, never a label for unvisited
locations. General experience includes the child's history already. Folding
a child must NOT count that evidence again.
"""
from rights223 import E,A,P,D,G

CAP=24

def pattern(t,station,record,mode,scope):
    k,_,when,_=record
    return (k==mode, t-when-1>=24, bool(scope>>k&1), k)


class Cells232:
    def __init__(self):
        self.pool={}
        self.leaves={}
        self.n=dict.fromkeys(("visits","birth","split","grant","withdraw","merge",
                              "recycle","expire","peak","consult","cautions"),0)
        self.parent_sse=self.child_sse=0.
        self.compared=0

    def _retire(self,key,reason):
        node=self.leaves.pop(key)
        self.n["withdraw"]+=int(bool(node[4]&D))
        self.n[reason]+=1

    def expire(self,t):
        if t%64==0:
            for key,node in tuple(self.leaves.items()):
                if t-node[3]>384:
                    self._retire(key,"expire")

    def values(self,key):
        n,y=self.pool.get(key[:3],(0.,0.))
        parent=(3.+y)/(4.+n)
        count,success,_,_,m=self.leaves.get(key,(0.,0.,0.,0,0))
        return parent,(4*parent+success)/(4+count),m

    def learn(self,t,key,valid):
        parent,special,rights=self.values(key)
        self.n["visits"]+=1
        if not rights:
            if len(self.leaves)>=CAP:
                victim=min(self.leaves,key=lambda k:(bool(self.leaves[k][4]&D),
                                self.leaves[k][3],self.leaves[k][0],k))
                self._retire(victim,"recycle")
            self.leaves[key]=(0.,0.,0.,t,E|G)
            self.n["birth"]+=1
        n,y,gain,_,m=self.leaves[key]
        # Prequential competition; a new sample cannot predict itself.
        if m&A:
            a,b=(parent-valid)**2,(special-valid)**2
            gain=.92*gain+a-b
            self.parent_sse+=a
            self.child_sse+=b
            self.compared+=1
        n,y=.94*n+1,.94*y+valid
        after=E|G
        if n>=1.8:after|=A
        if n>=3.4:after|=P
        if after&P and gain>(.002 if m&D else .022):
            after|=D
        self.n["split"]+=int(bool(after&P) and not m&P)
        self.n["grant"]+=int(bool(after&D) and not m&D)
        self.n["withdraw"]+=int(bool(m&D) and not after&D)
        self.leaves[key]=(n,y,gain,t,after)
        self.n["peak"]=max(self.n["peak"],len(self.leaves))
        if n>=5 and gain<-.04:
            self._retire(key,"merge")
        base,total=self.pool.get(key[:3],(0.,0.))
        self.pool[key[:3]]=(.973*base+1,.973*total+valid)

    def consult(self,key):
        _,z,m=self.values(key)
        self.n["consult"]+=1
        self.n["cautions"]+=int(bool(m&D) and z<.5)
        return z,bool(m&D),m

    def report(self):
        return dict(self.n,active=len(self.leaves),family=len(self.pool),
                    speaking=sum(bool(k[4]&D) for k in self.leaves.values()),
                    graded=self.compared,parent_sse=self.parent_sse,special_sse=self.child_sse)
