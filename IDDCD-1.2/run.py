"""IDDCD 1.2. No network access unless the user explicitly selects fetch."""
from __future__ import annotations
import os
for v in ('OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','OMP_NUM_THREADS'):
    os.environ[v]='1'
import argparse,sys,subprocess
from pathlib import Path
import hashlib
import numpy as np
from iddcd12.community import Community,Design
from iddcd12.dynamics import Parameters
from iddcd12.rules import Pathway,evidence,robust_evidence,robust_approved

ROOT=Path(__file__).resolve().parent


def simulate(out):
    from iddcd12.study import run
    from iddcd12.guard import risk,robust_test
    from iddcd12.mechanisms import counterfactuals
    from iddcd12.identify import run as identify
    run(out)
    risk(out)
    robust_test(out)
    counterfactuals(out)
    identify(out)


def human(archive,out):
    from iddcd12.empirical import analyze
    from iddcd12.robustness import evaluate_folds
    from iddcd12.challenge import run_challenge
    from iddcd12.inference import train_for_use
    analyze(archive,out)
    evaluate_folds(archive,out)
    run_challenge(archive,out)
    train_for_use(archive,out)


def fetch(path):
    from urllib.request import urlopen
    from iddcd12.empirical import URL,SHA
    if path.exists():raise FileExistsError('Refusing to overwrite an existing archive')
    with urlopen(URL,timeout=60) as f:data=f.read(3_000_000)
    if hashlib.sha256(data).hexdigest()!=SHA:raise RuntimeError('checksum mismatch')
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open('xb') as f:f.write(data)
    print('SHA256 OK',path)


def demo(args):
    p=Pathway(strategy=args.policy,slots=args.slots,compile_on=not args.block,
              access=not args.no_access,report=not args.silent)
    w=Community(1,Design(seed=args.seed,response=args.response),Parameters(direct=args.direct),p)
    print(' t   p(go)   reply   correct   stock  practices  acquired')
    for s in w.run(trace=True):
        print('%2d   %.3f       %s        %s    %6.2f      %2d        %s'%(
            s['round'],s['willing'],str(int(s['response'])) if s['go'] else '-',
            str(int(s['correct'])) if s['go'] else '-',s['balance'],s['practiced'],
            'Y' if s['acquired'] else 'N'))
    print('128 unseen items, before release check:',w.env.transfer(w.rules)[0])
    print('Evidence (fair, constant-rate):',evidence(w.rules)[0],robust_evidence(w.rules)[0])
    print('Transfer, guarded:',w.env.transfer(w.rules,recall=robust_approved(w.rules))[0])


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',nargs='?',default='demo',
        choices=['demo','test','fetch','sim','human','all','verify','forecast','report','design','pilot'])
    parser.add_argument('--archive',type=Path,default=ROOT/'private'/'raw_data.zip')
    parser.add_argument('--out',type=Path,default=ROOT/'replication')
    parser.add_argument('--seed',type=int,default=121935)
    parser.add_argument('--direct',type=float,default=.5)
    parser.add_argument('--slots',type=int,default=2)
    parser.add_argument('--response',type=float,default=.75)
    parser.add_argument('--policy',default='disagreement',choices=['random','coverage','disagreement'])
    parser.add_argument('--silent',action='store_true')
    parser.add_argument('--block',action='store_true')
    parser.add_argument('--no-access',action='store_true')
    parser.add_argument('--history',type=Path)
    parser.add_argument('--group',type=int,default=0,choices=[0,1])
    args=parser.parse_args()
    action=args.action
    if action=='fetch':return fetch(args.archive)
    if action=='test':
        for wd in [ROOT,ROOT/'base11']:
            subprocess.run([sys.executable,'-m','unittest','discover','-v']+
                           (['-s','tests'] if wd==ROOT else []),check=True,cwd=wd)
        return
    if action=='demo':return demo(args)
    if action=='forecast':
        from iddcd12.inference import next_probability
        import json
        if args.history:
            data=json.loads(args.history.read_text(encoding='utf-8'))
        else:
            print('Synthetic example only')
            data=[(a,int(j%4!=a)) for a in range(4) for j in range(15)]+[(2,1)]*4
        print(dict(zip(('A1','A2','A3','A4'),map(float,next_probability(data,args.group)))))
        return
    if action=='verify':
        from audit import check
        return check(args.out)
    if action=='report':
        from render import render
        return render(ROOT/'results',args.out)
    if args.out.exists() and any(args.out.iterdir()):
        parser.error('Choose an empty --out directory')
    if action in ('human','all') and not args.archive.is_file():
        parser.error('Provide --archive raw_data.zip, or run the explicit fetch command first.')
    args.out.mkdir(exist_ok=True,parents=True)
    if action=='pilot':
        from iddcd12.pilot import run as pilot
        pilot(args.history,args.out)
    if action=='design':
        from iddcd12.identify import run as identify
        identify(args.out)
    if action in ('sim','all'):simulate(args.out)
    if action in ('human','all'):human(args.archive,args.out)
    print('Results:',args.out)


if __name__=='__main__':main()
