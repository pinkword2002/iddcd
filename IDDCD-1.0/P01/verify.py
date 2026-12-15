"""Run invariant tests and regenerate all JSON files in a private temporary directory."""
from pathlib import Path
import unittest, tempfile, json
from math import isclose
import experiment,test_model
def close(x,y):
    if isinstance(x,dict):return x.keys()==y.keys() and all(close(v,y[k]) for k,v in x.items())
    if isinstance(x,list):return len(x)==len(y) and all(close(a,b) for a,b in zip(x,y))
    if isinstance(x,float):return isclose(x,y,abs_tol=1e-12,rel_tol=1e-12)
    return x==y
def main():
    suite=unittest.defaultTestLoader.loadTestsFromModule(test_model)
    if not unittest.TextTestRunner(verbosity=2).run(suite).wasSuccessful():raise SystemExit(1)
    with tempfile.TemporaryDirectory() as td:
        experiment.default(td)
        base=Path(__file__).parent/'results'
        names=lambda p:{x.name for x in Path(p).glob('*.json')}
        if names(td)!=names(base):raise ValueError('file list differs')
        for name in sorted(names(td)):
            read=lambda p:json.loads((Path(p)/name).read_text(encoding="utf-8"))
            if not close(read(base),read(td)):raise ValueError(name)
            print('match',name)
if __name__=='__main__':main()
