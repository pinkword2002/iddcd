'use strict';
// 独立核对 Alpha 127 JavaScript 内核、Alpha 131 冻结数值与逐帧主体轨迹。
// 仅用 Node 标准库，轨迹由同目录 alpha131.py 生成。无网络。
const fs=require('node:fs'),path=require('node:path'),a=require('node:assert/strict');
const {execFileSync}=require('node:child_process');
const D=require('./kernel127.cjs');
const data=JSON.parse(fs.readFileSync(path.join(__dirname,'results.json'),'utf8'));
const cfg=D.settings({kind:'mixed',rho:.72,spread:.14,rise:.8,cap:3,cost:0});
const eq=(x,y,t=2e-10)=>a.ok(Math.abs(x-y)<t,String(x)+' ≠ '+String(y));
const tags=['now','late4','third4'];
function level(seq,setting=cfg){
 let x=D.initial(setting);
 for(const g of seq)x=D.advance(x,g,setting).state;
 return x.reduce((i,j)=>i+j,0);
}
const h=.75,q=.66,zero=n=>Array(n).fill(0);
let check=0;
for(const [j,end] of [[q],[q,...zero(4)],[h,0,h,...zero(4)]].entries()){
 const first=[h,0,0,h,0,0,h,0,0,...end],last=[...zero(6),h,h,h,...end];
 a.deepEqual([first,last],data.theory.sequences[tags[j]]);
 const x=level(first),y=level(last),diff=x-y;
 eq(diff,data.theory.delta_drive[j]);
 eq(diff*.36,data.theory.allocation[j]);
 eq(diff*.36,data.theory.direct_curve.allocation_contrasts[j]);
 eq(diff*3,data.theory.logit_gain3[j]);
 const observable=data.engine_readout[tags[j]];
 eq(x,observable.spaced.drive);eq(y,observable.packed.drive);
 a.equal(observable.delta_action,0);
 const calc=(rate)=>level(first,{...cfg,rho:rate,spread:0})-level(last,{...cfg,rho:rate,spread:0});
 eq(calc(.72),data.theory.competitors.common[j]);
 eq((calc(.58)+calc(.86))/2,data.theory.competitors.population[j]);
 check++;
}
for(const [i,[c,tail]] of [[.70,[]],[.70,zero(3)],[h,[0,h,...zero(3)]]].entries()){
 eq(level([h,0,0,0,c,...tail])-level([0,0,0,h,c,...tail]),data.theory.legacy[i]);
}
let tested=0,hits=0;
for(const f of [50,54,58,62,66])for(const s of [78,82,86,90,94])
 for(const w of [.35,.50,.65])for(const r of [.8,.84,.88,.92,.96]){
 const local={...cfg,rho:(f+s)/200,spread:(s-f)/200};
 const read=seq=>{
  let z=D.initial(local);
  for(const x of seq)z=D.advance(z,x,local,w).state;
  return z[0]+z[1];
 };
 const valid=tags.every((key,j)=>{
  const [u,v]=data.theory.sequences[key].map(seq=>read(seq.map(x=>x===q?h*r:x)));
  return (u-v)*[-1,1,1][j]>1e-10;
 });
 tested++;hits+=Number(valid);
}
a.equal(tested,data.theory.grid.total);a.equal(hits,data.theory.grid.compatible);
function run(...args){
 return execFileSync(process.env.PYTHON||'python3',['-B','-S',path.join(__dirname,'alpha131.py'),...args],{encoding:'utf8'});
}
let frames=0;
for(const mode of ['full','no_memory','anticipate','manual'])for(const scenario of ['changed','stress','pulsed']){
 const lines=run('agent','--mode',mode,'--scenario',scenario,'--steps','512','--trace')
      .trim().split('\n').map(x=>JSON.parse(x));
 const end=lines.pop().summary;
 let total=0,serial=0,open=0,cost=0,reserved=0,credits=8,active=null;
 const pending=new Set(),paths={I1:0,I2:0,I3:0,O1:0,O2:0,O3:0};
 for(const [t,row] of lines.entries()){
  a.equal(row.t,t);
  credits+=Math.min(1,8-credits-reserved);
  total+=row.deficit;
  for(const e of row.events){
   a.ok(pending.delete(e.ticket));
   paths[e.route]++;
   a.ok(e.used>=0 && e.used<=.72);
   a.ok(e.outcome>=0||e.used===0);
  }
  if(row.motor){
   const {ticket,part,key}=row.motor;
   a.ok(key>=0&&key<=2&&row.goal>=0&&row.goal<5);
   paths[row.route]++;
   if(part===0){
    a.ok(active===null && ticket===++serial && credits>=4);
    active=ticket;credits-=4;reserved=2;
   }else{
    a.equal(active,ticket);
    a.ok(!pending.has(ticket));
    pending.add(ticket);active=null;reserved=0;
   }
   cost+=2;
  }else a.equal(active,null);
  a.equal(row.pending,pending.size);
  a.equal(row.reserved,reserved);
  a.equal(row.free,credits);
  a.ok(credits>=0);
  frames++;
 }
 a.equal(end.ledger.spent,cost);
 a.equal(end.ledger.restored+8,cost+credits+reserved);
 a.deepEqual(paths,end.routes_total);
 eq(total/lines.length,end.window.avg_gap);
}
console.log('通过旧内核与逐帧核对', {histories:check,grid:tested,matched:hits,frames});
