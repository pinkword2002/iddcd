'use strict';
// Continuous transfer. The same agent receives a shuffled sequence of 19
// contexts without rollback. Oracle checks are read-only, never used to act.
const assert=require('node:assert/strict');
const {version}=require('..');
const {build,episode}=require('./transfer.cjs');
const {first,novel,runWord}=require('./symbolic.cjs');
const {random}=require('./worlds.cjs');
const probe=[-7,0,3,120,211];
function shuffle(seed){
  const order=novel.slice(),rng=random(seed);
  for(let i=order.length-1;i>0;i--){
    const j=Math.floor(rng()*(i+1));
    [order[i],order[j]]=[order[j],order[i]];
  }
  return order;
}
function supports(state,window,target) {
  // Expand the public catalogue back into A/B strings without calling the core's evaluator.
  const table=new Map([['A','A'],['B','B']]);
  for(const row of state.skills.inventions){
    assert(row.parts.every(k=>table.has(k)));
    table.set(row.skill,row.parts.map(k=>table.get(k)).join(''));
  }
  const entries=Array.from(table.values()).slice(2);
  const basis=['A','B',...(window==='first'?entries.slice(0,4):entries.slice(-4))];
  return basis.some(left=>['',...basis].some(right=>[0,1].every(
    x=>runWord(left+right,x)===runWord(target,x))));
}
function path(k,window,limit){
  const c=build(5001+k,{window});
  const retained=[];
  for(const [i,word] of first.entries()){
    const context='prior'+i;
    assert(episode(c,context,word,{base:10,limit}).ok);
    retained.push([context,word]);
  }
  const order=shuffle(15001+k);
  let pass=0,unavailable=0,timeout=0,attempts=0,missed=0;
  const successes=[];
  for(const [i,word] of order.entries()){
    const context='fresh'+i;
    const available=supports(c.inspect(),window,word);
    const r=episode(c,context,word,{limit});
    attempts+=r.attempts;
    missed+=r.round-r.attempts;
    assert(!r.accepted||r.ok);
    if(r.ok) {
      assert(available);
      pass++;
      retained.push([context,word]);
    } else if(!available)unavailable++;
    else timeout++;
    successes.push(Number(r.ok));
  }
  const check=retained.filter(([name,word])=>probe.every(
    x=>c.predict('response',name,x)===runWord(word,x))).length;
  assert.equal(check,retained.length);
  if(limit===43){assert.equal(timeout,0);assert.equal(missed,0);}
  return {pass,unavailable,timeout,attempts,missed,retained:check,successes,order};
}
// Post hoc boundary test with an extension that needs the newly formed structure.
function extension(seeds,window){
  const pass={bridge:0,final:0,retained:0};
  for(let k=0;k<seeds;k++){
    const c=build(5001+k,{window});
    for(const [i,word] of first.entries())assert(episode(c,'prior'+i,word,{base:10,limit:43}).ok);
    pass.bridge+=Number(episode(c,'bridge','ABAB',{limit:43}).ok);
    const possible=supports(c.inspect(),window,'ABABABAB');
    const r=episode(c,'future','ABABABAB',{limit:43});
    assert.equal(r.ok,possible);
    pass.final+=Number(r.ok);
    pass.retained+=Number(probe.every(x=>c.predict('response','bridge',x)===runWord('ABAB',x)));
  }
  return pass;
}
function report(seeds=32){
  const rows={};
  for(const limit of [26,43])for(const window of ['recent','first']){
    const trials=Array.from({length:seeds},(_,k)=>path(k,window,limit));
    const sum=f=>trials.reduce((n,r)=>n+f(r),0);
    const pass=trials.map(r=>r.pass);
    rows[window+limit]={n:seeds*19,pass:sum(r=>r.pass),unavailable:sum(r=>r.unavailable),
      timeout:sum(r=>r.timeout),missed:sum(r=>r.missed),attempts:sum(r=>r.attempts),
      retained:sum(r=>r.retained),mean:sum(r=>r.pass)/seeds,
      min:Math.min(...pass),max:Math.max(...pass),perSubject:pass,
      perPosition:novel.map((_,i)=>sum(r=>r.successes[i])),example:trials[0]};
  }
  return {version,seeds,agentStart:5001,shuffleStart:15001,rows,
    extension:{recent:extension(seeds,'recent'),first:extension(seeds,'first')}};
}
module.exports={report};
if(require.main===module)console.log(JSON.stringify(report(),null,2));
