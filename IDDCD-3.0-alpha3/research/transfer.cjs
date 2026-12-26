'use strict';
// The environment side knows the hidden transform. It never passes a word,
// correct response, skill identity, hand-picked candidate order or expected gain.
const assert=require('node:assert/strict');
const {Core,version}=require('..');
const {first,novel,runWord,summary}=require('./symbolic.cjs');
const {random}=require('./worlds.cjs');
const tests=[-7,0,3,120,211];
function build(seed,discovery={},overrides={}){
  const c=new Core({needs:[{d:1,l:.06,tonic:.06,sensitivity:0,dose:.20}],
    edges:[{id:'response',discover:true,threshold:.01}],
    discovery:{seed,stepCost:.01,...discovery},...overrides});
  c.step();
  return c;
}
function episode(c,context,hidden,options={}) {
  const {limit=26,base=50,noise=0,rng=()=>1,mode='bit'}=options;
  let calls=0,atoms=0,attempts=0,accepted=false,round=0;
  for(let i=0;i<limit;i++){
    const x=base+i;
    c.schedule(c.nextTime,{type:'cue',edge:'response',context,x});
    const f=c.step();
    round++;
    if(f.action){
      const {value,token,trial}=f.action;
      attempts++;calls+=trial.parts.length;atoms+=trial.atoms;
      const bit=Number(value===runWord(hidden,x));
      c.feedback(token,mode==='missing'?null:bit^Number(rng()<noise));
    }
    c.step(); // receipt and feedback only; no cue
    // Stop on the learner's committed decision even if that decision is wrong.
    if(c.predict('response',context,x)!==null){accepted=true;break;}
  }
  const ok=accepted&&tests.every(x=>c.predict('response',context,x)===runWord(hidden,x));
  return {ok,accepted,attempts,calls,atoms,round};
}
function mean(arr){return Number((arr.reduce((s,x)=>s+x,0)/arr.length).toFixed(4));}
function stats(rows){
  const valid=rows.filter(r=>r.ok), many=arr=>arr.length;
  return {n:rows.length,pass:valid.length,wrong:many(rows.filter(r=>r.accepted&&!r.ok)),
    unresolved:many(rows.filter(r=>!r.accepted)),
    within8:many(valid.filter(r=>r.attempts<=8)),within16:many(valid.filter(r=>r.attempts<=16)),
    atoms24:many(valid.filter(r=>r.atoms<=24)),
    avgAttempts:mean(rows.map(r=>r.attempts)),avgCalls:mean(rows.map(r=>r.calls)),
    avgAtoms:mean(rows.map(r=>r.atoms)),avgSuccessTries:valid.length?mean(valid.map(r=>r.attempts)):null,
    missedCues:rows.reduce((a,r)=>a+r.round-r.attempts,0)};
}
function research(seeds=32) {
  const theory=summary();
  const rows={initial:[],reuseOne:[],freeze:[],withoutReuse:[],all:[],flat:[],allTraining:[]};
  const supported=theory.matrix.map(row=>row.map(()=>0));
  const matched={single:[],flat:[]};
  const balanced=[];
  const pairs={n:0,sameAttempts:0,sameAtoms:0,fewerCalls:0};
  for(let k=0;k<seeds;k++){
    const seed=5001+k;
    const flatStart=build(seed,{depth:4,reuse:false}).snapshot();
    const flat=novel.map(word=>episode(Core.resume(flatStart),'new',word));
    rows.flat.push(...flat);
    for(const [p,w] of first.entries()) {
      const cases=[
        ['reuseOne',build(seed)],['freeze',build(seed,{},{install:false})],
        ['withoutReuse',build(seed,{reuse:false})]
      ];
      for(const [model,c] of cases) {
        const learn=episode(c,'earlier',w,{base:10});
        assert(learn.ok);assert.equal(c.inspect().skills.inventions.length,model==='freeze'?0:1);
        if(model==='reuseOne')rows.initial.push(learn);
        const origin=c.snapshot();
        for(const [j,goal] of novel.entries()){
          const r=episode(Core.resume(origin),'new',goal);
          rows[model].push(r);
          assert.equal(r.attempts,r.round);
          const expected=Boolean(theory.matrix[p][j]&&model==='reuseOne');
          assert.equal(r.ok,expected,JSON.stringify({model,seed,w,goal,r}));
          if(model==='reuseOne'&&theory.matrix[p][j]){
            supported[p][j]+=Number(r.ok);
            matched.single.push(r);matched.flat.push(flat[j]);
          }
        }
      }
    }
    const rich=build(seed);
    const lessons=first.map((w,i)=>episode(rich,'earlier'+i,w,{base:10}));
    assert(lessons.every(r=>r.ok));assert.equal(rich.inspect().skills.inventions.length,4);
    rows.allTraining.push(...lessons);
    const origin=rich.snapshot();
    const acquired=novel.map(word=>episode(Core.resume(origin),'new',word));
    rows.all.push(...acquired);
    assert(acquired.every(r=>r.ok));assert(flat.every(r=>r.ok));
    acquired.forEach((r,j)=>{
      const ref=flat[j];
      pairs.n++;
      pairs.sameAttempts+=Number(r.attempts===ref.attempts);
      pairs.sameAtoms+=Number(r.atoms===ref.atoms);
      pairs.fewerCalls+=Number(r.calls<ref.calls);
    });
    const sum=(arr,key)=>arr.reduce((total,r)=>total+r[key],0);
    balanced.push({prefix:sum(lessons,'attempts'),flat:sum(flat,'attempts'),rich:sum(acquired,'attempts')});
  }
  return {version,seeds,firstSeed:5001,tests,limit:26,first,novel,theory,successes:supported,
    arms:Object.fromEntries(Object.entries(rows).map(([key,v])=>[key,stats(v)])),
    allVersusFlat:pairs,
    pairedReachable:{single:stats(matched.single),flat:stats(matched.flat)},
    meansPerSeed:{training4:mean(balanced.map(b=>b.prefix)),new19:mean(balanced.map(b=>b.rich)),
      totalWithTraining:mean(balanced.map(b=>b.rich+b.prefix)),flat19:mean(balanced.map(b=>b.flat))}};
}
function robustness(count=128) {
  const rows={clean:[],resample:[],missing:[],flip10:[],flip20:[]};
  for(let s=0;s<count;s++) for(const [i,word] of first.entries()){
    for(const k of Object.keys(rows)) {
      const c=build(9001+s,{strategy:k==='resample'?'resample':'eliminate'});
      const r=episode(c,'opaque',word,{base:10,limit:8,mode:k==='missing'?'missing':'bit',
        rng:random(40001+4*s+i),noise:k==='flip10'?.1:k==='flip20'?.2:0});
      rows[k].push(r);
    }
  }
  return {firstSeed:9001,count,limit:8,arms:Object.fromEntries(Object.keys(rows).map(k=>[k,stats(rows[k])]))};
}
module.exports={build,episode,research,robustness};
if(require.main===module) {
  const quick=process.argv.includes('--quick');
  console.log(JSON.stringify({transfer:research(quick?2:32),robustness:robustness(quick?4:128)},null,2));
}
