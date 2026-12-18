"""Full, offline reproduction entry. Run from an extracted directory."""
import os
for v in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS'):
    os.environ[v]='1'
import sys
sys.dont_write_bytecode=True
import csv, pathlib, unittest, io, platform, json, numpy as np
from prediction import evaluate,sensitivity,noisy_attainment
from probes import contrast,example
from classroom import run_classroom,threshold_scan

ROOT=pathlib.Path(__file__).resolve().parent
OUT=ROOT/'results'


def save(name,rows):
    with (OUT/(name+'.csv')).open('w',newline='',encoding='utf-8-sig') as file:
        w=csv.DictWriter(file,fieldnames=rows[0].keys())
        w.writeheader()
        w.writerows(rows)


def main():
    OUT.mkdir(exist_ok=True)
    stream=io.StringIO()
    result=unittest.TextTestRunner(stream=stream,verbosity=2).run(
        unittest.defaultTestLoader.discover(str(ROOT),pattern='test_*.py'))
    if result.testsRun==0 or not result.wasSuccessful():
        raise RuntimeError(stream.getvalue())
    print('Tests passed:',result.testsRun,flush=True)
    (OUT/'tests.txt').write_text(stream.getvalue().split('-----')[0].strip()+f'\n{result.testsRun} passed\n',encoding='utf-8')
    results=evaluate()
    for name,rows in zip(('prediction','contrasts','weights','equivalence'),results):
        save(name,rows)
    for name,fn in (('noise',noisy_attainment),('sensitivity',sensitivity),('probe',contrast),('trajectory',example),
                    ('classroom',run_classroom),('threshold',threshold_scan)):
        print(name,flush=True)
        save(name,fn())
    (OUT/'version.json').write_text(json.dumps(dict(python=platform.python_version(),numpy=np.__version__,
        train=171201,fresh=171202,shift=171203,sensitivity=171204,p19=190071),indent=2)+'\n')
    from dashboard import build
    build()
    print('Complete. Results in',OUT)


if __name__=='__main__':
    main()
