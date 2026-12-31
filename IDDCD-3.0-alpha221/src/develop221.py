"""Select one schedule on held-apart development seeds. Standard library only."""
from argparse import ArgumentParser
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
from pathlib import Path
from random import Random
from statistics import fmean

from data219 import HERE,save_rows,load_rows,save_json,digest
from mind220 import Individual220
from mind221 import Individual221
from scenarios221 import setup,enter,advance

GRID=(
 (.28,.53,.86,.94,1.),
 (.16,.42,1.,.95,1.2),
 (.34,.64,.85,.86,1.),
 (.25,.66,.95,.55,1.4),
 (.36,.46,.80,.9,1.25),
 (.17,.83,1.,.7,1.6),
 (.33,.55,.60,.52,.85),
 (.20,.52,.95,.25,1.5),
 (.28,.57,1.,.85,1.9),
 (.20,.92,.75,.26,1.3))
CASES=('single48','near48','split48','wide12','wide48','pulses','near96','clean','burst','patch')
SEEDS=tuple(range(32100200,32100210))
STEPS=3600
RAW='develop221.jsonl.gz'

def agenda():
    r=Random(32100990)
    return [(k,case,r.getrandbits(64)) for k in SEEDS for case in CASES]

def trial(seed,case,stream,params):
    w,calendar=setup(seed,case,STEPS)
    a=Individual221(714,stream=stream) if params else Individual220(714,stream=stream)
    if params:
        a.params221=params
    d=0.
    s=c=y=0
    runs=[0]*5
    codes=bytearray()
    for part in calendar:
        enter(w,part)
        for _ in range(part.count):
            cmd=a.decide(w.public,w.gaps)
            r=advance(w,cmd,a.last['tokens'],part)
            a.receive(r)
            codes.append(cmd)
            d+=sum(r.gaps)/5
            s+=max(r.gaps)>=.75
            c+=max(r.gaps)==1.
            for j,x in enumerate(r.gaps):
                runs[j]=runs[j]+1 if x>=.75 else 0
                y=max(y,runs[j])
    return dict(D=d/STEPS,S=s/STEPS,C=c/STEPS,Y=y,sha=sha256(codes).hexdigest(),
                triggered=(a.counts221['started'] if params else 0))

def job(args):
    return dict(inputs=args,rows=[trial(*args,p) for p in (*GRID,None)])

def summarize(rows):
    if [tuple(r["inputs"]) for r in rows]!=agenda():
        raise ValueError("development sample mismatch")
    def means(objs):
        return {k:fmean(q[k] for q in objs) for k in ('D','S','Y','C','triggered')}
    table=[]
    for i,par in enumerate((*GRID,None)):
        m=means([q['rows'][i] for q in rows])
        score=m['D']+m['S']+.25*m['C']+.0004*m['Y']
        table.append(dict(params=par,all=m,score=score,by_case={
            c:means([q['rows'][i] for q in rows if q['inputs'][1]==c]) for c in CASES}))
    ix=min(range(len(GRID)),key=lambda i:table[i]['score'])
    return dict(winner=ix,params=GRID[ix],options=table,steps=len(rows)*(len(GRID)+1)*STEPS)

if __name__=='__main__':
    p=ArgumentParser()
    p.add_argument('--out',type=Path,default=HERE)
    p.add_argument('--jobs',type=int,default=2)
    p.add_argument('--check',action='store_true')
    x=p.parse_args()
    raw=x.out/RAW
    if not x.check:
        with ProcessPoolExecutor(max_workers=x.jobs) as pool:
            def results():
                for i,v in enumerate(pool.map(job,agenda()),1):
                    print(i,len(agenda()),flush=True)
                    yield v
            save_rows(raw,results())
    result=summarize(list(load_rows(raw)))
    result.update(archive=digest(raw),plan=digest(HERE/'tune_plan221.md'))
    f=x.out/'develop221.json'
    if x.check:
        import json
        if json.loads(f.read_bytes())!=json.loads(json.dumps(result)):
            raise ValueError('selection mismatch')
    else:
        save_json(f,result)
    print(result['winner'],result['params'],result['steps'])
    for j,row in enumerate(result['options']):
        print(j,row['all'],round(row['score'],7))

