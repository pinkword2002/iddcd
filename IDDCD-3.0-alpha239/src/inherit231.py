"""Offline induction of one bounded scope filter, independently deployable."""
from itertools import product

ALL = (0, "always", "none", 0, False)
NEVER = (0, "never", "none", 0, False)
WIDTH = (("none",0), ("site",2), ("site",3), ("role",2), ("role",3))
LANGUAGE = (ALL,NEVER)+tuple((length,valid,wide,m,clear)
            for length,valid,(wide,m),clear in product((4,8,12,16,24),
                ("both","to","from","all"),WIDTH,(True,False)))

def size(rule):
    age,local,scope,m,clear=rule
    return (int(bool(age))+int(clear)+int(local in ("both","to","from"))+
            int(m!=0)+int(scope=="role"))


class Returns231:
    """One last positive change per site, across at most 20 public addresses."""
    def __init__(self):
        self.events={}
        self.since=0

    def receive(self,t,site,old,new,mode_before):
        if old is not None and old!=new:
            if new==mode_before:
                self.events[site]=t,old,new
            else:
                self.since=t

    def cues(self,t):
        return tuple((t-u,x,y,u>self.since) for u,x,y in self.events.values()
                     if 0<=t-u<24)

    def scope(self,t,rule):
        return roles231(rule,self.cues(t))


def roles231(rule,events):
    length,valid,wide,m,clear=rule
    if not length:
        return 31 if valid=="always" else 0
    left=right=n=0
    for age,x,y,current in events:
        if age<length and (current or not clear):
            n+=1
            left|=1<<x
            right|=1<<y
    if not n:
        return 0
    if valid=="all" or (wide=="role" and right.bit_count()>=m) or (wide=="site" and n>=m):
        return 31
    return left if valid=="from" else right if valid=="to" else left|right
