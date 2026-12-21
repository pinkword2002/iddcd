(function(){
'use strict';
const $=id=>document.getElementById(id), listen=(id,fn)=>$(id).addEventListener('click',fn);
const fmt=x=>x.toFixed(3), pc=x=>(100*x).toFixed(2)+'%', num=x=>x.toLocaleString('en-US');
const sum=(r,k)=>r.reduce((n,x)=>n+x[k],0);
const scenes={steady:'稳定供应',timed:'可靠提示',swap:'提示反转',unrelated:'随机提示',shortage:'高消耗',route:'路线反转',light:'低消耗'};
const acts=['取水','觅食','休息'],needs=['口渴','饥饿','疲劳'];
const metric=(name,value,extra='')=>'<div class="metric">'+name+'<b>'+value+'</b><span>'+extra+'</span></div>';
function options(id,obj){$(id).innerHTML=Object.entries(obj).map(([k,x])=>'<option value="'+k+'">'+x+'</option>').join('');}
function table(head,body){return '<table><thead><tr>'+head.map(s=>'<th>'+s+'</th>').join('')+'</tr></thead><tbody>'+body.map(row=>'<tr>'+row.map(x=>'<td>'+x+'</td>').join('')+'</tr>').join('')+'</tbody></table>';}
let timer=null;
function stop(){clearInterval(timer);timer=null;$('play').textContent='从头播放';}
document.querySelectorAll('[data-view]').forEach(btn=>btn.onclick=()=>{
  stop();document.querySelectorAll('[data-view]').forEach(b=>{
    b.setAttribute('aria-pressed',String(b===btn));$(b.dataset.view).hidden=b!==btn;
  });if(btn.dataset.view==='pulse')draw();
});
const notes={
  redirect:'满足后，当前结构把原动力导向探索规律。改变来源时，其他条件保持不变。',
  clear:'在首次满足时将剩余强度清零，再接入同样的探索活动。',
  retain:'不接入新活动，保留原先指向寻求认可的联系。',
  disconnect:'所有定向权重都为零。即使有剩余动力，也没有可调用的方向。',
  automatic:'满足后撤掉所有定向促进，给探索活动 0.65 的自动投入。',
  restricted:'对照规则将三个来源依次限定到寻求认可、核对安全、探索规律。它故意限制跨来源转用。'
};
let first=[],second=[],index=2,span=1,limit=.46;
function start(){
  stop();
  span=+$('n').value;limit=+$('threshold').value;
  const kind=$('kind').value,condition=$('condition').value;
  const dose=[0,0,0];dose[+$('src').value]=.8;
  const opts={count:span,dose,threshold:limit,steps:9,condition,cost:$('cost').checked ? .25 : 0};
  first=Probe.trace(opts);second=Probe.trace({...opts,kind});
  $('clock').max=first.length;$('howlong').textContent=span+' 步';$('thresholdLabel').textContent=limit.toFixed(2);
  $('compareName').textContent=Dynamics.modes[kind];
  $('conditionNote').textContent=notes[condition];
  move(index);
}
function draw(){
  const w=$('chart').clientWidth,h=$('chart').clientHeight;if(!w||!first.length)return;
  const pad=w<410?29:36, N=first.length-1;
  const max=Math.max(1,Math.ceil(2*Math.max(...first.concat(second).map(x=>x.m)))/2);
  const X=i=>pad+(w-pad-14)*i/N,Y=x=>24+(h-51)*(1-x/max);
  const line=(x,y,r,q,color,dash='')=>'<line x1="'+x+'" y1="'+y+'" x2="'+r+'" y2="'+q+'" stroke="'+color+'" stroke-dasharray="'+dash+'"/>';
  const txt=(x,y,str,align='middle')=>'<text x="'+x+'" y="'+y+'" text-anchor="'+align+'" font-size="11" fill="#526e64">'+str+'</text>';
  const boundary=(X(span)+X(span-1))/2;
  let s='<rect x="'+boundary+'" y="21" width="'+(X(N)-boundary+5)+'" height="'+(h-47)+'" rx="3" fill="#f1f7f4"/>';
  s+=txt(boundary+4,13,'缺失与激活归零','start')+line(boundary,17,boundary,h-26,'#9ab7a9','3 4');
  for(let j=0;j<=4;j++){
    const v=max*j/4;
    s+=line(X(0),Y(v),X(N),Y(v),'#dbe4e0')+txt(X(0)-6,Y(v)+4,+v.toFixed(2),'end');
  }
  for(let i=0;i<=N;i++)if(w>360||i%2===0||i===index)s+=txt(X(i),h-6,i+1);
  s+=line(X(0),Y(limit),X(N),Y(limit),'#72857e','4 4');
  const graph=(rows,c,dash)=>'<polyline points="'+rows.map((e,j)=>X(j)+','+Y(e.m)).join(' ')+'" fill="none" stroke="'+c+'" stroke-width="'+(dash?2.5:3.8)+'" stroke-linejoin="round" stroke-dasharray="'+dash+'"/>';
  s+=graph(first,'#006b64','')+graph(second,'#d26a2a','6 4');
  s+=line(X(index),20,X(index),h-26,'#35544e','2 3');
  for(const [rows,c,r] of [[first,'#006b64',6],[second,'#ce6025',4]])s+='<circle cx="'+X(index)+'" cy="'+Y(rows[index].m)+'" r="'+r+'" stroke="white" stroke-width="1.5" fill="'+c+'"/>';
  $('chart').innerHTML='<svg role="img" aria-label="动力强度折线图，横轴为仿真步。拖动下方滑块查看每步数值" width="100%" height="100%" viewBox="0 0 '+w+' '+h+'">'+s+'</svg>';
}
function move(i){
  index=Math.max(0,Math.min(first.length-1,i));$('clock').value=index+1;
  const a=first[index],b=second[index],kind=$('kind').value;
  $('back').disabled=index===0;$('next').disabled=index===first.length-1;
  $('when').textContent='第 '+a.t+' 步 · '+(a.lag>0?'满足后 '+a.lag+' 步':'输入中');
  const render=(name,e,c)=>'<div class="read '+c+'">'+name+'<div class="row"><b class="num">'+fmt(e.m)+'</b><span>'+(Probe.names[e.act]||'未启动')+'</span></div><small>探索投入 '+fmt(e.effort[2])+'　定向 '+fmt(e.contribution[2])+'</small></div>';
  $('readout').innerHTML=render('单状态',a,'blue')+render(Dynamics.modes[kind],b,'orange');
  let msg=a.total?'当前输入 0.8。':'当前输入为零。';
  if(a.act!==b.act)msg+='两种模型选择不同。此步的启动阈值为 '+limit.toFixed(2)+'，试着把阈值调低。';
  else if(a.act>=0&&a.goalCandidate<0)msg+='自动活动已经启动，定向促进为零。不能依据活动本身推断产生了新的主动目标。';
  else if(Math.abs(a.m-b.m)>1e-9)msg+='两条曲线的强度相差 '+fmt(Math.abs(a.m-b.m))+'，但此刻的行动相同。';
  else if(a.lag>0&&a.m>0&&a.act<0)msg+='仍有动力，当前投入不足以启动活动。';
  else if(a.lag>0&&a.m===0)msg+='剩余动力已被清除。';
  else msg+='两种机制此刻的预测相同。可以推进一步或改变连续输入时长。';
  $('explain').textContent=msg;
  draw();
}
$('chart').onclick=e=>{
 const r=$('chart').getBoundingClientRect(),left=r.width<410?29:36;stop();
 move(Math.round((e.clientX-r.left-left)*(first.length-1)/(r.width-left-14)));
};
window.addEventListener('resize',draw);
$('clock').oninput=()=>{stop();move(+$('clock').value-1);};
listen('back',()=>{stop();move(index-1);});listen('next',()=>{stop();move(index+1);});
listen('play',()=>{if(timer){stop();return;}move(0);$('play').textContent='暂停播放';
 timer=setInterval(()=>{move(index+1);if(index+1===first.length)stop();},820);
});
for(const id of ['kind','src','condition','cost','n','threshold'])$(id).oninput=()=>{
 $('insight').textContent='';
 if(id==='n')index=+$('n').value+1;
 start();
};
function reset(code){
 $('src').value='0';$('kind').value='mixed';$('n').value=1;$('threshold').value=.46;$('cost').checked=false;
 $('condition').value='redirect';index=2;
 let message='';
 if(code==='fusion'){$('kind').value='twin';message='将动力来源从认可改成安全，当前方向保持不变。两条曲线重合，但橙线内部还有两个分量。';}
 if(code==='stock'){$('kind').value='stock';$('n').value=3;index=2;message='连续三步输入 0.8，单状态停在 0.8，累加预测达到 1.85。缩短到一步时，两条曲线完全重合。';}
 if(code==='auto'){$('condition').value='automatic';message='两条路径都启动探索，定向投入却为零。把阈值调到 0.65 以上，观察活动是否还能启动。';}
 $('insight').textContent=message;start();
}
listen('reset',()=>reset(''));
document.querySelectorAll('[data-case]').forEach(b=>b.onclick=()=>{reset(b.dataset.case);$('pulse').scrollIntoView({block:'start'});});
let agent,last=[],saved=null;
options('scene',scenes);$('scene').value='timed';options('liveKind',Dynamics.modes);$('liveKind').value='common';
function showLive(note){
 $('running').textContent=scenes[agent.env.scene]+'　·　'+Dynamics.modes[agent.parameters.kind]+'　·　种子 '+agent.env.seed+'　·　已运行 '+agent.env.t+' 步';
 const e=last.at(-1);
 const total=agent.modes.reduce((a,b)=>a+b,0);
 const numbers=agent.d.map((v,i)=>metric(needs[i]+'缺口',pc(v),'<div class="track"><i style="width:'+pc(v)+'"></i></div>')).join('');
 $('live').innerHTML='<div class="three">'+numbers+'</div><div class="row"><h2>当前动力 '+fmt(total)+'</h2><span>需要激活'+(agent.activation[0]?'开启':'关闭')+'　·　'+(e?'上一步'+(acts[e.act]||'静息'):'尚未行动')+'</span></div>';
 $('mute').textContent=agent.activation[0]?'关闭需要激活':'恢复需要激活';
 $('restore').disabled=!saved;$('liveNote').textContent=note;
 $('events').innerHTML=last.length?table(['步','生成输入','动力','行动','最高缺口','反馈'],last.slice().reverse().map(x=>[x.t,fmt(x.plan.input.total),fmt(x.plan.dynamics.m),acts[x.act]||'静息',pc(Math.max(...x.after)),x.act===2?'恢复':x.act<0?'—':x.ok?(x.amount>0?'获得':'耗尽'):'方向错误'])):'<p>推进一步，查看输入与选择。</p>';
}
function restart(){
 const seed=$('seed').valueAsNumber;
 if(!Number.isInteger(seed)||seed<0||seed>4294967295){$('liveNote').textContent='请填写 0 至 4294967295 的整数种子。';return;}
 agent=new Agent3.DynamicLoop({seed,scene:$('scene').value,drive:{kind:$('liveKind').value}});
 last=[];showLive('试着前进十步，然后关闭需要激活。观察生成输入归零后，原有动力能让活动继续多久。');
}
listen('restart',restart);
for(const [id,n] of [['one',1],['ten',10],['many',100]])listen(id,()=>{
 agent.run(n,e=>{last.push(e);if(last.length>10)last.shift();});
 const e=last.at(-1),p=e.feedback.pressure;
 showLive('本步生成输入 '+fmt(e.plan.input.total)+'，未用资源 '+fmt(e.plan.focus.unused)+'。有效压抑 '+fmt(p.effective)+'，模型中的死本能存量 Z 为 '+fmt(p.next.z)+'。这些读数没有现实量表单位。');
});
listen('mute',()=>{agent.setActivation(agent.activation[0]?[0,0,0]:[1,1,1]);showLive('下一步起改变激活状态，保留身体缺口和已有动力。');});
listen('stopWater',()=>{agent.intervene('waterOff');showLive('从下一步起停止供水五步，其他供应日程继续运行。');});
listen('save',()=>{saved={s:agent.snapshot(),log:last.slice()};showLive('已暂存第 '+agent.env.t+' 步。可在干预后恢复到此时。');});
listen('restore',()=>{agent=Agent3.DynamicLoop.resume(saved.s);last=saved.log.slice();
 $('seed').value=agent.env.seed;$('scene').value=agent.env.scene;$('liveKind').value=agent.parameters.kind;
 showLive('已恢复个体、供应情况、学习记录和随机状态。');
});
const batch=records.batch;
options('detail',scenes);$('detail').value='timed';
function detail(){
 const scene=$('detail').value, v=batch.scenes[scene],p=v.common.pairedVsA2;
 $('paired').textContent='相同的 128 组起点中，单状态相比 Alpha 2 有 '+p[0]+' 组高缺口步数减少，'+p[1]+' 组相同，'+p[2]+' 组增加。单状态与即时响应在 '+pc(v.instant.vsCommon)+' 的步骤中选择不同。';
}
$('detail').onchange=detail;
function results(){
 const r=Object.values(records.replay),n=sum(r,'steps');
 const counts=r[0].heterogeneous.map((x,j)=>r.reduce((a,s)=>a+s.heterogeneous[j].rank,0));
 $('replay').innerHTML='<div class="three">'+metric('动力强度不同',num(sum(r,'differentM')),'共 '+num(n)+' 步')+
 metric('取消启动门槛',num(sum(r,'thresholdOff')),'步出现行动分歧')+
 metric('统一门槛 0.13',num(sum(r,'thresholdOn')),'步出现行动分歧')+'</div>'+
 '<p>统一门槛下，分歧全部发生在行动和静息之间。各项活动共用一个放大倍数，首选顺序不变。</p><p>把 0.08、0.13、0.18 分别分配给三项活动，试遍六种排列。有 '+num(Math.min(...counts))+' 至 '+num(Math.max(...counts))+' 步出现至少两种已启动的不同选择。门槛均值仍为 0.13。</p>';
 $('batch').innerHTML=table(['环境','旧版','即时','单状态','快慢','累加'],Object.entries(scenes).map(([k,name])=>[name,...batch.strategies.map(m=>pc(batch.scenes[k][m].high))]));
 detail();
}
reset('');restart();results();
})();
