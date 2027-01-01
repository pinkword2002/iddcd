"""Offline integrity, accounting, regeneration and independent physical checks.

Default invocation is read-only. Use the appropriate Python interpreter with
optional dependencies for --sdk. Full study regeneration writes to a new directory.
"""
from argparse import ArgumentParser
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from data219 import HERE
from verify219 import ensure, near, read, hash_check, signature as legacy_signature

LOCK = '0171227fd57c044c79b9a95d3f99bd326a375b7f8aa58fc85a4a1f7b77441975'
ADDITIONAL = {
    'transfer_plan220.md':'65a3d98e6c24d2c7243d3d6c03293b57a93872cffd6ea4fc05ff2fe0729264b2',
    'transfer220.py':'3789c316c014db818ee11e3bc16ae0996901d9b084162ed8a73adb74087c3503',
    'guard_check220.py':'9a36faf6648779fdfd156594066e960813aa44c1a9d6bd339c1ee90c038cdd8b',
    'confirm_plan220.md':'0b2e373474d685668b1170c1183e8706586423c0e408063e171cede750a041f2',
    'confirm220.py':'e0c9dca30346fc6c50fb780b7d2682a91a514e54937e6a9cb2605141c31c811f',
    'attribution_plan220.md':'4f920274303ca30f130da5891b5ee911f6e6ed52da73643bf38bb6fe79f95c50',
    'attribution220.py':'2957fc40f85d9a717273ebdd4d84fbf57c6a567e90ee0a8daeb25cba53cced2c',
    'warning_plan220.md':'ea01c52406f7acd82a1ab72ad360d61e8d77f34a403dd33cda37a3ed4d62505d',
    'warning220.py':'4a5a37b02a5a709096d26d7315d57b0050d769fa90cf09e65e3a6641329b0d3e',
    'threshold220.py':'79575a3e118d025397ed5be5ad71c8bca897131d0b8a368d0e1d66284611ea17',
    'threshold_plan220.md':'5a85587890f11f03911e4232b2f2ed2a3e7be5e8db238d38a39064b4806f1994',
    'risk_plan220.md':'3bf1cd356983cf9b8b764dfef808abaa1bf599fd8423ce2dbe62e652d2c719c9',
    'risk220.py':'d64e9cbc68ebec084290a09870ef0e19745c4e0d8bcd89fa0c79670590ed0813',
    'reopen220.py':'9954479b4618caf57f61c590cab4753d1f96e87a362300c4ae85dfe95cf3db8b',
    'topology_plan220.md':'8329412915cd58c786ab7a890960f9fff2502811b275327bc51dd29f048bf23e',
    'topology220.py':'65d330573f73b262f8e96add5805f43ddca7f680c819091186c4738e7e578d2b',
    'reference220/topology220.initial':'8f3057994777ab85e236bb2e714c913655eda39ecac3a7ee1a5037b4966dbdad',
    'cadence_plan220.md':'1348a22d823c3d0050945a8c2609fbd0d346ca41add9be4dbe9d884fb40b2fbe',
    'cadence220.py':'3d84187d252a44d2b735530bbc8095e8c5dea2151ebfb9c8ae5e96e7871d73e5',
}
PHASES = ('main','longrun','extended')
RAW = tuple(k+'220.jsonl.gz' for k in (*PHASES,'audit','conflict','reopen','cadence','topology','warning','attribution','confirm','transfer'))
COMPACT_RAW = {'audit220.jsonl.gz', 'attribution220.jsonl.gz'}
MATERIAL = [f[:-9]+'.json' for f in RAW]
EXTRA = ('factors','risk','threshold','precision','bounds','sample','rival_check','rival_switch','cost','continuity_native',
         'continuity_graph','continuity_sdk','continuity_rolling','long_sdk','long_rolling')
OUTPUTS = sorted([*RAW,*MATERIAL,*[k+'220.json' for k in EXTRA],
                  *['physical_'+g+'220.json' for g in PHASES]])


def sources():
    hash_check(HERE,'frozen220.json',LOCK)
    before = read('frozen220.json')
    ensure(len(before['files']) == 202, 'frozen set')
    for path, h in {**before['files'], **ADDITIONAL}.items():
        hash_check(HERE,path,h)
    from mind220 import DEFAULT
    from kernel220 import study_id
    from bench220 import fingerprint
    from audit217 import DEFINITIONS
    import tune220
    for name, h in DEFINITIONS.items():
        hash_check(HERE,name,h)
    obj = read('tune220.json')
    rows = obj.pop('rows')
    ensure(obj == tune220.summarize(rows) and list(DEFAULT) == obj['params'] == before['params']
           and obj['actions'] == 3932160 and obj['winner'] == 15, 'parameter selection')
    ensure((before['kernel'],before['bench']) == (study_id(),fingerprint()), 'study identity')
    ensure(read('prior219.json')['n'] == 39392, 'historical prior')
    print('Source, tuning and definitions checked', flush=True)


def inventory():
    summary = read('results220.json')
    ensure(set(summary['files']) == set(OUTPUTS), 'results list')
    compact = (HERE/'LIGHTWEIGHT').is_file()
    for name,h in summary['files'].items():
        if compact and name in RAW and name not in COMPACT_RAW:
            continue
        hash_check(HERE,name,h)
    if (HERE/'SHA256SUMS').exists():
        checked = set()
        for line in (HERE/'SHA256SUMS').read_text().splitlines():
            h,name = line.split('  ',1)
            ensure(name not in checked,'duplicate listing')
            hash_check(HERE,name,h)
            checked.add(name)
        required = (set(OUTPUTS)-set(RAW)|COMPACT_RAW if compact else set(OUTPUTS))
        ensure(required|set(read('frozen220.json')['files'])|set(ADDITIONAL)|{'results220.json'}
               <= checked, 'incomplete package')
    for name,h in read('sample220.json')['sources'].items():
        ensure(summary['files'][name] == h, 'sample link')
    print('Compact audit package' if compact else 'Complete archive', 'hashes checked', flush=True)
    return compact


def signature(row):
    return dict(legacy_signature(row), trace220_sha256=row['trace220_sha256'],
                progress220=row['progress220'])


def recovery(base=HERE,backends=None):
    from kernel215 import BACKENDS,PHASES
    from continuity220 import SCENES, SEEDS, SHORT, LONG, LONG_SCENE, LONG_SEED
    backends=BACKENDS if backends is None else backends
    direct=(LONG_SCENE,LONG_SEED)
    short=dict(zip(SCENES,SEEDS,strict=True))
    seen={}
    total_exits=0
    for b in backends:
        doc=read("continuity_"+b+"220.json",base)
        golden = ([direct] if b=="native" else []) + list(short.items())
        ensure(b==doc["backend"] and [(c["scene"],c["seed"]) for c in doc["cases"]]==golden,
               "recovery population",b)
        ensure(doc["steps"]==sum(c["steps"] for c in doc["cases"]) and
               doc["exits"]==sum(c["interruptions"] for c in doc["cases"]),"totals",b)
        total_exits+=doc["exits"]
        for c in doc["cases"]:
            key=(c["scene"],c["seed"])
            long=key==direct
            sig=signature(c)
            ensure(seen.setdefault(key,sig)==sig and c["backend"]==b,"recovery signature",key,b)
            st=c["boundaries"]
            ensure(c["absolute_target_idempotent"] and c["interruptions"]==len(PHASES)
                   and tuple(v["cut"] for v in st[:-1])==PHASES
                   and tuple(v["target"] for v in st[:-1])==(LONG if long else SHORT)
                   and st[-1]["settled"]==c["steps"] and all(v["replayed"]<=64 for v in st),
                   "interruption boundaries",key)
            ensure(c["steps"]==c["distinct_keys"]==c["effect_receipts"]==c["six_views_checked"]
                   ==sum(c["policies"].values())==sum(c["routes"].values())==(10000 if long else 576),
                   "lost or duplicate step",key)
            p=c["progress220"]
            ensure(p["disproved"] <= p["aliases"] and p["reopened"] ==
                   p["same"]+p["new_role"]+p["new_use"] and
                   p["returns"]==p["reopened"]+p["failed_again"] and p["learned"]<=12
                   and p["changed"]<=p["screened"]<=c["steps"], "priority/counter drift",key)
            q=c["progress219"]
            ensure(q["invited"]==q["pending"]+q["completed"]==c["progress217"]["offered"]["cross"]
                   and q["cancelled"]==0 and q["pending"]<=2 and q["cells"]<=8 and
                   all(q[k]==c["progress218"][k] for k in ("invited","completed","pending","authorized")),
                   "delayed labels",key)
            if b in ("sdk","rolling"):
                ensure(all(sum(r["plugins"][k] for r in st)>0 for k in ("searches","contexts")),
                       "inactive SDK")
            if b=="rolling":
                ensure(sum(r["plugins"]["rotations"] for r in st)>0,"missing rotation")
    for b in ("sdk","rolling"):
        if b not in backends:
            continue
        c=read("long_"+b+"220.json",base)
        last=c["intervals"][-1]
        ensure(signature(c)==seen[direct] and c["backend"]==b and c["reopened_at"]==last["at"]==10000,
               "long SDK recovery",b)
        ensure(last["contexts"]==313 and last["searches"]==c["memory_calls"]
               and last["indexed"]-last.get("copied",0)==c["verified_firsts"]
               and last.get("rotations",0)==(19 if b=="rolling" else 0)
               and all(x["active"]<=64 for x in c["intervals"]),"SDK integration counts",b)
    print("matching runtime signatures",len(seen),"traces,",total_exits,"forced exits",flush=True)
    return seen


def competition(group):
    from bench220 import OWN, EXTERNAL, LONG, METRICS, MARGINS, INTERNAL, jobs, arms
    q = read(group+'220.json')
    b = read('physical_'+group+'220.json')
    design = read('frozen220.json')['design'][group]
    ensure(q['arms']==design['arms']==list(arms(group)) and
           q['worlds']==design['worlds']==len(jobs(group))==5*q['seeds'] and
           q['draws']==50000 and q['steps']==design['steps'] and
           b['trajectories']==len(q['arms'])*q['worlds'] and
           b['steps']==q['actions']==b['trajectories']*q['steps'],'roster',group)
    sha = read('results220.json')['files']
    ensure(b['archive'] == sha[group+'220.jsonl.gz'], 'physical ledger identity')
    whole = q['means']['all']
    for m in q['arms']:
        tab = b['table'][m]
        v = whole[m]
        n = tab['steps']
        ensure(n==q['worlds']*q['steps'], 'denominator')
        for key,field,scale in (('high','severe',n), ('capped','cap',n),
                                ('longest','longest',q['worlds']), ('single','single',q['worlds'])):
            near(tab['sums'][key]/scale, v[field])
        near(sum(v['need'])/5,v['gap'])
        for a,c in zip(tab['severe_by_need'],v['severe_by_need'],strict=True):
            near(a/n,c)
        near(tab['per_tick']['fees']*q['steps'],v['fees'])
        if m==OWN:
            c=v['counts']
            ensure(c['reopened']==c['same']+c['new_role']+c['new_use'] and
                   c['reopened']+c['failed_again']==c['returns'] and c['disproved']<=c['aliases'],
                   'monitor totals')
    outside = LONG[1:] if group=='extended' else EXTERNAL
    passed=[]
    for m in q['arms'][1:]:
        for f in METRICS:
            t=q['comparisons'][m][f]
            near(t['mean'],whole[OWN][f]-whole[m][f])
            lo,hi=t['interval']
            ok=hi<0. if f in ('gap','severe') else hi<=MARGINS[f]
            ensure(t['improved']==(hi<0.) and t['worse']==(lo>0.) and
                   t['passed']==ok and t['margin']==MARGINS[f] and
                   t['lower']+t['equal']+t['higher']==q['seeds'], 'contrast',m,f)
            if m in outside:
                passed.append(ok)
    ensure(q['external_passed']==sum(passed) and q['external_total']==len(passed)
           and q['external_all']==all(passed),'gates')
    if group!='extended':
        for m in INTERNAL:
            v=q['comparisons'][m]
            ensure(q['protected'][m]==(v['severe']['improved'] and v['single']['improved']
                   and v['gap']['interval'][1]<=.005),'protection gate')
        ensure(q['extra_check']==(q['protected']['passive220'] and
               q['comparisons']['passive220']['gap']['improved']), 'additional check gate')
        fac=read('factors220.json')[group]
        for f,cell in fac['metrics'].items():
            near(sum(cell[t]['mean'] for t in fac['stages']),cell['difference'])
            near(cell['difference'],q['comparisons']['adaptive219'][f]['mean'])
    if group=='longrun':
        t=read('threshold220.json')
        ensure(t['archive']==b['archive'] and t['family']==24 and
               t['steps_checked']==5*q['steps']*q['worlds'], 'scoring sensitivity')
        for m,v in t['means'].items():
            near(v['S75'],whole[m]['severe'])
        for m,c in t['comparisons'].items():
            ensure(t['robust'][m]==all(z['interval'][1]<0 for z in c.values()), 'sensitivity rule')
        r=read('risk220.json')
        ensure(r['steps_checked']==4*q['steps']*q['worlds'] and
               r['archive']==b['archive'] and len(r['worlds'])==q['worlds'],'risk check')
        for m,x in r['means']['all'].items():
            near(x['background']+x['state']+x['immediate'],whole[m]['severe'])
            for k in ('single','severe'):
                near(x['tail_'+k],whole[m]['worst_tenth'][k])
    print(group,q['actions'],'actions, outside checks',sum(passed),'/',len(passed),flush=True)
    return q


def checks():
    from cost220 import summarize
    import audit220
    cost = read('cost220.json')
    ensure(all(cost[k]==v for k,v in summarize(cost['runs']).items()),'cost accounting')
    x=read('audit220.json')
    hist=read('results220.json')['files']
    ensure(x['digest']==hist['audit220.jsonl.gz'] and x['source']==audit220.sources(),
           'audit cohort or controller')
    q=x['results']
    ensure(q['steps']==1474560 and q['probe_steps']==245760 and len(q['estimates'])==32 and
           q['passed']==sum(e['passed'] for e in q['estimates']) and q['wide']==(q['passed']==32),
           'independent pressure design')
    for e in q['estimates']:
        hi=e['hi']
        ensure(e['passed']==(hi<0 if e['margin']==0 else hi<=e['margin']), 'audit gate')
    limits=read('bounds220.json')
    ensure(limits['archive']==x['digest'] and limits['pairs']==7680 and
           limits['weight']==.5 and limits['horizon']==32, 'paired information limit')
    for arm in audit220.ARMS:
        z=limits['means'][arm]
        near(z['avg'], (z['restored']+z['swapped'])/2)
        near(z['avg'], sum(z[k] for k in ('informed','hidden','before','later')))
        near(z['swapped']-z['restored'], z['directed_route']+z['directed_later'])
        ensure(sum(c['n'] for c in limits['history'][arm].values())==2560,'observation cohorts')
    c=read('conflict220.json')
    ensure(c['archive']==hist['conflict220.jsonl.gz'] and c['counts']['n']==39680 and
           c['counts']['replicated']==5120 and c['family']==16 and c['off_steps']==1269760 and
           c['extra_steps']==317440, 'fork population')
    z=read('reopen220.json')
    u=z['totals']
    ensure(z['archive_sha256']==hist['reopen220.jsonl.gz'] and z['worlds']==480 and
           z['steps']==1536 and z['family']==len(z['estimates'])==13 and
           u['fixed_orders']==2*u['eligible']==u['failed']+u['same']+u['changed'] and
           u['lower']+u['higher']+u['equal']==u['selected'] and
           z['actions']==737280+48*u['selected'], 're-admission')
    v=z['estimates']
    near(v['all_D']['mean'],v['block_all_minus_rule']['mean']-v['admit_all_minus_rule']['mean'])
    m=read('topology220.json')
    ensure(m['archive_sha256']==hist['topology220.jsonl.gz'] and m['actions']==2097152 and
           m['family']==35 and m['negative_controls']==128 and
           m['means']['fixed']['adaptive220']['rechecks']==0 and
           m['means']['fixed_shared']['adaptive220']['changed']==0, 'topology')
    ensure(read('cadence220.json')['design']['actions']==1572864,'cadence')
    attr=read('attribution220.json')
    ensure(attr['digest']==hist['attribution220.jsonl.gz'] and attr['results']['actions']==983040
           and attr['results']['negative_control']==128, 'role attribution')
    probe=read('warning220.json')
    ensure(probe['archive']==hist['warning220.jsonl.gz'] and probe['actions']==1843200 and
           probe['family']==51 and all(x['masked_ticks']==0 for x in probe['means']['stable'].values()),
           'blind warning experiment')
    two = read('confirm220.json')
    ensure(two['plan']==ADDITIONAL['confirm_plan220.md'] and two['archive']==hist['confirm220.jsonl.gz']
           and two['family']==81 and two['seeds']==96 and two['actions']==3317760 and
           all(x['masked_ticks']==0 for x in two['means']['stable'].values()) and
           two['candidate']==all(two['conditions'].values()), 'two-station corroboration experiment')
    import transfer220
    longtest=read('transfer220.json')
    ensure(longtest['archive']==hist['transfer220.jsonl.gz'] and
           longtest['config']==transfer220.check_lock() and longtest['seeds']==64 and
           longtest['actions']==5760000 and longtest['family']==[56,18] and
           longtest['worlds']==576 and set(longtest['comparisons'])=={'adaptive220','local'},
           'corroboration transfer')
    for outcome in longtest['comparisons'].values():
        ensure(outcome['within_margins']==all(outcome['conditions'].values()) and
               outcome['transfers']==(outcome['wide_better'] and outcome['within_margins']),
               'transfer decision')
    rounding=read('precision220.json')
    ensure(rounding['maps']['raw']==hist['topology220.jsonl.gz'] and
           rounding['maps']['counts']['exact_sequential']==1024 and
           all(rounding['groups'][g]['raw']==hist[g+'220.jsonl.gz'] for g in PHASES),
           'precision and sign audit')
    print('Independent pressure checks',q['passed'],'/ 32, intervention counts and costs checked',flush=True)
    return q['wide']


def quick():
    sources()
    compact=inventory()
    primary, long, extended=map(competition,PHASES)
    ensure(sum(x['actions'] for x in (primary,long,extended))==173107200,'overall sample')
    passed=checks()
    recovery()
    eligible=all((passed,primary['external_all'],long['external_all'],primary['extra_check'],long['extra_check']))
    ensure(read('results220.json')['meets_research_gates']==eligible,'decision gate')
    print('Research criteria satisfied:',eligible,flush=True)
    return compact


def run(*cmd, out=None):
    fixed=[sys.executable,'-B',*map(str,cmd)]
    print('+',*fixed,flush=True)
    env=dict(os.environ, MEM0_TELEMETRY='false')
    if out is None:
        subprocess.run(fixed,cwd=HERE,check=True,env=env)
    else:
        with Path(out).open('xb') as stream:
            subprocess.run(fixed,cwd=HERE,check=True,env=env,stdout=stream)


def sample():
    import replay220
    obj=read('sample220.json')
    for key in obj['cases']:
        q=replay220.regenerate(key,obj)
        print(key,q['seed'],q['scene'],q['t'],flush=True)
    replay220.compare(obj)
    for c in ('mixed','isolated'):
        replay220.witness(c,obj)
    print('All example hashes and 20-arm replay confirmed',flush=True)
    run('rival_study220.py','--check')
    run('rival_switch220.py','--check')


def statistics():
    for group in PHASES:
        run('bench220.py','--group',group,'--recount')
    run('factors220.py','--check')
    run('statistics_check220.py')
    run('audit220.py','--quick')
    run('attribution220.py','--quick')
    run('warning220.py','--check')
    run('confirm220.py','--check')
    run('transfer220.py','--check')
    run('precision220.py','--check')
    run('conflict220.py','--recount')
    run('reopen220.py','--check')
    run('topology220.py','--check')
    run('risk220.py','--summary')
    run('threshold220.py','--summary')
    run('cadence220.py','--check')
    run('rival_study220.py','--check')
    run('rival_switch220.py','--check')


def physical(jobs):
    run('census220.py','--check','--jobs',jobs)
    run('audit220.py','--ledger')
    run('bounds220.py','--check')
    run('bounds_check220.py')
    run('attribution220.py','--ledger')
    run('warning220.py','--check')
    run('confirm220.py','--check')
    run('guard_check220.py')
    run('transfer220.py','--check')
    run('conflict_verify220.py')
    run('cadence220.py','--rebuild')
    run('cadence_audit220.py')
    run('risk220.py','--check','--jobs',jobs)
    run('threshold220.py','--check','--jobs',jobs)
    run('reopen220.py','--check')
    run('topology220.py','--check')


def runtime(sdk=False):
    from kernel215 import BACKENDS
    backends=BACKENDS if sdk else ('native',)
    with TemporaryDirectory() as tmp:
        out=Path(tmp)
        for backend in backends:
            run('continuity220.py',backend,'--out',out)
        if sdk:
            for b in ('sdk','rolling'):
                run('long220.py','--backend',b,'--ticks',10000,out=out/('long_'+b+'220.json'))
        seen=recovery(out,backends)
        ensure(seen==recovery(HERE,backends),'new continuity signatures')


def regenerate(out, jobs):
    """Rerun the finite decision and risk experiments without touching published outputs."""
    out=out.resolve()
    out.mkdir(parents=True,exist_ok=True)
    if any(out.iterdir()):
        raise ValueError('use an empty output folder')
    run('tune220.py','--jobs',jobs,'--out',out)
    for group in PHASES:
        run('bench220.py','--jobs',jobs,'--group',group,'--out',out)
        run('census220.py','--jobs',jobs,'--group',group,'--data',out,'--out',out)
    run('risk220.py','--jobs',jobs,'--data',out,'--out',out)
    run('threshold220.py','--jobs',jobs,'--data',out,'--out',out)
    for name in ('reopen220','topology220','warning220','confirm220'):
        run(name+'.py','--jobs',jobs,'--out',out)
    run('transfer220.py','--out',out,'--jobs',min(jobs,2))
    for name in ('factors220','audit220','conflict220','attribution220'):
        run(name+'.py','--out',out)
    run('cadence220.py','--study','--out',out)
    run('bounds220.py','--data',out)
    run('precision220.py','--data',out)
    run('rival_study220.py','--study',out=out/'rival_check220.json')
    run('rival_switch220.py','--study',out=out/'rival_switch220.json')
    compare=['tune220.json','precision220.json','bounds220.json',*MATERIAL,'risk220.json','threshold220.json','factors220.json','rival_check220.json','rival_switch220.json',
             *['physical_'+g+'220.json' for g in PHASES]]
    for name in compare:
        ensure(read(name,out)==read(name), 're-run different from archive',name)
    for name in RAW:
        hash_check(out,name,read('results220.json')['files'][name])
    print('Fresh decisions and all study aggregates matched')


def main():
    p=ArgumentParser(description=__doc__)
    p.add_argument('--jobs',type=int,default=3)
    p.add_argument('--quick',action='store_true',help='default, check release integrity and totals')
    p.add_argument('--sample',action='store_true',help='re-simulate matched examples and one 20-arm world')
    p.add_argument('--tests',action='store_true',help='run all Alpha 220 regression tests')
    p.add_argument('--stats',action='store_true',help='recompute estimates and intervals from full data')
    p.add_argument('--physical',action='store_true',help='reconstruct the action and risk ledgers')
    g=p.add_mutually_exclusive_group()
    g.add_argument('--native',action='store_true',help='rerun 25 crash tests on the default backend')
    g.add_argument('--sdk',action='store_true',help='require local dependencies and rerun all 85 crash tests')
    p.add_argument('--replay',type=Path,metavar='EMPTY_DIR',help='regenerate all decision studies, hours of CPU time')
    args=p.parse_args()
    if args.jobs<1:
        p.error('positive process count required')
    compact=quick()
    if compact and (args.stats or args.physical):
        p.error('analysis of all historical actions requires the full package')
    if args.sample:
        sample()
    if args.tests:
        run('-m','unittest','discover','-p','test_*220.py')
    if args.native or args.sdk:
        runtime(args.sdk)
    if args.stats:
        statistics()
    if args.physical:
        physical(args.jobs)
    if args.replay:
        regenerate(args.replay,args.jobs)
    print('Alpha 220 verification complete',flush=True)


if __name__=='__main__':
    main()
