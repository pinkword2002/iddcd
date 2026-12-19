"""Audit aggregates independently of the large external data archive."""
from pathlib import Path
import math, json, csv, hashlib, collections
import numpy as np
from iddcd12.state import interval

ROOT = Path(__file__).resolve().parent

def require(test, message):
    if not test:
        raise ValueError(message)

def near(a,b):
    if not math.isclose(float(a),float(b),rel_tol=1e-8,abs_tol=1e-9):
        raise ValueError(f'not close: {a} versus {b}')

def index(d):
    return {f.name:hashlib.sha256(f.read_bytes()).hexdigest() for f in d.iterdir() if f.is_file()}

def check(out):
    out=Path(out)
    def table(label):
        with (out / (label+'.csv')).open(encoding='utf-8',newline='') as f:
            return list(csv.DictReader(f))
    def read(label):
        return json.loads((out / (label+'.json')).read_text(encoding='utf-8'))
    reference=ROOT/'results'
    h=index(out)
    saved=json.loads((ROOT/'result_hashes.json').read_text())
    require(saved==index(reference),'changed packaged results')
    require(h.keys()==saved.keys(),'expected a complete set from run.py all')
    for f in h:
        if f.endswith('.json'):
            read(f[:-5])
    hh=read('human')
    require(hh['splits']==[[119,121],[40,40],[40,40]],'split')
    paired=table('paired_losses')
    g=np.array([r['stratum'] for r in paired])
    require(collections.Counter(g)=={'IG':40,'EG':40},'test stratum counts')
    t=hh['conditions']['test']
    arr={k:np.array([float(r[k]) for r in paired]) for k in t['scores']}
    for k,data in arr.items():
        near(data.mean(),t['scores'][k]['nll'])
    for k,d in t['contrasts'].items():
        a,b=k.split('-')
        delta=arr[a]-arr[b]
        z=interval(delta,g)
        near(d['wins'],(delta<0).sum())
        # Shuffled paired file has a different Monte Carlo order.
        near(z['mean'],d['mean'])
        require(d['low']<=z['mean']<=d['high'],'contrast bounds')
    for s in ('robust','guard'):
        keys=['case','step']+(['pick'] if s=='guard' else [])
        block=table(s+'_blocks')
        for row in table(s):
            subset=[r for r in block if all(r[k]==row[k] for k in keys)]
            require(len({r['seed'] for r in subset})==len(subset)==20,'seed pairing')
            for k in row:
                if k not in keys and k in block[0] and row[k]!='':
                    near(sum(int(r[k]) for r in subset),row[k])
            if s=='robust':
                require(int(row['new_ever'])<=int(row['old_ever'])<=int(row['issued']),'guard nesting')
    groups=collections.defaultdict(list)
    for r in table('skill_blocks'):
        groups[r['setting'],r['policy'],r['count']].append(r)
    for row in table('skills'):
        a,p,n=row['setting'],row['policy'],row['count']
        compared=groups[a,p,n];base=groups[a,'random',n]
        require(len(compared)==len(base)==12,'learning blocks')
        metric='issued' if a=='null' else 'passed'
        for k in ('accuracy','passed','issued'):
            if row[k]!='':near(row[k],np.mean([float(r[k]) for r in compared]))
        z=interval([float(j[metric])-float(i[metric]) for i,j in zip(base,compared)])
        for k in ('low','high','mean'):
            near(z[k],row['diff' if k=='mean' else k])
    sim=read('simulation')
    for k,sub in sim['community'].items():
        for key in ('tries','pairs','passed','closing','accuracy'):
            near(sub[key],np.mean([float(r[key]) for r in table('community_blocks') if r['policy']==k]))
    for k,data in sim['replay'].items():
        near(data['mean'],np.mean([float(r[k]) for r in table('replay')]))
    tr=read('traces')
    require(len(set((r['kind'],r['gate'],r['seed'],r['response']) for r in tr))==len(tr)==72,'trace factorial')
    for r in tr:
        require(len(r['events'])==32,'trial count')
        stock=tries=0
        for e in r['events']:
            near(e['opening'],stock)
            stock+=e['growth']-e['release']
            near(e['balance'],stock)
            tries+=e['go']
            near(tries,e['practiced'])
            if r['gate']=='no_report':near(e['reported'],0)
    require(len(table('drive'))==180,'activation grid')
    require(len(table('folds'))==50,'five folds')
    design=table('recovery')
    require(len(design)==72,'recovery rows')
    keys=['selected_via','selected_mixed','selected_direct','tied']
    for row in design:
        near(sum(int(row[k]) for k in keys),row['repetitions'])
        if row['span']=='fixed':near(row['tied'],row['repetitions'])
        if row['generator']=='hidden_via':
            twin=next(a for a in design if a['generator']=='mixed' and
                      all(row[k]==a[k] for k in ('span','mid_gain','train','test')))
            require(all(row[k]==twin[k] for k in keys),'observational equivalence')
    print('Internal consistency checks passed.')
    different=[k for k in sorted(saved) if saved[k]!=h[k]]
    if different:
        raise ValueError('Not byte-identical to reference. Check runtime, BLAS, float rounding or files: '+str(different))
    print(len(h),'files byte-identical to saved SHA256 digests.')
