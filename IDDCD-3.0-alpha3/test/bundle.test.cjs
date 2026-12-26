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
    assert.match(demo,/初始检索顺序 早期组 早期组/);
    assert.match(demo,/早期组 → 近期组/);
    assert.match(demo,/下个新情境各自优先检索 近期组 早期组/);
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
