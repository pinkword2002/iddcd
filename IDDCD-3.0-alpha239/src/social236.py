"""Bounded public dialogue between A and B; no private-state access."""
from collections import deque
from words234 import valid
from prev212 import SITES212,_site212


class Hearing236:
    def __init__(self):
        self.calls=deque()
        self.active={}
        self.serial=0
        self.trust=(3.,1.)
        self.history=deque(maxlen=12)
        self.stats=dict.fromkeys(("asked","yes","no","unknown","conflict","expired","tested",
                                  "right","discount","blocked","consulted","informative"),0)

    def free(self,t):
        dates=self.calls
        return not dates or (t-dates[-1]>=6 and (len(dates)<4 or t-dates[0]>=32))

    def accept(self,t,book,address,stamp,k,sequence,digest,code):
        valid(code)
        if (not _site212(address) or address not in SITES212 or address not in book or
            type(stamp) is not int or type(k) is not int or
            (book[address][0],book[address][2]+1)!=(k,stamp) or
            not 1<=stamp<=t or type(sequence) is not int or not self.serial<sequence<=2**53 or
            type(digest) is not str or len(digest)!=64 or
            any(c not in "0123456789abcdef" for c in digest)):
            raise ValueError("bad public source, receipt version, sequence or text commitment")
        if not self.free(t) or address in self.active:
            raise RuntimeError("already heard or dialogue quota exhausted")
        while self.calls and t-self.calls[0]>=32:
            self.calls.popleft()
        self.calls.append(t)
        self.serial=sequence
        self.stats["asked"]+=1
        self.stats[{"Y":"yes","N":"no","U":"unknown","C":"conflict"}[code]]+=1
        self.history.append((t,"B",sequence,address,k,stamp,digest,code))
        if code in ("Y","N"):
            self.active[address]=(k,stamp,t,sequence,code,digest)

    def grade(self,t,s=None,new=None):
        # Only an independent direct receipt can close a claim. A failed press,
        # a repeat from B or a change at a neighbouring station cannot.
        if s in self.active:
            expected,stamp,now,serial,code,dig=self.active.pop(s)
            if 1<=t-now<=12:
                right=int((expected==new)==(code=="Y"))
                a,b=self.trust
                self.trust=(.82*a+right,.82*b+(1-right))
                self.stats["tested"]+=1
                self.stats["right"]+=right
            else:
                self.stats["expired"]+=1
        if self.active:
            for address,packet in tuple(self.active.items()):
                if t-packet[2]>=12:
                    self.stats["expired"]+=1
                    del self.active[address]

    def estimates(self,t,book,dynamic):
        a,b=self.trust
        belief=a/(a+b) if dynamic else .75
        out={}
        for s,(k,stamp,at,seq,code,digest) in self.active.items():
            if (book[s][0],book[s][2]+1)!=(k,stamp) or not 0<=t-at<12:
                continue
            self.stats["consulted"]+=1
            self.stats["discount"]+=int(belief<.75)
            if belief<=.52:
                self.stats["blocked"]+=1
                continue
            # Never grant an action based on this channel. Its weight merely
            # adjusts the working forecast before a separately checked denial.
            out[s]=(.42*min(.50,belief-.50))*(1-(t-at)/12.)*(1 if code=="Y" else -1)
        return out

    def summary(self):
        return dict(self.stats,live=len(self.active),weight=self.trust[0]/sum(self.trust),
                    serial=self.serial)
