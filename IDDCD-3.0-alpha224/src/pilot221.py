from transfer220 import *
from scenes217 import World217
from collections import Counter,defaultdict
from math import ceil
def inspect(seed,case):
 a=Individual220(714,stream=seed*7+5)
 moving=case in ['clean','burst','outage','patch']
 world=World217(seed,case) if moving else Habitat212(seed,'pristine')
 orig=world.law.copy()
 parts=[(4800,world.law,CLEAR)] if moving else interventions(world,seed,case)[:98]
 last={}
 reports=defaultdict(int)
 admin={}
 for n,law,off in parts:
  if not moving:world.law=law
  for _ in range(n):
   o,d=world.public,world.gaps
   cmd=a.decide(o,d)
   k=a.last['tokens']
   r=world.step(cmd,k) if moving else settle(world,cmd,k,off)[0]
   if any(r.intake):
    s=r.site
    y=r.intake.index(max(r.intake))
    prev=a.wm.service.get(s)
    if prev and prev[0]!=y:
     x=prev[0]
     now=world.t
     u,v=sorted((x,y))
     alpha=int(max(d)>.62)
     old=prev[2]+1
     f=[(t,l,role) for l,(t,role) in last.items() if now-t<=44]
     pair=sum(role in (x,y) for t,l,role in f)
     h=int(bool([1 for t,l,role in f if t>=now-32 and role in (x,y)]))
     if moving or law[s][0]!=orig[s][0]:
      what=case+'=>'
     else:
      what=case+'<='
     record[what].append([now-old,min(1,pair),pair, len(f),h,int(pair>=2), int(pair>=2 and pair>=len(f)*.8), int(max(d[i] for i in (x,y))>.65), int(s in last and now-last[s][0]<48),prev[-1], int(now<=admin.get((u,v),-100)+24)])
     admin[u,v]=now
   a.receive(r)
   if a.last['kind']=='trial' and not any(r.intake):
    last[r.site]=(a.t,a.wm.service.get(r.site,(-1,))[0])
record=defaultdict(list)
for seed in range(32100011,32100016):
 for case in ['wide','district','pulses','clean','burst','patch']:
  inspect(seed,case)
for k,row in record.items():
 print(k,len(row),' '.join('%.3f'%fmean(t) for t in zip(*row)))
