"""Assemble the tested modules into the offline page, without dependencies."""
from pathlib import Path
import json,sys
root=Path(__file__).resolve().parent
def render():
    src=root/'src'
    modules={'BASE':'loop.js','MULTI':'multi.js','DYNAMIC':'dynamics.js','AGENT':'agent.js',
             'PROBE':'probe.js','UI':'interface.js','CSS':'style.css'}
    values={key:(src/file).read_text(encoding='utf-8') for key,file in modules.items()}
    values['DATA']=json.dumps({k:json.loads((root/'results'/f'{k}.json').read_text(encoding='utf-8'))
                               for k in ['batch','replay']},ensure_ascii=False,allow_nan=False,separators=(',',':'))
    template=(root/'app.in.html').read_text(encoding='utf-8')
    for key,value in values.items():
        tag='@@'+key+'@@'
        assert template.count(tag)==1 and '</script' not in value.lower()
        template=template.replace(tag,value)
    return template
if __name__=='__main__':
    out=Path(sys.argv[1]) if len(sys.argv)>1 else root/'IDDCD-2.0-alpha3.html'
    out.write_text(render(),encoding='utf-8',newline='')
