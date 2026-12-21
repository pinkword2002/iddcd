'use strict';
const {DynamicLoop}=require('../src/agent');
const assert=require('node:assert/strict');
const sim=new DynamicLoop({seed:310034,scene:'swap',drive:{kind:'mixed'}});
sim.run(50000);
const copy=DynamicLoop.resume(JSON.parse(JSON.stringify(sim.snapshot())));
for(let j=0;j<50000;j++){
  const x=sim.tick();
  assert.deepEqual(x,copy.tick());
  assert(Number.isFinite(x.feedback.pressure.next.z));
}
assert.deepEqual(copy.snapshot(),sim.snapshot());
console.log('100000 steps, exact agreement on 50000 resumed events and final state.');
