/* Offline logic test. No browser, no npm packages. */
const fs=require('fs'), vm=require('vm'), assert=require('node:assert/strict');
const page=fs.readFileSync(__dirname+'/IDDCD-1.1-D.html','utf-8');
const parts=[...page.matchAll(/<script[^>]*>([\s\S]*?)<\/script>/g)];
assert.equal(parts.length,2);
const map={};
for(const m of page.matchAll(/\bid="([^"]+)"/g)){
  assert(!map[m[1]]);
  map[m[1]]={style:{},handlers:{},addEventListener(evt,f){this.handlers[evt]=f}};
}
for(const a of page.matchAll(/href="#([^"]+)"/g))assert(map[a[1]]);
map.data.textContent=parts[0][1];
for(const [id,v] of Object.entries({group:'B',model:'history_plus',round:'8',weight:'0.12'}))map[id].value=v;
const context=vm.createContext({document:{getElementById:id=>map[id]}});
vm.runInContext(parts[1][1],context);
const source=JSON.parse(map.data.textContent);
let num=0;
for(const row of source){
 if(row.model==='base')continue;
 map.model.value=row.model;map.round.value=row.t;map.group.value=row.group;
 let prev=-1;
 for(let j=0;j<=24;j++){
    map.weight.value=String(j/100);
    const p=map.weight.handlers.input();
    assert(p>=prev && p<=1);
    if(j===12){assert(Math.abs(p-Number(row.p))<1e-12);assert.equal(Number(p>row.draw),+row.speak)}
    prev=p;num++;
 }
}
map.reset.handlers.click();assert.match(map.action.textContent,/52.38%　发言/);
map.zero.handlers.click();assert.match(map.action.textContent,/28.56%　沉默/);
console.log(num+' numerical checks, recorded choices, internal anchors and both buttons passed.');
