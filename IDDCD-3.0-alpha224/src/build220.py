"""Build deterministic offline releases. The lightweight package omits raw trajectory archives."""
from argparse import ArgumentParser
from hashlib import sha256
from pathlib import Path
import json
import subprocess
import sys
from tempfile import TemporaryDirectory
import zipfile

from build219 import APP_FILES, put
from data219 import HERE, digest, save_json

NAME = 'IDDCD-3.0-Alpha-220'
APP = (*APP_FILES,'mind220.py','kernel220.py','recovery220.py')
INIT = ('vendor/__init__.py','vendor/mem0/__init__.py')


def run(folder, *args, isolated=False):
    proc = subprocess.run([sys.executable, '-BIS' if isolated else '-BES', *map(str,args)],
                          cwd=folder,check=True,capture_output=True,text=True)
    return proc.stdout


def application(target):
    with zipfile.ZipFile(target,'w') as z:
        for path in APP:
            put(z,path,(HERE/path).read_bytes())
        for path in INIT:
            put(z,path,b'')
        put(z,'__main__.py',(HERE/'run220.py').read_bytes())
    # No external dependencies, workspace imports or SDK access needed.
    with TemporaryDirectory() as tmp:
        for m in ('shadow','adaptive219','adaptive220'):
            args=['demo','--scene','patch','--seed','2204621','--until','180','--mode',m]
            x=json.loads(run(tmp,target,*args,isolated=True).splitlines()[-1])
            y=json.loads(run(HERE,'run220.py',*args).splitlines()[-1])
            for key in ('study','version','mode','settled','progress220','progress219','progress218'):
                if x.get(key)!=y.get(key):
                    raise ValueError(('packaged behavior differs',key,x.get(key),y.get(key)))
            if x['mode']!=m or x['settled']!=180:
                raise ValueError('application smoke test')
    print(digest(target),target.name,flush=True)


def manifest():
    if (HERE/'.git').is_dir():
        entries = subprocess.check_output(['git','ls-files','-z'],cwd=HERE).decode().rstrip(chr(0)).split(chr(0))
    else:
        entries = [x.split('  ',1)[1] for x in (HERE/'SHA256SUMS').read_text().splitlines()]
    for name in entries:
        f = HERE/name
        if (not f.is_file() or f.is_symlink() or Path(name).is_absolute() or '..' in Path(name).parts or
                not f.resolve().is_relative_to(HERE) or any(k in Path(name).parts for k in
                ('.venv','.runtime','.git','.env','__pycache__')) or name.endswith(('.db','.sqlite','.pyc'))):
            raise ValueError('unexpected build input '+name)
    return set(entries)


def record():
    import replay220
    import verify220
    verify220.sources()
    save_json(HERE/replay220.SOURCE,replay220.record())
    reports=[verify220.read(k+'220.json') for k in ('main','longrun')]
    audit=verify220.read('audit220.json')['results']
    gate=audit['wide'] and all(x['external_all'] and x['extra_check'] for x in reports)
    info=dict(edition='220.1',files={k:digest(HERE/k) for k in verify220.OUTPUTS},
              meets_research_gates=gate,default_cli='shadow',research='adaptive220')
    save_json(HERE/'results220.json',info)
    verify220.quick()


def archive(folder,compact):
    import verify220
    verify220.quick()
    names=manifest()
    if not compact and 'LIGHTWEIGHT' in names:
        raise ValueError('full release requires raw archives')
    if not set(verify220.OUTPUTS)-set(verify220.RAW) <= names:
        raise ValueError('missing study input')
    if compact:
        if not verify220.COMPACT_RAW <= names:
            raise ValueError('expected audit data for compact package')
        names={x for x in names if not x.endswith('.jsonl.gz')}|verify220.COMPACT_RAW|{'LIGHTWEIGHT'}
    if not compact and not set(verify220.RAW) <= names:
        raise ValueError('missing raw data')
    root=NAME+('-replay' if compact else '')
    target=folder/(root+'.zip')
    listing=[]
    with zipfile.ZipFile(target,'w') as z:
        for f in sorted(names):
            raw=b'Scripts, summaries and independent audits. All other trajectories are in the full package.\n' if f=='LIGHTWEIGHT' else (HERE/f).read_bytes()
            if f.endswith('.jsonl.gz'):
                spec=zipfile.ZipInfo(root+'/'+f,date_time=(2026,12,29,0,0,0))
                spec.external_attr=0o100644<<16
                z.writestr(spec,raw,compress_type=zipfile.ZIP_STORED)
            else:
                put(z,root+'/'+f,raw)
            listing.append(sha256(raw).hexdigest()+'  '+f+chr(10))
        put(z,root+'/SHA256SUMS',''.join(listing).encode())
    with zipfile.ZipFile(target) as z:
        if z.testzip() is not None:
            raise ValueError('archive CRC')
    print(digest(target),target.name,flush=True)
    return target


def check_package(target):
    with TemporaryDirectory() as tmp:
        with zipfile.ZipFile(target) as z:
            z.extractall(tmp)
        root=Path(tmp)/target.stem
        for args in (['verify220.py','--quick'],['verify220.py','--sample','--tests'],
                     ['run220.py','demo','--mode','adaptive220','--until','512','--seed','2204621','--scene','patch']):
            print('Fresh extraction',target.name,*args,flush=True)
            try:
                run(root,*args)
            except subprocess.CalledProcessError as e:
                print(e.stdout[-2400:],e.stderr[-2400:],file=sys.stderr)
                raise


if __name__ == '__main__':
    p=ArgumentParser(description=__doc__)
    p.add_argument('--out',type=Path,default=HERE.parent)
    p.add_argument('--record',action='store_true',help='derive case and dataset checksums after the study')
    p.add_argument('--light',action='store_true')
    p.add_argument('--full',action='store_true')
    p.add_argument('--test',action='store_true',help='verify cleanly extracted bundles')
    opt=p.parse_args()
    folder=opt.out.resolve()
    folder.mkdir(exist_ok=True,parents=True)
    if opt.record:
        record()
    application(folder/(NAME+'.pyz'))
    for compact, enabled in ((True,opt.light),(False,opt.full)):
        if enabled:
            output=archive(folder,compact)
            if opt.test:
                check_package(output)
