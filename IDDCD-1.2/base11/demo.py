"""Small runnable demonstrations, using only the frozen local artifact and NumPy."""
import argparse
import numpy as np
from study import DEST, BONUS, simulate
from learner import Student, Policy
from iddcd.engine import Config, histories, prime, design, Skill, N
from world import World
from structures import Search, Catalog, lesson, test_accuracy, challenge, mutate
from recall import Guard

def load():
    return World.load(DEST/'world.npz'), np.loadtxt(DEST/'prior.csv',delimiter=',',skiprows=1)

def one_case(number,group,w,prior):
    i=number-1
    d=design()
    j=0 if group=='A' else 1
    warm=np.array([prime(histories(i,Config())[j])])
    right=np.zeros((1,25));scores=np.full_like(right,.5)
    skill=Skill(i)
    for k in range(1,25):
        right[0,k]=skill.practice()
        scores[0,k]=skill.accuracy
    data=dict(warm=warm,case=np.array([0]),right=right,score=scores,
              rate=np.full((24,1),.75),
              **{name:np.asarray(d['choice' if name=='draw' else name]).reshape(-1,N)[:24,i:i+1] for name in ('draw','reply')})
    for label,cfg in [('原版',Policy()),('历史预测与探索',Policy('history',BONUS)),('多模型与探索',Policy('meta',BONUS))]:
        print(f'\n{label} / 案例 {number} / {group} 组')
        result=simulate(data,cfg,w,prior,record=True)
        print('轮次   回应预期  探索增量  发言概率   发言   实际回应  期末存量')
        for u in range(24):
            row={k:v[u,0] for k,v in result.items() if v.ndim>=2}
            feedback=str(int(row['y'][0])) if row['spoke'] else '—'
            print(f"{u+1:>3}   {row['expected'][0]:>7.3f}   {row['bonus']:>7.3f}   {row['p']:>7.3f}     {int(row['spoke'])}       {feedback}      {row['closing']:.3f}")
        print(f"发言 {result['attempts'][0]} 次，独立新题正确率 {result['accuracy'][0]:.1%}")

def integrated(w,prior,expect='meta',bonus=BONUS,seed=21526,n=128,reverse=True):
    # Generate a new challenge from each internally confirmed pair.
    rng=np.random.default_rng(seed)
    key,sign=challenge(rng,n,2)
    st=Student(np.tile([.5,0.],(n,1)),Policy(expect,bonus),w,prior)
    bank=Catalog()
    a=Search(n,'pair')
    lesson(st,a,key,sign,seed+1)
    bank.remember('A',a)
    ok=a.rule>=0
    print(f'阶段一　{n} 个模拟个体中 {ok.sum()} 个采纳双线索规则。')
    if not ok.any():return
    # Ineligible agents pause here. Restrict both the history and its matching catalog.
    from structures import subset
    sub=subset(st,ok)
    filtered=Catalog()
    filtered.entries['A']=tuple(v[ok].copy() for v in bank.entries['A'])
    child,csign=mutate(a.rule[ok],a.sign[ok],seed+2)
    b=Search(sub.n,'grow')
    lesson(sub,b,child,csign,seed+3)
    solve=test_accuracy(b,child,csign)
    print(f'阶段二　新生成的三线索任务中 {(solve==1.).sum()} 个通过全部 128 道新题。')
    target=-sign[ok] if reverse else sign[ok]
    ret=Guard(sub.n,filtered,'A')
    before=test_accuracy(ret,key[ok],target)
    attempts=lesson(sub,ret,key[ok],target,seed+4,rounds=8)
    after=test_accuracy(ret,key[ok],target)
    print(f'阶段三　回到同名任务，规则{"反转" if reverse else "不变"}。仅统计进入阶段二的个体。')
    print(f'作答前平均正确率 {before.mean():.2%}，8 轮中平均练习 {attempts.mean():.2f} 次，之后为 {after.mean():.2%}。')
    return dict(n=n,entered=int(ok.sum()),solved=int((solve==1).sum()),before=before.mean(),after=after.mean())

if __name__=='__main__':
    p=argparse.ArgumentParser(description='IDDCD 1.1 D 模拟课堂')
    p.add_argument('--case',type=int,help='原版课堂案例 1 至 1920，留空时运行四项联动示例')
    p.add_argument('--group',choices=['A','B'],default='B')
    p.add_argument('--predictor',choices=['meta','history','latent','direct','beta','delta'],default='meta')
    p.add_argument('--bonus',type=float,default=BONUS)
    p.add_argument('--seed',type=int,default=21526)
    p.add_argument('--same',action='store_true',help='回到旧任务时不反转规则')
    args=p.parse_args()
    w,prior=load()
    if args.case is not None:
        if not 1<=args.case<=N:p.error('case must be between 1 and 1920')
        one_case(args.case,args.group,w,prior)
    else:
        integrated(w,prior,args.predictor,args.bonus,args.seed,reverse=not args.same)
