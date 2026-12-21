/* Adds a pure decision preview, then commits feedback exactly once per environment step. */
(function(root,factory){
  if(typeof module!=='undefined' && module.exports) module.exports=factory(require('./multi'),require('./dynamics'));
  else root.Agent3=factory(root.IDDCD2,root.Dynamics);
})(globalThis,function(A,D){
'use strict';
const copy=x=>JSON.parse(JSON.stringify(x));
const unit=x=>Number.isFinite(x)&&x>=0&&x<=1;
const check=(ok,what)=>{if(!ok)throw new RangeError(what);};
const defaultActivation=[1,1,1];
const supported=['learned','largest','literal','cumulative'];
class DynamicLoop extends A.MultiLoop {
  constructor({drive={},threshold=.13,carry=.20,attention=.25,...source}={}){
    super(source);
    check(supported.includes(this.policy),'unsupported policy');
    check([threshold,carry,attention].every(unit),'loop parameters');
    this.parameters=D.settings(drive);
    this.threshold=threshold;
    this.carry=carry;
    this.attention=attention;
    this.modes=D.initial(this.parameters);
    this.history=[0,0,0];
    this.activation=defaultActivation.slice();
    this.tension=D.neutral(3);
  }
  setPolicy(k){check(supported.includes(k),'policy');return super.setPolicy(k);}
  setActivation(a){
    D.generate(this.d,a);
    this.activation=a.slice();
    return this;
  }
  decide(d,v){
    const old=super.decide(d,v);
    const input=D.generate(d,this.activation);
    const dynamics=D.advance(this.modes,input.total,this.parameters);
    // Source labels are not consulted. A learned closure cue and a recently useful
    // activity can redirect residual drive. Initially all history traces are zero.
    const weights=old.a.map((x,i)=>x+this.carry*this.history[i]);
    const affinity=this.tension.levels.map(x=>this.attention*x/(1+x));
    const focus=D.route(dynamics.m,{weights,threshold:this.threshold,order:v.order,
       available:[...v.open,true],resource:1-.25*d[2],z:this.tension.z,affinity});
    const plan={input,dynamics,weights,focus};
    return {a:focus.effort,p:old.p,feasible:focus.feasible,act:focus.act,plan};
  }
  tick(){
    const e=super.tick(), plan=e.plan, i=e.act;
    const q=i<0?0:Math.min(1,plan.focus.contribution[i]);
    this.modes=D.settle(plan.dynamics.state,q,this.parameters);
    const relief=e.before.map((x,j)=>i!==j?0:Math.min(x,j===2?this.cfg.recover:e.amount));
    this.history=this.history.map((x,j)=>.75*x+.25*Number(relief[j]>0));
    // Closed opportunities and experienced failure are explicit proxies.
    // A choice to defer is not scored as obstruction in this environment.
    e.reasons=e.reasons.map((s,j)=>s==='blocked'&&(j===2||e.open[j])?'below_threshold':s);
    const blocked=e.reasons.map(tag=>Number(['blocked','failed','empty'].includes(tag)));
    const p=D.pressure(this.tension,{d:e.before,a:this.activation,blocked,
      feedback:relief.map(x=>.24*x)});
    this.tension=p.next;
    e.feedback={relief,blocked,pressure:p};
    return e;
  }
  snapshot() {return copy({format:'IDDCD-drive-a3',state:this});}
  static resume(raw){
    check(raw&&raw.format==='IDDCD-drive-a3'&&raw.state,'snapshot');
    const s=copy(raw.state);
    const m=A.MultiLoop.resume({format:'IDDCD-multi-a2',state:s});
    Object.setPrototypeOf(m,DynamicLoop.prototype);
    m.parameters=D.settings(m.parameters);
    check(supported.includes(m.policy)&&[m.threshold,m.carry,m.attention].every(unit),'snapshot settings');
    check(Array.isArray(m.history)&&m.history.length===3&&m.history.every(unit),'history');
    D.generate(m.d,m.activation);
    D.advance(m.modes,0,m.parameters);
    D.pressure(m.tension,{d:m.d,a:m.activation,blocked:[0,0,0]});
    return m;
  }
}
return {DynamicLoop};
});
