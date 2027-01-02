"""The environment only. One synthetic action clock per closed public hour."""
from collections import deque
from dataclasses import dataclass
from hashlib import sha256
from os import pread
from tempfile import TemporaryFile
import csv

from check218 import require
from prev212 import Habitat212, SITES212
from scenarios221 import Shock, Segment
from .plan import DATA, SOURCE_SHA, WORK, bounds, digest


@dataclass(frozen=True,slots=True)
class Reading:
    pos: int
    length: int
    humidity: int
    wind: int
    clear: bool
    trips: int
    visitors: int


def table():
    """Pre-index public observations. Absent hours remain gaps, even at file boundaries."""
    require(digest(DATA)==SOURCE_SHA, "Bikeshare.csv checksum")
    rows = [None]*8760
    last = -1
    with DATA.open("rb") as f:
        header = next(csv.reader([f.readline().decode("ascii")]))
        while line := f.readline():
            r = dict(zip(header, next(csv.reader([line.decode("ascii")])), strict=True))
            j = (int(r["day"])-1)*24+int(r["hr"])
            require(last<j<len(rows), "duplicate or reversed time")
            last = j
            rows[j] = Reading(f.tell()-len(line),len(line),round(100*float(r["hum"])),
                               round(10000*float(r["windspeed"])),r["weathersit"]=="clear",
                               int(r["bikers"]),int(r["casual"]))
            require(rows[j].trips==rows[j].visitors+int(r["registered"]), "counts")
    require(rows.count(None)==115, "hour coverage")
    return tuple(rows)


def shift(window, task):
    """Choose sites, duration and pressure from the *previous* day of available readings."""
    clean = [r for r in window if r is not None]
    if len(clean)<12:
        return None
    if task=="weather":
        x = sum(r.humidity for r in clean)//len(clean)
        y = sum(r.wind for r in clean)//len(clean)
        u,k = (x//10)%5, (y//400)%4
        width = 1+int(x>=60)+2*int(y>=1800)
        heavy = sum(not r.clear for r in clean)
    else:
        total = sum(r.trips for r in clean)
        load = total//len(clean)
        share = 100*sum(r.visitors for r in clean)//max(1,total)
        u,k = (load//40)%5,(share//10)%4
        width = 1+int(load>=65)+int(load>=125)+int(share>=10)
        heavy = sum(r.trips>=150 for r in clean)
    v = (u+k+1)%5
    affected = [u,v]
    if task=="third":
        affected.append(next((v+d)%5 for d in (1,2) if (v+d)%5!=u))
    return affected, width, 18+6*min(4,heavy//5)


def days(base, task, rows):
    """No history prior to the task. Select one episode at each 96-hour boundary."""
    groups = [[s for s in SITES212 if base[s][0]==i] for i in range(5)]
    recent = deque(maxlen=24)
    off = None
    for t,record in enumerate(rows):
        hour = t%96
        if hour==0:
            off = shift(recent,task)
            if off:
                roles,n,duration = off
                change = base.copy()
                for i,a in enumerate(roles):
                    for s in groups[a][:n]:
                        change[s] = (roles[(i+1)%len(roles)],base[s][1])
                outage = Shock(frozenset(s for a in roles[:2] for s in groups[a]), roles[0])
        if off and hour<24:
            yield Segment(1,base,outage)
        elif off and hour<24+duration:
            yield Segment(1,change)
        else:
            yield Segment(1,base)
        recent.append(record)


class Work:
    """FIFO of real local column aggregation jobs with a 24-hour deadline."""
    def __init__(self):
        self.input = DATA.open("rb")
        WORK.mkdir(parents=True, exist_ok=True)
        self.output = TemporaryFile(dir=WORK)
        self.jobs = [deque() for _ in range(5)]
        self.issued = self.batches = self.lag = 0
        self.done = [0]*5
        self.sums = [0]*5
        self.expired = [0]*5

    def issue(self, t, record, part):
        # The just-closed hour t is released once. No future row reaches a queue.
        empty = set()
        if record:
            self.issued += 5
        for i,q in enumerate(self.jobs):
            while q and t-q[0][0]>=24:
                q.popleft()
                self.expired[i] += 1
            if record:
                q.append((t,record))
            if not q:
                empty.add(i)
        if not empty:
            return part
        blocked = part.shock.blocked.union(s for s,(i,_) in part.law.items() if i in empty)
        return Segment(1,part.law,Shock(blocked,part.shock.pressure))

    def run(self,t,i):
        q = self.jobs[i]
        n = min(12,len(q))
        require(n>0, "empty queue served")
        # Per-role queries: raw temperature, humidity, wind on integer scales,
        # unregistered and registered trip totals. Parse actual rows at service time.
        col = (8,10,11,12,13)[i]
        scale = (100,100,10000,1,1)[i]
        value = wait = 0
        for _ in range(n):
            arrived,job = q.popleft()
            require(0<=t-arrived<24, "out-of-window job")
            raw = pread(self.input.fileno(),job.length,job.pos)
            require(len(raw)==job.length, "local CSV short read")
            fields = next(csv.reader([raw.decode("ascii")]))
            value += round(scale*float(fields[col]))
            wait += t-arrived
        row = f"{t},{i},{n},{value},{wait}\n".encode("ascii")
        require(self.output.write(row)==len(row), "local ledger short write")
        self.sums[i] += value
        self.done[i] += n
        self.lag += wait
        self.batches += 1

    def finish(self):
        self.output.seek(0)
        raw = self.output.read()
        rest = list(map(len,self.jobs))
        require(self.issued==sum(self.done+self.expired+rest), "job accounting")
        return dict(issued=self.issued,done=self.done,expired=self.expired,end=rest,
                    sums=self.sums,batches=self.batches,lag=self.lag,
                    ledger=sha256(raw).hexdigest())

    def close(self):
        self.input.close()
        self.output.close()


class Local237(Habitat212):
    """Perform the due local operation before delivering the simulated need relief."""
    def __init__(self,seed,task,rows,dev=False):
        super().__init__(seed,"pristine")
        a,b = bounds(task,seed,dev)
        self.rows = rows[a:b]
        self.parts = days(self.law,task,self.rows)
        self.work = None if task=="weather" else Work()

    def release(self):
        part = next(self.parts)
        return self.work.issue(self.t,self.rows[self.t],part) if self.work else part

    def step(self,a,tokens=0):
        if self.work and self.public.ready and a in (4,5):
            role,key = self.law[self.site]
            if a==4+key:
                self.work.run(self.t,role)
        return super().step(a,tokens)
