"""Batch one boundary at a time. Replacement providers use one validated line of codes."""
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent))
from argparse import ArgumentParser
from collections import Counter
from hashlib import sha256
from random import Random
import json

from audit217 import check_six
from audit220 import NoWorld
from lab225 import monitored,require,bind,clone,tick,SITE
from data219 import digest,jsonline
from dialogue236 import stations,latest,contract,calendar,world
from bench239 import CASES,FULL,new
from words234 import valid,accepted
from horizon224 import pack
from scenarios221 import enter

N=12
FIRST=33966000
BOUND=(1040,1410,1780)
LEX=("配镜","寄存","验票","修表","冲印")
LIMIT=2240

def check(write=False):
    return bind("onsite234",dict(first=FIRST,count=N,doors=list(BOUND),parent=contract(),
                 inputs={k:digest(ROOT/k) for k in ("run.py","plan.md","prompt.txt")}),write)

def archive(name,data,write):
    f=ROOT/name
    if write and not f.exists():
        with f.open("xb") as out:out.write(data)
    require(f.read_bytes()==data,"message or action record drift",name)
    return digest(f)

def origin(i):
    seed=FIRST+i
    st=Random(f"IDDCD/234/session/{seed}").getrandbits(64)
    scene=CASES[i%4]
    w,parts=world(seed,scene,LIMIT)
    ticks=calendar(seed,scene,LIMIT)[1]
    book=list(latest(stations(seed,ticks)[0]))
    return dict(i=i,a=new(FULL,st),w=w,parts=[p for p in parts for _ in range(p.count)],
                desk=book,path=[],scans=0,log=[],omitted=[])

def message(case,question):
    a=case["a"]
    site,stamp,k=question
    j=SITE[site]
    place=("东" if site[0] else "西")+("上" if site[1] else "下")+str(site[2])+"号站"
    role=LEX[k]
    time,r=case["desk"][a.t-1024].get(j,(-1,None))
    rng=Random(f"IDDCD/234/reply/{a.t}/{case['i']}/{j}")
    t=rng.random()
    y="Y" if r==k else "N"
    if time<stamp or not 0<=a.t-time<12 or t<.18:y="U"
    elif t<.34:y="C"
    other=LEX[r] if r is not None and r!=k else LEX[(k+1)%5]
    q=f"我在第{stamp}步记下{place}能{role}。本轮那儿还办这项吗？"
    if y=="Y":
        forms=[f"我刚办完了，收据上就是{place}和{role}。你说的停办是另一个站。",
               f"刚才我把地址念错了。我本人这轮就在{place}办的{role}，邻站才改为{other}。",
               f"台前有人说这里换了，我刚刚在该站亲手办成原先那一项。"]
    elif y=="N":
        forms=[f"你登的没错，那是上回。这轮我在{place}，亲眼看到原来的项目已经取消，只办{other}。",
               f"我先说能办，收回这话。我人就在本站，{role}已被{other}完全取代。",
               f"我刚问的是旁边那站。现在到了你提的这站，眼前只做{other}，原业务已经停掉。"]
    elif y=="C":
        forms=[f"我这轮在{place}办成了{role}，同来的人却坚称他同时亲眼见本站已取消它改为{other}。我们都没有改口。",
               f"我在本站亲见现在只办{other}，小周说此刻本人正在同一柜台办{role}，两边各执一词。"]
    else:
        forms=[f"我上回在那儿办过{role}。今天只去了邻站，看到他们改做{other}。",
               f"刚听别人转述那里今天还办，自己没有再去，手上只有上周的回执。",
               f"我到那站时门关着，不能从这点确定现在换了项目没有。"]
    reply=q+" 答复："+rng.choice(forms)
    return reply,y

def shadow(case,question,tools):
    """Compare only immediate public intentions of three throwaway copies."""
    actions=[]
    for code in "UYN":
        x,w=clone(case["a"],case["w"])
        x.accept239(question,x.t,accepted("sensitivity "+code),code)
        enter(w,case["parts"][x.t])
        c=NoWorld.call(x.decide,w.public,w.gaps)
        check_six(x,w.public,c,x.t+1,*tools)
        tools[0].clear()
        actions.append(c)
    case["scans"]+=3
    return actions

def move(case,tools,until):
    a=case["a"]
    while a.t<until:
        case["path"].append(tick(a,case["w"],case["parts"][a.t],tools))

def seek(case,door,tools):
    move(case,tools,door)
    a=case["a"]
    attempts=0
    while a.t<door+230:
        q=a.question239()
        if q:
            attempts+=1
            actions=shadow(case,q,tools)
            if (case["i"]<N//2 or len(set(actions))>1 or
                attempts==64 or a.t>=door+210):
                text,gold=message(case,q)
                case["pending"]=(q,actions,text,gold,attempts)
                return text
        move(case,tools,a.t+1)
    case["omitted"].append(door)
    return None

def resolve(case,code,tools):
    valid(code)
    q,screen,text,truth,attempts=case.pop("pending")
    a=case["a"]
    t=a.t
    stamp=accepted(text)
    ref,w=clone(a,case["w"])
    ref.accept239(q,t,stamp,"U")
    a.accept239(q,t,stamp,code)
    other=[tick(ref,w,part,tools) for part in case["parts"][t:t+48]]
    move(case,tools,t+48)
    observed=case["path"][t:t+48]
    j="UYN".index("U" if code=="C" else code)
    require((observed[0][0]&7)==screen[j] and (other[0][0]&7)==screen[0],"interface changed command")
    require(code in "YN" or observed==other,"unearned certainty")
    def severe(seq):return sum(bool(m[1]&16) for m in seq)
    case["log"].append(dict(step=t+1,question=q,attempts=attempts,scanned=screen,
            text_id=stamp,code=code,label=truth,actual=severe(observed),baseline=severe(other),
            changed=observed!=other,action_changed=any((x[0]&7)!=(y[0]&7) for x,y in zip(observed,other)),
            comparison=pack(other)))

def session(collect=False,live=False):
    seal=check()
    write=collect
    cases=[origin(i) for i in range(N)]
    phases=[]
    with monitored() as tools:
        for index,door in enumerate(BOUND,1):
            inputs=[]
            for case in cases:
                sentence=seek(case,door,tools)
                if sentence:inputs.append((case,sentence))
            Random(f"IDDCD/234/order/{index}").shuffle(inputs)
            lines="".join(f"{i+1}. {x}\n" for i,(_,x) in enumerate(inputs))
            if not live:
                question_id=archive(f"round{index}.txt",lines.encode(),write)
            else:
                question_id=sha256(lines.encode()).hexdigest()
            if live or collect:
                print(jsonline(dict(batch=index,questions=[text for _,text in inputs])),
                          flush=True)
                codes=sys.stdin.readline().strip()
            else:
                codes=(ROOT/f"response{index}.txt").read_text().strip()
            require(len(codes)==len(inputs) and all(x in "YNUC" for x in codes),"invalid reply count")
            if not live:
                reply_id=archive(f"response{index}.txt",(codes+"\n").encode(),write)
            else:
                reply_id=sha256((codes+"\n").encode()).hexdigest()
            phases.append(dict(batch=index,count=len(codes),queries=question_id,receipt=reply_id))
            for (case,_),code in zip(inputs,codes,strict=True):
                resolve(case,code,tools)
        for case in cases:move(case,tools,LIMIT)
        n=sum(len(c["log"]) for c in cases)
        scans=sum(c["scans"] for c in cases)
        steps=N*LIMIT+n*48
        require(sum(tools[1].get(k,0) for k in ("normal","familiar","direct"))==scans+steps,
                "unaccounted prefix")
    entries=[]
    for c in cases:
        entries.append(dict(seed=FIRST+c["i"],trace=pack(c["path"]),events=c["log"],
                  omissions=c["omitted"],inspections=c["scans"]))
    metrics={}
    for name,batch in (("first",entries[:N//2]),("sensitivity",entries[N//2:])):
        events=[x for c in batch for x in c["events"]]
        metrics[name]=dict(n=len(events),correct=sum(e["code"]==e["label"] for e in events),
                contrast=sum(len(set(e["scanned"]))>1 for e in events),
                immediate=sum(e["scanned"][0]!=e["scanned"][("UYNC".index(e["code"]))%3] for e in events),
                changed=sum(e["action_changed"] for e in events),
                severe=sum(e["actual"] for e in events),ref=sum(e["baseline"] for e in events))
    result=dict(seal=seal,rounds=phases,steps=steps,checks=scans,groups=metrics)
    if not live:
        result["detail"]=archive("runs.json",(jsonline(entries)+"\n").encode(),collect)
        archive("summary.json",(json.dumps(result,indent=2,sort_keys=True)+"\n").encode(),collect)
    print(jsonline(result),flush=True)

if __name__=="__main__":
    p=ArgumentParser()
    p.add_argument("task",choices=("seal","collect","replay","interactive"))
    task=p.parse_args().task
    if task=="seal":print(check(True))
    else:session(task=="collect",task=="interactive")
