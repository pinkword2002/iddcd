'use strict';
const test=require('node:test');
const assert=require('node:assert/strict');
const {version}=require('..');
const {classify}=require('../research/coverage.cjs');
const {sequence}=require('../research/scenarios.cjs');
const {path,paired}=require('../research/organization.cjs');
const protocol=require('../research/protocol.json');

test('正式结果覆盖全部比较，逐组样本、费用、试探和保留结果相符',()=>{
  const {cells,quick}=require('../research/organization.json');
  assert.equal(quick,false);
  assert.equal(version,protocol.version);
  assert.equal(cells.length,protocol.worlds.length*protocol.costs.length);
  for(const {world,price,policies,contrasts,sample} of cells){
    assert.deepEqual(Object.keys(policies),protocol.policies);
    const n=protocol.count*(world==='plain'?19:16);
    for(const [key,r] of Object.entries(policies)){
      assert.equal(r.n,n);
      assert.equal(r.attempts+r.missed+n+price*r.switches,r.spent);
      assert(r.spent<=n*protocol.budget);
      assert.equal(r.retained,4*protocol.count+r.pass);
      assert.equal(r.pass,r.base.pass+r.extension.pass);
      assert.equal(r.perSeed.reduce((a,v)=>a+v,0),r.pass);
      assert.equal(r.trainingAttempts,policies.first.trainingAttempts);
      if(key!=='adaptive')assert.deepEqual(contrasts[key],paired(policies.adaptive,r));
      for(const g of [r.base,r.extension])
        assert.equal(g.n,g.pass+g.wrong+g.unavailable+g.unretrieved+g.timeout);
    }
    assert.deepEqual(sample.logs.map(({word,group})=>({word,group})),sequence(protocol.environmentStart,world));
  }
});

test('主要结果的第一条完整轨迹从空白主体重放，不读取已存结果作为输入',()=>{
  const actual=path(0,'mixed','adaptive',2);
  const expected=require('../research/organization.json').cells.find(c=>c.world==='mixed'&&c.price===2);
  assert.deepEqual(actual,expected.sample);
});

test('补充研究使用分离的种子，目录与切换比较在同样预算中计算',()=>{
  const links=require('../research/links.json'), timing=require('../research/timing.json');
  assert(links.subjectStart>=protocol.seedStart+protocol.count);
  assert(links.envStart>=protocol.environmentStart+protocol.count);
  assert(timing.subjectStart>=links.subjectStart+links.count);
  assert(timing.envStart>=links.envStart+links.count);
  for(const study of [links,timing])for(const cell of study.cells){
    for(const row of Object.values(cell.rows)){
      assert(row.spent<=row.n*protocol.budget);
      assert.equal(row.attempts+row.missed+row.n+study.price*row.switches,row.spent);
    }
  }
  for(const c of links.cells)assert.equal(c.rows.tail.middleAccess,0);
});

test('延后测试的反例可把目录中已有但两端均不可见的组合同缺失区分开',()=>{
  const ids=Array.from({length:9},(_,i)=>'@auto/'+(i+1));
  const words=['AA','AB','BA','BB','ABAB','AAA','AABB','BABA','BBBB'];
  const library=words.map((w,i)=>({skill:ids[i],parts:[...w],born:i+1}));
  const windows=[ids.slice(0,4),ids.slice(-4)];
  assert.equal(classify(library,windows,'ABABABAB',false,false),'unretrieved');
  assert.equal(classify(library,[[ids[4]]],'ABABABAB',false,false),'timeout');
});
