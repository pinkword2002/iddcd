"""Optional no-browser JS/Python consistency check. Requires Node.js."""
import json, random, subprocess
from pathlib import Path
from dynamics import Process

page=Path(__file__).with_name('IDDCD-1.1-B.html').read_text(encoding='utf-8')
code=page.split('<script>')[1].split('</script>')[0]
rng=random.Random(18)
samples=[[0.,0.,.4,.6,0.],[0.,1.,1.,0.,1.]]+[[rng.randint(0,100)/100 for _ in range(5)] for _ in range(100)]
expected=[]
for b,d,s,c,z in samples:
    a=Process(1)
    a.stock[:]=d
    a.start([b,0],susceptibility=[1,0])
    x=a.finish(s,accept_cog=1.,accept_em=c,attained=z)
    expected.append([x['act'][0,0],x['pressure'][0,0],x['closing'][0]])
prefix="""
const assert=require("node:assert/strict"), nodes={};
const arr=()=>Array.from({length:4},()=>({setAttribute(){},classList:{toggle(){}}}));
const buttons=arr(), sections=arr();
const document={getElementById(k){return nodes[k]??=( {value:'0'} )},
querySelectorAll(k){return k==='nav button'?buttons:k==='section'?sections:[]}};
buttons.forEach(b=>b.click=()=>b.onclick());
Object.entries({world:'stock',split:'fresh',ns:'fresh',refill:'0.3',z:'1'}).forEach(([k,v])=>document.getElementById(k).value=v);
"""
checks="""
for(let w of ['stock','off','trace'])for(let s of ['shift','fresh']){
 $('world').value=w;$('split').value=s;$('ns').value=s;render();
 assert.equal($('bars').innerHTML.match(/class="score/g).length,5);
 assert.equal($('noise').innerHTML.match(/<tr>/g).length,6);
 assert.ok(!$('desc').textContent.includes('NaN'));
}
for(let z of ['1','0'])for(let r of ['0.0','0.3']){
 $('z').value=z;$('refill').value=r;render();
 assert.equal($('grade').innerHTML.match(/<tr>/g).length,z=='0'?4:6);
}
$('restart').onclick();assert.equal($('sat').textContent,'不适用');
let samples=SAMPLES;
console.log(JSON.stringify(samples.map(row=>{
 knobs.forEach(([k],i)=>$(k).value=row[i]);change();
 return ['act','pr','end'].map(k=>Number($(k).textContent));
})));
""".replace('SAMPLES',json.dumps(samples))
actual=json.loads(subprocess.run(['node'],input=prefix+code+checks,text=True,check=True,capture_output=True).stdout)
assert len(actual)==len(expected)
for row,ref in zip(actual,expected):
    for x,y,tol in zip(row,ref,[.00050001,.00005001,.00005001]):
        assert abs(x-y)<=tol
print('JS display calculations agree with Python at displayed precision for 102 settings. No visual test.')
