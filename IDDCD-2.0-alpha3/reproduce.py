"""Independent replay, using only the Python standard library and Node.js."""
from pathlib import Path
import subprocess as sp
import sys,tempfile
root=Path(__file__).resolve().parent
def run(*args):
    sp.run(['node',*args],cwd=root,check=True)
def check(generated,reference):
    if generated.read_bytes()!=reference.read_bytes():
        raise SystemExit('Mismatch: '+str(reference.name))
    print('MATCH',reference.name,flush=True)
if __name__=='__main__':
    run('--test',*[str(p) for p in sorted((root/'tests').glob('*.test.js'))])
    with tempfile.TemporaryDirectory() as tmp:
        dest=Path(tmp)/'study'
        run('src/study3.js',str(dest))
        run('src/ablation.js',str(dest/'ablation.json'))
        run('src/replay.js',str(dest/'replay.json'))
        for name in ('probes.json','pairs.csv','batch.json','ablation.json','replay.json'):
            check(dest/name,root/'results'/name)
        if (root/'build.py').exists():
            sp.run([sys.executable,'build.py',str(dest/'rebuilt.html')],check=True,cwd=root)
            check(dest/'rebuilt.html',root/'IDDCD-2.0-alpha3.html')
