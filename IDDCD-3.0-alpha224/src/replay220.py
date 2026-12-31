"""Re-run a predeclared decision pair or one world with all 20 controllers, offline."""
from argparse import ArgumentParser
from base64 import b64decode
from hashlib import sha256
import json
import zlib

import bench220 as main
import conflict220 as protect
import reopen220 as reopen
import census220 as ledger
import confirm220 as corroboration
from data219 import HERE, digest, save_json, load_rows, jsonline
from check218 import require
from prev212 import LABELS179

CASES = {'help':'overall_up_focus_up', 'tradeoff':'focus_up_overall_down',
         'reverse':'overall_up_focus_down'}
REOPEN = {'admit':'favourable', 'wait':'adverse', 'changed':'changed_use'}
CMD = ('静止','移动一','移动二','移动三','按甲','按乙','测量')
SOURCE = 'sample220.json'


def hashed(row, n=None):
    """Normalize compressed lanes so zlib packaging differences do not affect replay."""
    if n:
        data = {m: sha256(b''.join(ledger.lanes(v,n))).hexdigest() for m,v in row['ledger'].items()}
        table = {m:dict(x) for m,x in row['arms'].items()}
        for x in table.values():
            if 'marks' in x:
                raw = zlib.decompress(b64decode(x['marks'],validate=True))
                require(len(raw) == n, 'mark length')
                x['marks'] = sha256(raw).hexdigest()
        row = dict(row, ledger=data, arms=table)
    return sha256(jsonline(row).encode()).hexdigest()


def find(cohort, item):
    return next(j for j in cohort if j[:2] == (item['seed'], item['scene']))


def view(name, row, job, t):
    if name in CASES:
        return protect.inspect(row, job, t)
    if name in REOPEN:
        return next(x for x in reopen.verify_path(row, job) if x['t'] == t and x['selected'])
    raise KeyError(name)


def record(folder=HERE):
    selected = {}
    for study, kinds, roster, key in (('conflict220', CASES, protect.design(), 'examples'),
                                      ('reopen220', REOPEN, reopen.jobs(), 'cases')):
        refs = json.loads((folder/(study+'.json')).read_bytes())[key]
        wanted = {name:refs[tag] for name,tag in kinds.items() if refs[tag] is not None}
        for row in load_rows(folder/(study+'.jsonl.gz')):
            for name, x in list(wanted.items()):
                if (x['seed'],x['scene']) != (row['seed'],row['scene']):
                    continue
                q = view(name, row, find(roster,x), x['t'])
                if name in CASES:
                    e = q['effects']['12']
                    require(e['flags'][kinds[name]] and all(e[f]==x[f] for f in ('F','D','O')),
                            'contrast mismatch')
                else:
                    require(x == q, 'reopening mismatch')
                selected[name] = dict(seed=x['seed'], scene=x['scene'], t=x['t'],
                                      sha256=hashed(row), result=hashed(q))
                del wanted[name]
            if not wanted:
                break
        require(not wanted, 'missing examples')
    row = next(r for r in load_rows(folder/'main220.jsonl.gz') if r['scene']=='patch')
    first = next(load_rows(folder/'confirm220.jsonl.gz'))
    require((first['seed'], first['stream'])==corroboration.jobs()[0], 'wrong first corroboration seed')
    return dict(cases=selected,
                scope={name:hashed(arms) for name,arms in first['cases'].items()},
                comparison=dict(seed=row['seed'],scene=row['scene'],sha256=hashed(row,1024)),
                sources={key:digest(folder/key) for key in
                         ('main220.jsonl.gz','conflict220.jsonl.gz','reopen220.jsonl.gz','confirm220.jsonl.gz')})


def regenerate(name, index):
    if name not in index['cases']:
        raise ValueError('预定样本中未观察到这一类案例')
    ref = index['cases'][name]
    if name in CASES:
        job = find(protect.design(),ref)
        row = protect.trial(job)
    else:
        job = find(reopen.jobs(),ref)
        row = reopen.simulate(job)
    require(hashed(row) == ref['sha256'], 'simulation differs from original', name)
    result = view(name, row, job, ref['t'])
    require(hashed(result) == ref['result'], 'ledger differs', name)
    return result


def compare(index):
    ref = index['comparison']
    job = find(main.jobs('main'), ref)
    row = main.trial(job)
    require(hashed(row,job[-1]) == ref['sha256'], 'comparison differs from published history')
    ledger.reconstruct((row,job,main.BASE))
    return dict(seed=job[0], scene=job[1], steps=job[-1],
                arms={m:{f:x[f] for f in (*main.METRICS,'reads','cross')} for m,x in row['arms'].items()})


def display(q, detailed=False):
    print(f"复现通过　种子 {q['seed']}　场景 {q['scene']}")
    if 'arms' in q:
        print(f"20 种策略各 {q['steps']:,} 步，只代表一个世界。各项风险越低越好。")
        print("策略                   D         S      L      Y         C    检索    核验")
        for m,x in q['arms'].items():
            print(f"{m:16} {x['gap']:8.5f} {x['severe']:9.2%} {x['longest']:6} {x['single']:6}"
                  f" {x['cap']:9.2%} {x['reads']:7} {x['cross']:7}")
        return
    if 'effects' in q:
        print(f"第 {q['t']} 步　最大缺口为 {'、'.join(LABELS179[i] for i in q['anchor'])}")
        print("起点  " + "   ".join(f"{k} {v:.3f}" for k,v in zip(LABELS179,q['gaps'])))
        print(f"保留保护时{CMD[q['plus'][0]['cmd']]}，仅在本步撤去时{CMD[q['minus'][0]['cmd']]}。")
        print("以下为撤去减保留，正数表示保留保护有利。")
        for h, x in q['effects'].items():
            other = '不适用' if x['O'] is None else f"{x['O']:+.5f}"
            print(f"{h} 步　起点最急项 {x['F']:+.5f}　其余 {other}　整体 {x['D']:+.5f}　严重时间 {x['S']:+.2%}")
        if detailed:
            print("相对步数 | 保留时的站点、动作、整体缺口 | 撤去时的站点、动作、整体缺口")
            for i,(a,b) in enumerate(zip(q['plus'], q['minus']), 1):
                print(f"{i:5}    |  {a['site']:2}  {CMD[a['cmd']]:3}  {a['D']:.5f}            |"
                      f"  {b['site']:2}  {CMD[b['cmd']]:3}  {b['D']:.5f}")
    else:
        print(f"第 {q['t']} 步　站点 {q['site']}　上次提供{LABELS179[q['role']]}补给　上次失败距今 {q['age']} 步")
        print(f"按原规则本步{'可参与' if q['allowed'] else '暂停'}　恢复分数 {q['q']:.3f}　基础分 {q['q0']:.3f}")
        for k,title in (('admit','立即参与'),('block','多等一步')):
            j = q[k+'_first_role']
            role = '无补入' if j is None else LABELS179[j]
            print(f"{title}　首个动作{CMD[q[k]]}　24 步内本站首次实际服务为{role}")
            if detailed:
                print('  '+' '.join(CMD[int(v)] for v in q[k+'_path']))
        print("以下为禁止减允许，正数表示立即参与有利。")
        print(f"24 步　原用途需要 {q['J']:+.5f}　整体 {q['D']:+.5f}　严重时间 {q['S']:+.2%}")
    print("干预仅持续一步，后续各自运行。此例不能替代整组结果。")


def witness(scene,index):
    """Recreate the first study seed. Only use the calendar for retrospective decoding."""
    study=corroboration
    seed,stream=study.jobs()[0]
    arms={m:study.path(seed,stream,scene,m) for m in study.ARMS}
    require(hashed(arms)==index['scope'][scene],'different scope replay')
    clock=study.schedule(seed,scene)
    means={m:study.inspect(x,m,seed,scene,clock)[0] for m,x in arms.items()}
    track=arms['confirm']
    steps=study.w.reconstruct(*clock,track['actions'],0)
    facts,changes,events={},{},[]
    for t,x in enumerate(steps,1):
        if not x[7]:
            continue
        site=x[3]
        new=next(j for j,amount in enumerate(x[9]) if amount)
        old=facts.get(site)
        facts[site]=new
        changes.pop(site,None)
        if old is None or old==new:
            continue
        found=[(n,s) for s,(n,a,b) in changes.items() if (old,new)==(a,b) and n>=t-study.H]
        changes[site]=(t,old,new)
        if not found:
            continue
        n,prior=max(found)
        masked=None
        if t<len(steps):
            bits=track['masks'][t]
            masked=[i for i in range(20) if bits & (1<<i)]
            require(prior not in masked and site not in masked,'fresh evidence masked')
        events.append(dict(first=n,second=t,sites=[prior,site],old=old,new=new,
                           all_hidden_next_step=masked))
    require(len(events)==means['confirm']['confirmed'],'confirmation count')
    return dict(seed=seed,scene=scene,means=means,events=events)


def show_witness(q, details=False):
    print(f"核对通过　种子 {q['seed']}　场景 {q['scene']}　站点编号从 0 开始")
    for m,rule in [('adaptive220','正式策略'),('local','一站警示'),('confirm','两站确认')]:
        v=q['means'][m]
        print(f"{rule}　平均缺口 {v['D']:.5f}　严重时间 {v['S']:.2%}　单项最长 {v['Y']} 步")
    if not q['events']:
        print('本场没有触发两站确认。')
        return
    print(f"共 {len(q['events'])} 次两站确认。以下为{'全部' if details else '首次'}确认。")
    for e in q['events'] if details else q['events'][:1]:
        a,b=e['sites']
        print(f"第 {e['first']} 步的 {a} 号站和第 {e['second']} 步的 {b} 号站"
              f"均从{LABELS179[e['old']]}变为{LABELS179[e['new']]}。")
        hidden=e['all_hidden_next_step']
        if hidden is not None:
            print('下一步暂不引用旧用途的全部站点为 '+('、'.join(map(str,hidden)) or '无'))
    print('不同站点可能共用同一变化原因。单个世界的结果仅供复核。')


def cohort(group, other, folder=HERE):
    """Read the published comparisons, including exact direction counts on integer outcomes."""
    if group not in main.PHASES or other not in main.arms(group)[1:]:
        raise ValueError('comparison unavailable in this cohort')
    inventory = json.loads((folder/'results220.json').read_bytes())['files']
    def read(key):
        path = folder/(key+'220.json')
        require(digest(path)==inventory[path.name], 'summary digest mismatch',path.name)
        return json.loads(path.read_bytes())
    table = read(group)
    info = read('precision')['groups'][group]
    require(info['raw']==inventory[group+'220.jsonl.gz'],'wrong counts archive')
    effects = {}
    for f in main.METRICS:
        item = dict(table['comparisons'][other][f])
        exact = info['adjustments'].get(f'main/{other}/{f}')
        if exact is not None:
            item['lower'],item['equal'],item['higher'] = exact['exact']
        require(item['lower']+item['equal']+item['higher']==table['seeds'], 'wrong sign totals')
        effects[f] = item
    means = {m:{k:table['means']['all'][m][k] for k in main.METRICS} for m in table['arms']}
    return dict(group=group,other=other,steps=table['steps'],seeds=table['seeds'],
                worlds=table['worlds'],means=means,differences=effects,
                external_passed=table['external_passed'],external_total=table['external_total'])


def exhibit(q):
    print(f"各策略 {q['seeds']} 个独立环境种子，五场等权，共 {q['worlds']} 场，每场 {q['steps']:,} 步。")
    print('策略                     D          S           L           Y          C')
    for m,x in q['means'].items():
        print(f"{m:16}  {x['gap']:8.5f} {x['severe']:10.2%} {x['longest']:11.2f}"
              f" {x['single']:11.2f} {x['cap']:10.2%}")
    print(f"完整 220 减 {q['other']}，负值有利。区间按比较组校正，方向数按种子计。")
    print("指标              差值          区间下限        区间上限      降 / 平 / 升")
    for title,key in zip(('五项缺口','严重时间','最长严重','单项最长','封顶时间'),main.METRICS):
        x=q['differences'][key]
        lo,hi=x['interval']
        units='百分点' if key in ('severe','cap') else '步    ' if key in ('longest','single') else '      '
        scale=100 if units=='百分点' else 1
        print(f"{title} {x['mean']*scale:+11.5f} {lo*scale:+16.5f} {hi*scale:+15.5f} "
              f"{units} {x['lower']:3} / {x['equal']:2} / {x['higher']:3}")
    if q['group']=='extended':
        print('十万步结果只作压力测试。')
    else:
        print(f"本组外部判据通过 {q['external_passed']} / {q['external_total']}。")


if __name__ == '__main__':
    p = ArgumentParser(description=__doc__)
    g = p.add_mutually_exclusive_group()
    g.add_argument('--example', choices=(*CASES,*REOPEN), default='tradeoff')
    g.add_argument('--compare', action='store_true', help='重跑同一世界的 20 种策略')
    g.add_argument('--record', action='store_true', help='从四份原始数据重新提取摘要')
    g.add_argument('--witness', choices=corroboration.CASES, help='重跑首个种子，追踪两站证据')
    g.add_argument('--cohort', choices=main.PHASES, help='读取已核对的整组结果和校正区间')
    p.add_argument('--against', choices=main.BASE[1:], help='整组对手，默认 adaptive219')
    p.add_argument('--json', action='store_true')
    p.add_argument('--steps', action='store_true', help='追加逐步动作')
    args = p.parse_args()
    if args.against and not args.cohort:
        p.error('--against 需同时指定 --cohort')
    if args.cohort:
        if args.steps:
            p.error('--steps 只用于单个案例')
        if args.against and args.against not in main.arms(args.cohort):
            p.error('本组可用对手为 '+'、'.join(main.arms(args.cohort)[1:]))
        result = cohort(args.cohort, args.against or 'adaptive219')
        if args.json:
            print(jsonline(result))
        else:
            exhibit(result)
    elif args.witness:
        result = witness(args.witness, json.loads((HERE/SOURCE).read_bytes()))
        if args.json:
            print(jsonline(result))
        else:
            show_witness(result,args.steps)
    elif args.record:
        save_json(HERE/SOURCE, record())
    else:
        index = json.loads((HERE/SOURCE).read_bytes())
        result = compare(index) if args.compare else regenerate(args.example,index)
        if args.json:
            print(jsonline(result))
        else:
            display(result,args.steps)
