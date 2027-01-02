"""Additional control work, distinct from world charges and Alpha 227 previews."""
from collections import deque

LIMIT=24
WINDOW=32

class Budget233:
    def __init__(self):
        self.paid=deque()
        self.attempts=self.stopped=self.reads=self.peak=0
        self.requests=self.denied=0
        self.last=-1

    def acquire(self,t,n,enforce=True):
        if self.last>=t or n not in (2,3):
            raise ValueError("one request for two or three plans per turn")
        self.last=t
        while self.paid and t-self.paid[0]>=WINDOW:
            self.paid.popleft()
        self.requests+=1
        if enforce and len(self.paid)+n>LIMIT:
            self.denied+=1
            return False
        self.paid.extend([t]*n)
        self.attempts+=n
        self.peak=max(self.peak,len(self.paid))
        return True

    def summary(self):
        return dict(attempts=self.attempts,abstain=self.stopped,reads=self.reads,
                    peak=self.peak,requests=self.requests,denied=self.denied)
