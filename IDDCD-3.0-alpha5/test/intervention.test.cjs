'use strict';
const {test}=require('node:test');
const assert=require('node:assert/strict');
const {prepare,demo}=require('../examples/weight.cjs');
const {intervene}=require('../research/weight.cjs');
const {Core}=require('..');
const {classify}=require('../research/coverage.cjs');

test('重放 | 只改变时机权重，源主体及旧账户完全不动；不能在带未决反馈的批次上干预',()=>{
  const c=prepare(),original=c.snapshot();
  const branch=intervene(c);
  const frozen=intervene(branch,null);
  assert.deepEqual(frozen.snapshot(),original);
  const edited=branch.snapshot();
  edited.config.discovery.timingWeight=.5;
  assert.deepEqual(edited,original);
  const a=branch.schedule(branch.nextTime,{type:'cue',edge:'response',context:'K',x:50}).step().action;
  assert.throws(()=>intervene(branch,null));
  branch.feedback(a.token,0,2);
  assert.throws(()=>intervene(branch,null));
  branch.step();branch.step();
  assert.deepEqual(c.snapshot(),original);
  assert.throws(()=>intervene(c,0));
  const old=structuredClone(original);
  old.format='iddcd-3.0-alpha.4';
  assert.throws(()=>Core.resume(old));
});

test('重放 | 多试一个早期候选能帮助一道题，也可能失去另一个机会',()=>{
  const {learned,rows}=demo();
  assert.equal(learned,.46265625);
  assert.deepEqual(rows.map(r=>[r.word,r.switches[0]?.after,r.pass,r.probe,r.spent]),[
    ['BBB',15,false,null,33],['BBB',undefined,true,56,18],
    ['ABA',15,true,17,34],['ABA',16,false,null,33]]);
});

test('重放 | 可达性核对使用实验规定的容量，不能借另一侧的构件',()=>{
  const library=prepare().inspect().skills.inventions;
  const ids=library.map(x=>x.skill);
  assert.throws(()=>classify(library,[ids],'BBB',true,true,5));
  assert.equal(classify(library,[ids],'BBB',true,true,6),'pass');
  assert.throws(()=>classify(library,[ids],'BBB',true,true,7));
  assert.equal(classify(library,[[ids[0]],[ids[3]]],'AABB',false,false,2),'unretrieved');
});
