"""Action-only verification of the development-suspension replication.

Independent integer calendar, physics, window accounting, actual severe outcomes,
and exact interpolation of a paired empirical bootstrap. No subject imports.
"""
from argparse import ArgumentParser
from base64 import b64decode
from collections import deque
from concurrent.futures import ProcessPoolExecutor
from fractions import Fraction
import gzip
from hashlib import sha256
import json
from math import sumprod
from pathlib import Path
from random import Random
from struct import Struct
from zlib import decompressobj

from audit_check221 import Calendar,ensure,matching,run_length,signature,step


HOME=Path(__file__).resolve().parent
WORLDS=range(32370000,32370096)
CASES=("pair","cycle","split","relay")
FULL,NO_PAUSE,NO_FOREIGN="adaptive223","nodevvalue223","nogrowth223"
ARMS=(FULL,NO_PAUSE,NO_FOREIGN)
REPORT="growth223.json"
ARCHIVE="growth223.jsonl.gz"
CHECKED="growth223_check.json"
PROTOCOL="766821828f065443600c7660a775bbfc5d5af72caec8a31ddbc15d50001fb366"
FRAME=Struct("<HB")
HASH=Struct("<HBB10d")
LENGTH=2240
CUT=1024


def sources(directory,report):
    lock=HOME/"growth223_lock.json"
    matching(PROTOCOL,signature(lock))
    matching(PROTOCOL,report["lock"])
    matching(signature(directory/ARCHIVE),report["archive"])
    spec=json.loads(lock.read_bytes())
    matching([spec[k] for k in ("worlds","draw","stream","reps","scenes","arms","steps")],
             [list(WORLDS),32379002,32379001,50000,list(CASES),list(ARMS),LENGTH])
    for file,key in (("lock223.json","primary"),("frozen222.json","previous"),
                     ("frozen221.json","prior")):
        for name,h in spec["files"].items():
            ensure(signature(HOME/name)==h,"source discrepancy",name)
        matching(signature(HOME/file),spec[key])
        spec=json.loads((HOME/file).read_bytes())
    for name,h in spec["files"].items():
        ensure(signature(HOME/name)==h,"inherited file",name)


def decode(text):
    inflate=decompressobj()
    raw=inflate.decompress(b64decode(text,validate=True),3*LENGTH+1)
    ensure(len(raw)==3*LENGTH and inflate.eof and not inflate.unconsumed_tail and
           not inflate.unused_data,"truncated or padded action stream")
    return raw


def loss(gaps):
    peak=max(gaps)
    return sum(gaps)/20+.35*peak+.30*int(peak>=.75)+.10*int(peak>=1.)


def verify_windows(saved,gaps,stream):
    rand=Random("IDDCD223/rights/"+str(stream))
    starts=done=widths=admitted=joint=waiting=empty=0
    next_start=CUT+1
    for start,ids,groups,changed,probs,bits,record in saved["windows"]:
        count=len(ids)
        ensure(count in (1,2) and type(start) is int and next_start<=start<=LENGTH
               and max(gaps[start-1])<.75 and
               len(set(ids))==len(changed)==len(probs)==len(bits)==len(groups)==count,
               "assignment outside support")
        ensure(all(type(i) is int and i>0 for i in ids)
               and all(type(v) is int and 0<v<2**20 for v in changed),"invalid nominations")
        starts+=1
        widths+=count
        admitted+=sum(bits)
        empty+=int(not any(bits))
        next_start=start+12
        weights=[]
        for bit,p,key in zip(bits,probs,groups,strict=True):
            ensure(type(p) is float and .15<=p<=.80 and type(bit) is bool and bit==(rand.random()<p),
                   "unmatched assignment")
            ensure(key[0]=="role" and key[2] in (0,1) and
                   key[3] is (max(gaps[start-1])>=.55),"group mismatch")
            weights.append((bit-p)/(p*(1.-p)))
        if next_start>LENGTH+1:
            ensure(record is None,"outcome beyond horizon")
            waiting=LENGTH-start+1
            continue
        done+=1
        joint+=int(count==2)
        value=sum(loss(d) for d in gaps[start:next_start])/12
        delta=loss(gaps[start-1])-value
        terms=[q*delta for q in weights]
        interaction=terms[0]*weights[1] if count==2 else None
        matching([value,terms,interaction],record,"credit")
    expected=dict(starts=starts,complete=done,paired_complete=joint,waiting=waiting,
                  slot_trials=widths,slot_allow=admitted,no_decision=empty,rejected=widths-admitted,
                  pairs=widths-starts,canceled=0)
    matching(expected,{k:saved["summary"][k] for k in expected})
    return starts,done


def permissions(mode,rec):
    cut=rec["cut"]
    final=rec["network"]
    for stage in ("before","summary"):
        info=rec[stage]
        ensure(info["growth_off"] is (mode==NO_FOREIGN)
               and (mode!=NO_FOREIGN or not info["external_births"])
               and (mode!=NO_PAUSE or not info["development_stops"]),"wrong mechanism",mode)
        ensure(0<=info["units"]==info["added"]-info["removals"]<=20
               and info["decision_nodes"]<=info["eligible_proposals"]<=info["active"]<=info["kept"]
               and info["proposal_checks"]==info["proposal_losses"]+info["proposal_wins"]
               and info["development_help"]+info["development_harm"]<=info["development_checks"]
               and not info["no_external"],"invalid authority accounting")
    ensure(not cut["votes"] and not rec["before"]["starts"] and not rec["before"]["decision_nodes"]
           and rec["summary"]["units"]==final["present"] and final["peak"]<=20,
           "unexpected decision before withdrawal")
    for entry in (cut,final):
        ensure(not any(entry[k] for k in ("raw_labels","teacher_live","teacher_rejections")),
               "active or invalid source")
    cols=("teacher_receipts","teacher_calls","teacher_positive","teacher_labels")
    exposure=tuple(cut[k] for k in cols)
    matching(exposure,tuple(final[k] for k in cols))
    return exposure


def path(cal,case,stream,mode,rec):
    """Rebuild from marks, without trusting saved success bits or reported scores."""
    exposure=permissions(mode,rec)
    commands=decode(rec["actions"])
    masks=decode(rec["masks"])
    origin=cal.root
    positions={}
    history=[origin[1]]
    checksum=sha256()
    current=[deque() for _ in range(3)]
    maxima=[0,0,0]
    table=[0,0]
    last=-10
    tokens=reads=checks=paid=hits=moves=offers=probes=0
    charges=0.
    service=cost=0
    fee=0.
    for t,(word,flags) in enumerate(FRAME.iter_unpack(commands)):
        cmd=word%8
        words=(word>>3)%512
        read=(word>>12)%8
        launch=word>>15
        event=flags%8
        role=(flags>>3)%2
        ensure(cmd<7 and words<=256 and event<=4 and launch==(event==4)
               and read==(event==3) and (not role or event in (2,4))
               and (not launch or cmd in (1,2,3)),"unaccounted command",t)
        if event in (2,4):
            ensure(t-last>=6,"checks too close",t)
            last=t
        for i,active in enumerate((cmd==6,read,launch)):
            if active:
                used=current[i]
                while used and used[0]<=t-32:
                    used.popleft()
                used.append(t)
                maxima[i]=max(maxima[i],len(used))
                ensure(len(used)<=(2,10,4)[i],"budget breached",t)
        tokens+=words
        reads+=read
        checks+=launch
        probes+=role*launch
        offers+=role
        paid+=int(cmd==6)
        moves+=int(cmd in (1,2,3))
        site=origin[0]
        bits=int.from_bytes(masks[3*t:3*t+3],"little")
        ensure(bits<1<<20 and (t>=CUT or not bits),"premature mask")
        while bits:
            index=(bits & -bits).bit_length()-1
            ensure(index in positions and positions[index][1]+1<t,"unavailable record")
            table[int(positions[index][0]!=cal.schedules[case][t][0][index])]+=1
            bits &= bits-1
        origin,served,fill,price=step(cal,case,t,origin,cmd,words)
        receipts=[0.]*5
        if served>=0:
            receipts[served]=fill
            positions[site]=(served,t)
            hits+=1
        gaps=origin[1]
        ensure(flags//16==int(any(v>=.75 for v in gaps))+2*int(served>=0),
               "inconsistent actual result",t)
        history.append(gaps)
        checksum.update(HASH.pack(word,flags,site,*gaps,*receipts))
        charges+=price
        if t>=CUT:
            service+=int(served>=0)
            cost+=int(cmd==6)
            fee+=price
    matching(checksum.hexdigest(),rec["physical"])
    matching(table,[rec["masked_valid"],rec["masked_stale"]])
    matching(sum(table),rec["network"]["masked"])
    matching(sum(rec["routes"].get(k,0) for k in ("normal","familiar","direct")),LENGTH)
    expected=dict(peak=maxima,tokens=tokens,reads=reads,cross=checks,paid=paid,hits=hits,
                  moves=moves,fees=charges,role_offers=offers,role_checks=probes)
    matching(expected,{k:rec[k] for k in expected},"budget")
    after=history[CUT+1:]
    bad=[max(g)>=.75 for g in after]
    size=len(after)
    high=sum(bad)
    per_need=max(run_length(x>=.75 for x in series) for series in zip(*after))
    observed=dict(n=size,S=high/size,C=sum(max(g)==1. for g in after)/size,
                  D=sum(sum(g)/5 for g in after)/size,L=run_length(bad),Y=per_need,
                  hits=service,paid=cost,fees=fee,late=sum(bad[size//2:])/(size//2))
    matching(observed,rec["post"],"outcomes")
    win=verify_windows(rec,history,stream)
    return high,(commands[:CUT*3],exposure),win


def world(job):
    seed,stream,rows=job
    cal=Calendar(seed)
    counts=dict.fromkeys(ARMS,0)
    proposals=settled=0
    for case,obj in zip(CASES,rows,strict=True):
        matching([obj[k] for k in ("group","seed","case","stream","steps","calendar","packets","lock")],
                 ["relation",seed,case,stream,LENGTH,cal.signature[case],None,PROTOCOL])
        ensure(set(obj["arms"])==set(ARMS),"mismatched arms")
        seen=[]
        for key in ARMS:
            high,prior,(opened,finished)=path(cal,case,stream,key,obj["arms"][key])
            counts[key]+=high
            proposals+=opened
            settled+=finished
            seen.append(prior)
        ensure(seen[0]==seen[1]==seen[2],"training or teacher imbalance")
    return seed,counts,proposals,settled

def replay(data,workers):
    def jobs():
        random=Random(32379001)
        with gzip.open(data,"rt",encoding="utf8") as stream:
            for key in WORLDS:
                block=[json.loads(next(stream)) for _ in CASES]
                yield key,random.getrandbits(64),block
            ensure(next(stream,None) is None,"excess rows")
    records={}
    assigned=finished=0
    def collect(items):
        nonlocal assigned,finished
        for key,value,a,b in items:
            records[key]=value
            assigned+=a
            finished+=b
    if workers==1:
        collect(map(world,jobs()))
    else:
        with ProcessPoolExecutor(max_workers=workers) as pool:
            collect(pool.map(world,jobs(),chunksize=1))
    matching(list(records),list(WORLDS))
    return records,assigned,finished


def samples(n,reps):
    random=Random(32379002)
    for _ in range(reps):
        counts=bytearray(n)
        for _ in range(n):
            counts[random.randrange(n)]+=1
        yield bytes(counts)


def contrast(values,hist):
    order=list(values.values())
    n=len(order)
    bootstrap=sorted(sumprod(order,row) for row in hist)
    def quantile(level):
        p=(len(bootstrap)-1)*level
        i=int(p)
        y=bootstrap[i]+(p-i)*(bootstrap[i+1]-bootstrap[i])
        return y/(n*4864)
    bounds=[quantile(Fraction(k,80)) for k in (1,79)]
    total=sum(order)
    mean=Fraction(total,n*4864)
    top=max(abs(v) for v in order)
    omissions={k:Fraction(sum(v for j,v in values.items() if j!=k),(n-1)*4864) for k in values}
    max_delta=max(abs(v-mean) for v in omissions.values())
    return dict(mean=float(mean),interval=list(map(float,bounds)),passed=bounds[1]<0,
                wins=sum(v<0 for v in order),ties=order.count(0),losses=sum(v>0 for v in order),
                delta_steps=total,peak_steps=top,
                largest=[dict(seed=k,steps=v) for k,v in values.items() if abs(v)==top],
                omitted=[float(min(omissions.values())),float(max(omissions.values()))],
                max_change=float(max_delta),
                influential=[k for k,v in omissions.items() if abs(v-mean)==max_delta])


def independent(rows,archive):
    weights=list(samples(len(rows),50000))
    tests={}
    for key in (NO_PAUSE,NO_FOREIGN):
        per_world={k:x[FULL]-x[key] for k,x in rows.items()}
        tests[key]=contrast(per_world,weights)
    return dict(lock=PROTOCOL,archive=archive,n=len(rows),paths=len(rows)*4*3,
                actions=len(rows)*4*3*LENGTH,denominator=len(rows)*4*(LENGTH-CUT),
                totals={arm:sum(row[arm] for row in rows.values()) for arm in ARMS},
                comparisons=tests,replicated=tests[NO_PAUSE]["passed"],
                beats_no_external_growth=tests[NO_FOREIGN]["passed"])


def run(directory,workers):
    record=directory/REPORT
    report=json.loads(record.read_bytes())
    sources(directory,report)
    rows,opened,finished=replay(directory/ARCHIVE,workers)
    calculated=independent(rows,report["archive"])
    matching(calculated,report)
    ensure(calculated["actions"]==2580480 and calculated["denominator"]==466944,
           "unmatched physical counts")
    return dict(lock=PROTOCOL,summary=signature(record),archive=report["archive"],
                checker=signature(HOME/"growth223_check.py"),physics=signature(HOME/"audit_check221.py"),
                worlds=len(rows),paths=calculated["paths"],steps=calculated["actions"],
                windows=opened,completed=finished,intervals=len(calculated["comparisons"]))


if __name__=="__main__":
    p=ArgumentParser()
    p.add_argument("--root",type=Path,default=HOME)
    p.add_argument("--workers",type=int,choices=(1,2,3),default=1)
    p.add_argument("--write",action="store_true")
    opt=p.parse_args()
    verification=run(opt.root,opt.workers)
    output=opt.root/CHECKED
    if opt.write:
        with output.open("x",encoding="utf8") as f:
            json.dump(verification,f,sort_keys=True,indent=2)
            f.write("\n")
    elif output.exists():
        matching(verification,json.loads(output.read_bytes()))
    print(json.dumps(verification))
