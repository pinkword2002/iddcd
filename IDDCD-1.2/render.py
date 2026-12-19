"""Pack only aggregate results and synthetic trajectories in an offline report."""
from pathlib import Path
import csv,json
ROOT=Path(__file__).resolve().parent

def render(source,out):
    source,out=Path(source),Path(out)
    out.mkdir(exist_ok=True,parents=True)
    target=out/'IDDCD-1.2.html'
    def read(name):
        return json.loads((source/(name+'.json')).read_text(encoding='utf-8'))
    def table(name):
        with (source/(name+'.csv')).open(encoding='utf-8',newline='') as f:
            return list(csv.DictReader(f))
    keys='willing go correct response practiced opening growth release balance compiled reported acquired recognition help pair'.split()
    traces=read('traces')
    for r in traces:
        r['events']=[[round(e[k],6) for k in keys] for e in r['events']]
    obj=dict(traces=traces,keys=keys,students=read('human')['conditions'],
             skills=table('skills'),guard=table('robust'),design=table('recovery'),folds=read('challenge'))
    encoded=json.dumps(obj,ensure_ascii=False,separators=(',',':'),allow_nan=False).replace('<',r'\u003c')
    page=(ROOT/'report.in.html').read_text(encoding='utf-8')
    if page.count('@@DATA@@')!=1: raise ValueError('missing data marker')
    page=page.replace('@@DATA@@',encoded)
    with target.open('x',encoding='utf-8',newline='') as f:f.write(page)
    print(target)
