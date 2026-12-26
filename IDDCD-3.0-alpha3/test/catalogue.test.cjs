'use strict';
const {test} = require('node:test');
const assert = require('node:assert/strict');
const {createSkills, validateSkills, learnSkills, removeSkill, makeEvaluator,
       installProgram, executeSkill, assess} = require('../src/skills.cjs');

test('单点碰巧正确不合并，同一仿射映射的多条实现只写入一次', () => {
  const original = createSkills();
  const evalBefore = makeEvaluator(original);
  const parts = ['A', 'B'];
  const ab = installProgram(original, parts);
  parts.reverse();
  assert.deepEqual(original, createSkills());
  assert.deepEqual(ab.skills.inventions, [{skill: '@auto/1', parts: ['A','B'], born: 1}]);
  assert.equal(evalBefore(['A','B'], 1), 4);
  assert.equal(evalBefore(['B','B'], 1), 4);
  assert.equal(evalBefore([ab.skill], 1), null);
  const bb = installProgram(ab.skills, ['B','B']);
  assert.equal(bb.added, true);
  assert.notEqual(bb.skill, ab.skill);
  for (const word of [[ab.skill], ['A','B'], ['B','A','A']]) {
    const same = installProgram(bb.skills, word);
    assert.equal(same.skill, ab.skill);
    assert.equal(same.added, false);
    assert.deepEqual(same.skills, bb.skills);
  }
  for (const id of ['A','B']) {
    assert.deepEqual(installProgram(original,[id]), {skill:id,skills:original,added:false});
  }
});

test('可从自主结构构建新功能，单次调用与组合调用在保留输入上一致', () => {
  const first = installProgram(createSkills(), ['A','B']);
  const second = installProgram(first.skills, [first.skill,first.skill]);
  assert.equal(second.skill, '@auto/2');
  const s = JSON.parse(JSON.stringify(second.skills));
  const calc = makeEvaluator(s);
  const cases = [-9,0,3,99].map(x=>({x,y:4*x+6}));
  assert.equal(assess(first.skills, cases).capable, false);
  assert.deepEqual(assess(s, cases), {capable:true,matched:4,total:4,best:second.skill});
  for (const {x,y} of cases) {
    assert.equal(calc([first.skill, first.skill], x), y);
    assert.equal(calc(['A','B','A','B'], x), y);
    assert.equal(executeSkill(s, second.skill, x), y);
  }
  assert.equal(installProgram(s, ['A','B','A','B']).added, false);
});

test('教学通道与自主技能空间隔离，显式教学不能伪造或删除自主结构', () => {
  const a = installProgram(createSkills(), ['A','B']);
  const demo = [0,3].map(x=>({skill:'C',x,y:4*x+6}));
  const s = learnSkills(a.skills, demo);
  assert.deepEqual(s.lessons[0].candidates, []);
  assert.equal(executeSkill(s, 'C', 1), null);
  const t = learnSkills(s, [{skill:'D',x:3,y:8}]);
  assert.equal(executeSkill(t, 'D', 1), 4);
  assert.equal(makeEvaluator(t)(['D'], 1), null);
  assert.throws(()=>installProgram(t,['D','D']));
  assert.throws(()=>learnSkills(t,[{skill:'@auto/1',x:1,y:2}]));
  assert.throws(()=>removeSkill(t, a.skill));
  assert.deepEqual(t.inventions, a.skills.inventions);
});

test('目录拒绝前向引用、重复语义、缺失版本与伪造的依赖', () => {
  const a = installProgram(createSkills(), ['A','B']);
  const b = installProgram(a.skills, [a.skill,'B']);
  for (const mutate of [
    s=>s.inventions[0].skill='@auto/2',
    s=>s.inventions[0].parts[0]='@auto/2',
    s=>s.inventions[1].parts[0]='@auto/2',
    s=>s.inventions[1].parts=['A','B'],
    s=>s.inventions[1].parts=['B','A','A'],
    s=>s.inventions[1].parts=['A'],
    s=>s.inventions[1].parts=['A','I'],
    s=>s.inventions[1].parts=['A','B','A','A','B'],
    s=>s.inventions[1].born=1,
    s=>delete s.inventions[1].born,
    s=>s.inventions[1].answer=42,
    s=>delete s.inventions
  ]) {
    const clone=structuredClone(b.skills);
    mutate(clone);
    assert.throws(()=>validateSkills(clone));
  }
  assert.equal(validateSkills(b.skills),true);
});

test('输入、输出、系数与版本计数越界时不给出假结果', () => {
  let skills=createSkills(), name='B';
  for (let i=0;i<5;i++) {
    const installed=installProgram(skills,[name,name]);
    name=installed.skill;
    skills=installed.skills;
  }
  const fn=makeEvaluator(skills);
  assert.equal(fn([name],1),2**32);
  assert.equal(fn([name],2**21),null);
  assert.equal(fn(['A'],Number.MAX_SAFE_INTEGER),null);
  assert.equal(fn(['A'],.5),null);
  for (const word of [[],['I'], [name,name], ['A','B','B','B','B'], new Array(2), 'AB']) {
    assert.equal(fn(word,0), null);
    assert.throws(()=>installProgram(skills,word));
  }
  assert.throws(()=>installProgram({...skills,version:Number.MAX_SAFE_INTEGER},['A','B']));
});

test('枚举所有 1 至 4 步的基础程序，独立核验映射去重和测试阶段执行', () => {
  let s=createSkills();
  const seen=new Map();
  for(let n=1;n<=4;n++) for(let mask=0;mask<2**n;mask++){
    const seq=Array.from({length:n},(_,i)=>mask&(1<<i)?'A':'B');
    const direct=x=>seq.reduce((v,id)=>id==='A'?v+1:2*v,x);
    const key=[direct(0),direct(1)].join(',');
    const run=makeEvaluator(s);
    const out=installProgram(s,seq);
    assert.equal(out.added,n>1&&!seen.has(key));
    if(seen.has(key)) assert.equal(out.skill,seen.get(key));
    seen.set(key,out.skill);
    s=out.skills;
    for(const x of [-42,0,1,13]){
      assert.equal(run(seq,x),direct(x));
      assert.equal(executeSkill(s,out.skill,x),direct(x));
    }
  }
  assert.equal(s.inventions.length,seen.size-2);
});
