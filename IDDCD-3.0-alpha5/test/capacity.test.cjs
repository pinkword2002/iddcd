'use strict';
const {test}=require('node:test');
const assert=require('node:assert/strict');
const {Core}=require('..');

// Independent fixtures. No study seeds, saved trajectories or internal catalogues.
const edge='r', id=n=>'@auto/'+n;
const copy=x=>JSON.parse(JSON.stringify(x));
const run=(word,x)=>[...word].reduce((y,k)=>k==='A'?y+1:y*2,x);
const prefix=['AA','AB','BA','BB','AAAA','ABAB','BBBB'];
const ask=(c,context='k')=>c.quote(edge,context);
function offer(c,x,context='k'){
  const q=ask(c,context);
  const f=c.schedule(c.nextTime,{type:'cue',edge,context,x}).step();
  assert.deepEqual(f.charges,[q]);
  assert.deepEqual(f.action.trial.view,q.view);
  return f.action;
}
function miss(c,x){
  const a=offer(c,x);
  c.feedback(a.token,0);
  c.step();
  return a.trial;
}
function teach(c,word){
  const context='prior'+c.inspect().skills.inventions.length;
  for(let x=100;x<280;x++){
    const a=offer(c,x,context);
    c.feedback(a.token,Number(a.value===run(word,x)));
    const receipt=c.step();
    if(c.predict(edge,context,7)!==null){
      assert.equal(c.predict(edge,context,7),run(word,7));
      return receipt.adaptations;
    }
  }
  assert.fail('unconfirmed '+word);
}
function make(discovery,words=[]){
  const c=new Core({needs:[{d:1,l:0,tonic:0,sensitivity:0,dose:0}],
    edges:[{id:edge,discover:true,threshold:.01}],
    discovery:{budget:180,slots:2,timing:'budget',window:'rotate',...discovery}});
  c.step();
  for(const word of words)teach(c,word);
  assert.equal(c.inspect().skills.inventions.length,words.length);
  return c;
}
// Count distinct affine functions on two probes, independently of search order.
function size(words){
  const basis=['A','B',...words], seen=new Set();
  for(const x of basis)for(const y of ['',...basis])
    seen.add([run(x+y,0),run(x+y,1)].join('/'));
  return seen.size;
}

test('容量 | 缺省为四项和学习权重，零权重也须满足配置约束',()=>{
  const defaults=new Core().snapshot().config.discovery;
  assert.deepEqual([defaults.slots,defaults.timingWeight],[4,null]);
  for(const slots of [1,7,2.5,NaN,'4',null])assert.throws(()=>make({slots}),RangeError);
  for(const timingWeight of [-.01,1.01,NaN,Infinity,true,'0'])
    assert.throws(()=>make({timingWeight}),RangeError);
  for(const timingWeight of [0,1]){
    for(const timing of ['fixed','exhaust'])assert.throws(()=>make({timing,timingWeight}),RangeError);
    assert.throws(()=>make({timingWeight,failureGain:.1}),RangeError);
  }
});

test('容量 | 目录超过容量才换组，逐组排尽与独立函数计数相符',()=>{
  for(const slots of [2,3,4,5,6]){
    const words=prefix.slice(0,slots), c=make({slots,timing:'exhaust'},words);
    const n=size(words);
    const ids=words.map((_,i)=>id(i+1));
    assert.deepEqual(ask(c).view.ids,ids);
    for(let i=0;i<n;i++)assert.equal(miss(c,i).view.side,'first');
    assert.equal(ask(c).reason,'depleted');
    assert.deepEqual(c.inspect().accounts.at(-1).exhausted,[]);
    assert.deepEqual(teach(c,prefix[slots]),[]);
    assert.equal(ask(c).reason,'depleted'); // Earlier search keeps its original prefix.
    for(let i=0;i<n;i++){
      const a=offer(c,i,'fresh');
      assert.deepEqual(a.trial.view.ids,ids);
      c.feedback(a.token,0);
      const f=c.step();
      assert.equal(f.exhaustions.length,Number(i===n-1));
    }
    const q=ask(c,'fresh');
    assert.deepEqual([q.reason,q.fee,q.view.ids],['exhaust',2,ids.slice(1).concat(id(slots+1))]);
    assert.deepEqual(Core.resume(copy(c.snapshot())).snapshot(),c.snapshot());
  }
});

test('容量 | 固定周期按容量截取，目录中段按引用或种子检索',()=>{
  const words=['AA','AB','BA','BB','BABA'];
  const fixed=make({timing:'fixed',span:2},words);
  assert.deepEqual(miss(fixed,10).view.ids,[id(1),id(2)]);
  assert.deepEqual(miss(fixed,11).view.ids,[id(1),id(2)]);
  assert.deepEqual(ask(fixed).view.ids,[id(4),id(5)]);
  // BABA uses BA twice, giving entry 3 priority over the newer entry 4.
  for(const [catalogue,seed,expected] of [
    ['tail',1,[4,5]],['linked',1,[3,5]],['uniform',1,[3,5]],['uniform',10000,[3,4]]
  ]){
    const c=make({timing:'exhaust',window:'reverse',catalogue,seed},words);
    assert.deepEqual(ask(c).view.ids,expected.map(id));
    assert.deepEqual(ask(Core.resume(copy(c.snapshot()))),ask(c));
  }
});

test('时机 | 未付费的另一组有不同数量的函数，换组前的行动和报价仍相同',()=>{
  const opts={budget:24,timingWeight:1};
  const a=make(opts,['AA','AB','BA']), b=make(opts,['AA','AB','BB']);
  assert.deepEqual([size(['AB','BA']),size(['AB','BB'])],[14,16]);
  for(let i=0;i<6;i++){
    assert.deepEqual(ask(a),ask(b));
    assert.deepEqual(miss(a,20+i),miss(b,20+i));
  }
  assert.deepEqual(ask(a),ask(b));
  assert.equal(ask(a).reason,'reserve');
  for(const c of [a,b]){
    const saved=c.snapshot();
    assert.equal(ask(c).stats.total,14);
    assert.equal(c.preview(edge,'k').side,'recent');
    assert.deepEqual(c.snapshot(),saved);
    miss(c,26);
  }
  assert.deepEqual([ask(a).stats.total,ask(b).stats.total],[14,16]);
});

test('时机 | 相同六次失败后首次分流，换组前后对侧权重互补',()=>{
  const [stay,swap]=[0,1].map(timingWeight=>make({budget:24,timingWeight},prefix.slice(0,3)));
  assert.deepEqual(ask(stay),ask(swap));
  // 14 functions, 24 units. D = 2*14 - (24-1-2-1) = 8 throughout.
  for(let i=0;i<6;i++){
    assert.equal(ask(swap).view.side,'first');
    assert.deepEqual(miss(stay,i),miss(swap,i));
  }
  assert.deepEqual(stay.inspect(),swap.inspect());
  for(const [c,expected] of [[stay,[0,'first',1]],[swap,[1,'recent',3]]]){
    const q=ask(c);
    assert.deepEqual([q.stats.left,q.stats.deficit],[8,8]);
    assert.deepEqual([q.stats.other,q.view.side,q.charge],expected);
  }
  miss(swap,6);
  assert.equal(ask(swap).stats.other,0);
});

test('时机 | 冻结偏好不改变确认学习及自适应起点，共有构件不能单独记功',()=>{
  const shared=make({},prefix.slice(0,3));
  assert.deepEqual(teach(shared,'ABB'),[]); // Both sides contain AB.
  const rows=[null,0,.25,1].map(timingWeight=>{
    const c=make({window:'adaptive',timingWeight},prefix.slice(0,3));
    const updates=teach(c,'BABA');
    assert.deepEqual(updates.map(x=>x.signal),[1]);
    const {side,origin:o}=ask(c).view;
    assert.equal(side,'recent');
    miss(c,15);
    const learned=(1-o.mix)*o.slow+o.mix*o.fast;
    assert.ok(learned>.5);
    assert.equal(ask(c).stats.other,1-(timingWeight??learned));
    return {updates,organization:c.inspect().organization};
  });
  for(const row of rows)assert.deepEqual(row,rows[0]);
});

test('容量 | 非默认容量与偏好跨延迟回执重放，快照拒绝超额构件',()=>{
  const c=make({slots:3,timingWeight:.25},prefix.slice(0,4));
  const a=offer(c,12);
  c.feedback(a.token,0,2);
  const s=copy(c.snapshot()), b=Core.resume(s);
  assert.deepEqual(b.snapshot(),s);
  for(const edit of [x=>x.state.accounts.at(-1).view.ids.push(id(4)),
    x=>x.state.queue[0].event.trial.view.ids.push(id(4)),
    x=>x.config.discovery.slots=4,x=>x.config.discovery.timingWeight=2]){
    const bad=copy(s);
    edit(bad);
    assert.throws(()=>Core.resume(bad));
  }
  for(let i=0;i<2;i++)assert.deepEqual(c.step(),b.step());
  assert.deepEqual(ask(c),ask(b));
  assert.equal(ask(b).stats.other,.25);
  assert.deepEqual(miss(c,13),miss(b,13));
  assert.deepEqual(c.snapshot(),b.snapshot());
});
