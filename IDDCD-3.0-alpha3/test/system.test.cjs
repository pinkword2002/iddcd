'use strict';
const test=require('node:test');
const assert=require('node:assert/strict');
const {Core,executeSkill,sequenceName}=require('..');
const {session}=require('../examples/demo.cjs');
const {simulate,baseline,random}=require('../research/worlds.cjs');
const near=(x,y)=>assert.ok(Math.abs(x-y)<1e-10,x+' vs '+y);
const json=x=>JSON.parse(JSON.stringify(x));
const frozen={d:1,a:1,l:0,tonic:0,sensitivity:0};
const belief=(id,judgment='possible')=>({type:'appraisal',id,need:0,context:'same',
  target:'future',source:id,deadline:100,judgment,confidence:.8,doubt:true,phase:'final'});

test('第10节失败期数值与已知边界，非行动没有伪反馈',()=>{
  const c=new Core(baseline());
  for(let i=0;i<120;i++){
    const f=c.step();
    if(f.action)c.feedback(f.action.token,0);
    if(i>22)assert.equal(f.action,null);
  }
  const {graph,d,m,p}=c.inspect();
  assert.equal(d[0],1);assert.equal(m,1);
  for(const e of graph.edges) {assert.equal(e.n,7);near(e.w,.06007609651448056);}
  near(p.z,36.33215714285714);
  assert.equal(simulate(baseline({retry:'timed'}),131,'blocked').A,35);
  assert.equal(simulate(baseline({retry:'constant'}),132,'blocked').A,79);
});
test('无手工教学事件时由实际执行形成组合，能力测试与评分不回写',()=>{
  const {before,after,frames,state}=session();
  assert.deepEqual([before.matched,after.matched],[0,4]);
  assert.equal(after.best,sequenceName('A','B'));
  assert.ok(frames.slice(0,8).every(e=>e.m===0&&e.action===null));
  assert.deepEqual(frames.flatMap(e=>e.proposals.map(p=>[p.x,p.y])),[[1,4],[3,8]]);
  assert.equal(frames[10].action.value,18);
  assert.equal(frames[11].next.d[0],.52);
  assert.equal(state.graph.edges[0].n,1);
  for(const options of [{install:false},{topK:0},{compose:false}]) {
    const ablated=session(options);
    assert.equal(ablated.after.capable,false);
    assert.ok(ablated.frames.every(e=>e.action===null));
  }
});
test('动力留存与即时关闭，自动活动和目标条件分开',()=>{
  for(const kind of ['instant','common','twin','mixed','stock']) {
    const c=new Core({drive:{kind},needs:[frozen]});
    c.schedule(0,{type:'signal',need:0,a:0});
    const a=c.step(), b=c.step();
    assert.deepEqual(a.generated,[1]);assert.deepEqual(b.generated,[0]);
    near(a.next.m,1);near(b.next.m,kind==='instant'?0:.75);
    assert.equal(b.next.d[0],1);
  }
});
test('独立时钟以到期时刻跳转；无额外扣费或衰减',()=>{
  const c=new Core({needs:[frozen],clocks:{life:11,need:7,drive:5,pressure:11,emotion:3,read:7},
    mind:{decay:.5},body:{control:.1,reserve:.2,fatigue:.25}});
  c.schedule(0,belief('p')).schedule(2,{type:'signal',need:0,a:0});
  const frames=Array.from({length:8},()=>c.step());
  assert.deepEqual(frames.map(e=>e.t),[0,2,3,5,6,7,9,10]);
  near(frames[0].ledger.used,.21);
  near(frames[1].ledger.control,0);near(frames[0].next.B,frames[4].next.B);
  near(c.inspect().mind.hope[0],.125);
  assert.deepEqual(frames[1].generated,null);assert.equal(frames[3].generated[0],0);
  assert.equal(frames[5].visible[0].id,'p');
});
test('外部反馈可延迟和倒序，同刻两条证据各记一次，慢需要时钟只清算一次',()=>{
  const c=new Core({needs:[{...frozen,dose:.3}],clocks:{need:5},edges:[{id:'A'}]});
  for(let i=0;i<=10;i++){
    const f=c.step();
    if(i===4){
      assert.deepEqual(f.feedback.map(e=>e.at),[1,2]);
      assert.equal(f.next.d[0],1);
      const e=c.inspect().graph.edges[0];
      assert.deepEqual([e.n,e.s,e.w],[2,1,.5]);
    }
    if(i===5||i===10)near(f.next.d[0],.7);
    if(f.action)c.feedback(f.action.token,i===1?1:i===2?0:null,i<3?4-i:1);
  }
  assert.equal(c.inspect().missing,8);
});
test('缺失不强制激活，低阻未越阈，压抑存在、Z生成与释放分开',()=>{
  const needs=[{...frozen,block:.85},{...frozen,block:.85},{...frozen,block:.3},{...frozen,block:1,a:0}];
  const c=new Core({needs,pressure:{gate:.10,delay:2}});
  c.schedule(2,{type:'release',run:.006,goal:.004,overlap:.002});
  const [a,b,d]=[c.step(),c.step(),c.step()];
  near(a.next.p[0],.06);near(a.next.p[1],.06);
  near(a.next.p[2],0);near(a.next.p[3],0);
  near(a.pressure.born,0);near(b.pressure.born,.014);
  near(d.pressure.released,.008);near(d.next.z,.014+.026-.008);
  near(d.next.p[0],.18);
  assert.throws(()=>c.schedule(5,{type:'release',run:.1,overlap:.05}));
});
test('同需要双来源评价的资源后果可对照，信息访问与情绪强度独立',()=>{
  for(const [load,allowed] of [['sum',false],['net',true],['max',true]]){
    const c=new Core({needs:[{...frozen,d:.8}],mind:{auto:.5,emotionCost:.4,load,topK:0},
      edges:[{id:'act',auto:.28,need:null,threshold:.24}],policy:'joint'});
    c.schedule(0,belief('one')).schedule(0,belief('two','impossible'));
    const f=c.step();assert.equal(f.births.length,2);
    near(c.inspect().mind.despair[0],.8);near(c.inspect().mind.hope[0],.8);
    const g=c.step();
    assert.equal(!!g.action,allowed);assert.deepEqual(g.visible,[]);
    if(load==='sum')near(g.channels[0].allocation,.28/1.42);
  }
});
test('迟到的依赖任务能读取已编译结果，失败上游不导致永久重试',()=>{
  const c=new Core();
  c.schedule(0,{type:'compute',job:'p',skill:'A',x:3});
  c.schedule(3,{type:'compute',job:'q',after:'p',skill:'B'});
  c.schedule(4,{type:'compute',job:'bad',skill:'unknown'});
  c.schedule(4,{type:'compute',job:'wait',skill:'B',after:'bad'});
  c.step();c.step();c.step();
  assert.equal(c.step().results[0].y,8);
  assert.deepEqual(c.step().failed,['bad']);
  assert.deepEqual(c.step().failed,['wait']);
  assert.equal(c.inspect().jobs.length,0);
});
test('预算约束、阻止信息提前访问、损坏恢复被拒绝',()=>{
  const c=new Core({edges:[{id:'A',auto:.4}]});
  c.schedule(9,{type:'compute',job:'later',skill:'A',x:2});
  const f=c.step();
  assert.throws(()=>c.step());
  assert.throws(()=>c.feedback(f.action.token,1,0));
  const open=Core.resume(json(c.snapshot()));
  open.feedback(f.action.token,1,4);
  c.feedback(f.action.token,1,4);
  assert.deepEqual(open.snapshot(),c.snapshot());
  assert.equal(c.inspect().queue,undefined);
  for(const corrupt of [
    s=>s.extra=true,s=>s.d[0]=-1,s=>s.clocks.drive=5,s=>s.m=99,
    s=>s.queue[0].event.id='unknown',s=>s.queue.pop(),s=>s.graph.edges[0].s=1,
    s=>s.mind.visible.push({type:'result',id:'later',skill:'A',x:2,y:3})
  ]){
    const copy=c.snapshot();
    corrupt(copy.state);assert.throws(()=>Core.resume(copy));
  }
  f.d[0]=.001;f.action.id='corrupt';
  assert.notEqual(c.inspect().d[0],.001);assert.equal(c.step().action.id,'A');
  assert.throws(()=>new Core({edges:[{id:'X',hiddenProbability:.9}]}));
  assert.throws(()=>c.schedule(1,{type:'signal',need:0,a:1}));
});
test('并发交付、内部学习和资源竞争下逐批 JSON 断点恢复一致',()=>{
  let c=new Core({compose:true,learning:'meta',needs:[{d:1},{d:.3}],drive:{kind:'mixed'},
    edges:[{id:'A',need:0,period:2},{id:'B',need:1,period:3}],clocks:{read:3,need:2,drive:3},
    body:{capacity:.97,reserve:.03,control:.04,fatigue:.02,regen:.02}});
  c.schedule(0,{type:'compute',job:'p',skill:'A',x:3,threshold:.05});
  c.schedule(0,{type:'compute',job:'q',skill:'B',after:'p',threshold:.05});
  c.schedule(8,belief('opener'));
  const rng=random(700);
  for(let i=0;i<256;i++){
    const clone=Core.resume(json(c.snapshot()));
    const f=c.step();assert.deepEqual(clone.step(),f);
    const {used,control,reserved,free,capacity}=f.ledger;
    near(used+control+reserved+free,capacity);
    if(f.action?.token){
      const y=Number(rng()>.6),lag=1+Math.floor(rng()*7);
      for(const k of [clone,c])k.feedback(f.action.token,y,lag);
    }
    assert.deepEqual(c.snapshot(),clone.snapshot());
  }
  assert.ok(c.inspect().attempts>20);
  assert.equal(executeSkill(c.inspect().skills,sequenceName('A','B'),2),6);
});
