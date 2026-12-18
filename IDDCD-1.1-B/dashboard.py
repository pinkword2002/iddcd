from pathlib import Path
import csv,json
ROOT=Path(__file__).resolve().parent
def build():
    tables={}
    for name in ['classroom','noise','prediction','contrasts']:
        with (ROOT/'results'/(name+'.csv')).open(encoding='utf-8-sig') as f:
            tables[name]=list(csv.DictReader(f))
    (ROOT/'IDDCD-1.1-B.html').write_text((ROOT/'report.html.in').read_text(encoding='utf-8').replace('__DATA__',json.dumps(tables)),encoding='utf-8')
if __name__=='__main__':
    build()
