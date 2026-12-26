'use strict';
const {test}=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs'),path=require('node:path'),os=require('node:os');
const {execFileSync}=require('node:child_process');

test('独立文件可直接启动，且模块化版本与独立文件能交换快照',()=>{
  const dir=fs.mkdtempSync(path.join(os.tmpdir(),'iddcd-'));
  try{
    const target=path.join(dir,'standalone.cjs');
    execFileSync(process.execPath,[path.join(__dirname,'../tools/bundle.cjs'),target]);
    const main=require('..'),standalone=require(target);
    assert.deepEqual(Object.keys(main),Object.keys(standalone));
    const demo=execFileSync(process.execPath,[target],{cwd:dir,encoding:'utf8'});
    const paired=execFileSync(process.execPath,[path.join(__dirname,'../examples/weight.cjs')],{encoding:'utf8'});
    assert.equal(demo,paired);
    assert.match(demo,/第 15 次后换组/);
    assert.match(demo,/输入 7 得到 56/);
    const {prepare,build,tryTask}=require('../examples/organization.cjs');
    const source=prepare(build());
    const targetAgent=standalone.Core.resume(source.snapshot());
    const score=x=>16*x+30;
    assert.deepEqual(tryTask(source,0,'f',score),tryTask(targetAgent,0,'f',score));
    assert.deepEqual(source.snapshot(),main.Core.resume(targetAgent.snapshot()).snapshot());
    const a=new main.Core({edges:[{id:'food',auto:.3}]});
    a.feedback(a.step().action.token,1);
    const b=standalone.Core.resume(a.snapshot());
    for(let i=0;i<12;i++){
      const f=a.step();
      assert.deepEqual(b.step(),f);
      if(f.action?.token){a.feedback(f.action.token,i%2);b.feedback(f.action.token,i%2);}
    }
    assert.deepEqual(b.snapshot(),a.snapshot());
  }finally{fs.rmSync(dir,{recursive:true,force:true});}
});

test('离线结果页自带两个研究的全部条件和各条轨迹，可重复构建',()=>{
  const dir=fs.mkdtempSync(path.join(os.tmpdir(),'iddcd-reader-'));
  try{
    const target=path.join(dir,'report.html');
    const run=()=>{
      execFileSync(process.execPath,[path.join(__dirname,'../tools/report.cjs'),target],{cwd:dir});
      return fs.readFileSync(target,'utf8');
    };
    const html=run();
    assert.equal(html,run());
    assert.doesNotMatch(html,/<script[^>]+src=|<link\s|fetch\(/i);
    const data=JSON.parse(html.match(/const rows=(.+);\n/)[1]);
    const expected=[...require('../research/weight.json').cells,...require('../research/recheck.json').cells];
    assert.equal(data.length,expected.length);
    data.forEach((c,i)=>{
      assert.deepEqual(c.arms,expected[i].arms);
      assert.deepEqual(c.comparisons,expected[i].comparisons);
      assert.equal(c.tasks.length,c.arms.neutral.bySeed.length);
      assert.deepEqual(c.tasks[0],require('../research/weight.cjs').targets(c.world,c.environment,c.levels));
    });
  }finally{fs.rmSync(dir,{recursive:true,force:true});}
});
