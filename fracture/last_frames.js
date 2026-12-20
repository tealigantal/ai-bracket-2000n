'use strict';
const $=s=>document.querySelector(s),all=s=>Array.from(document.querySelectorAll(s));
const db=JSON.parse($('#roll').textContent);
const ui={ready:false,seq:0,name:2,t:0,mode:0,wire:true,hide:false,plane:true,
          yaw:0,pitch:0,zoom:1,run:false,stamps:[],cards:[]};
const controls=['#bore','#arm','#root'];
const slider=$('#time');
document.documentElement.style.setProperty('--grids',String(db.levels.length));
function indicate(btn,yes){$(btn).setAttribute('aria-pressed',String(yes))}
function sync(){
  controls.forEach((id,i)=>indicate(id,i===ui.mode));
  for(const [id,val] of [['#line',ui.plane],['#mesh',ui.wire],['#hide',ui.hide]])indicate(id,val);
  $('#zoom').value=ui.zoom*100;
}
function chooseView(k,axis=false){
  ui.mode=k;ui.plane=axis;ui.zoom=1;
  ui.yaw=axis?0:[25,23,32][k];ui.pitch=axis?0:[10,-12,-17][k];
  sync();show()
}
async function inflate(buf,kind){
  const bytes=Uint8Array.from(atob(buf),c=>c.charCodeAt(0));
  const zip=new Blob([bytes]).stream().pipeThrough(new DecompressionStream('gzip'));
  return new kind(await new Response(zip).arrayBuffer());
}
async function branch(src){
  const [base,part,fac]=await Promise.all([inflate(src.base,Float32Array),
    inflate(src.part,Uint8Array),inflate(src.faces,Int32Array)]);
  const n=src.nodes;
  if(fac.length%6||n*3!==base.length||src.cells!==part.length)throw Error('单元编号异常');
  return await Promise.all(src.runs.map(async run=>{
    if(!run.usable)return {src,run};
    const [when,motion]=await Promise.all([inflate(run.when,Int32Array),
                                     inflate(run.delta,run.dtype==='<i2'?Int16Array:Int32Array)]);
    const count=run.frames.length;
    if(motion.length!==3*n*count||when.length!==part.length)throw Error('位移记录缺失');
    const frames=Array.from({length:count},()=>new Float32Array(n*3));
    for(let k=0;k<3;k++){
      const q=new Int32Array(n);
      frames.forEach((dst,j)=>{
        const offset=(k*count+j)*n;
        for(let i=0;i<n;i++){
          q[i]+=motion[offset+i];dst[3*i+k]=base[3*i+k]+db.unit*q[i]
        }
      })
    }
    return {src,run,part,fac,when,frames,release:run.frames.find(f=>f.plane),
      pos:new Float32Array(base.length),vtx:new Float32Array(base.length)}
  }))
}
const ms=t=>(t/1e6).toFixed(3),force=x=>Math.abs(x)<5?'0.00':(x/1000).toFixed(2);
function atOrBefore(frames,t){
  let lo=0,hi=frames.length;
  while(lo<hi){const mid=(lo+hi)>>1;if(frames[mid].clock<=t)lo=mid+1;else hi=mid}
  return lo-1
}
function line(canvas,proof,focus,zoom){
  // Match project.js when yaw = pitch = 0. Screen x is world z; screen y is world x.
  const ctx=canvas.getContext('2d'),w=canvas.width,h=canvas.height;
  const scale=Math.min(h/58,w/75)*zoom;
  let [nx,nz]=proof.unit_xz;const norm=Math.hypot(nx,nz);
  nx/=norm;nz/=norm;
  const d=proof.plane_mm-(nx*focus[0]+nz*focus[2]);
  const x=.5*w+d*nz*scale,y=.5*h+d*nx*scale,a=w+h;
  const p0=[x-a*nx,y+a*nz],p1=[x+a*nx,y-a*nz];
  ctx.save();ctx.beginPath();ctx.moveTo(...p0);ctx.lineTo(...p1);
  ctx.lineWidth=4;ctx.strokeStyle='#062820c5';ctx.stroke();
  ctx.lineWidth=1.8;ctx.strokeStyle='#78ffe7';ctx.stroke();ctx.restore();
  return {p0,p1,x,y,nx,nz,scale};
}
function draw(c,j,quick){
  const d=c.d,f=d.run.frames[j],v=d.frames[j];
  let focus=f.focus,zoom=58/Math.max(64,1.05*f.span);
  if(ui.mode===1){focus=[96,0,Math.max(0,f.shoe_mm*.4-10)];zoom=.91}
  if(ui.mode===2){focus=[-52,0,-18];zoom=.35}
  zoom*=ui.zoom;
  const off=[(ui.mode===1?115:76.5)-focus[0],-focus[1],(ui.mode===1?-5:0)-focus[2]];
  for(let i=0;i<v.length;i+=3){
    d.vtx[i]=v[i]+off[0];d.vtx[i+1]=v[i+1]+off[1];d.vtx[i+2]=v[i+2]+off[2]
  }
  d.states=[d.vtx,d.vtx];
  c.stats=c.render(d,{idx:0,mix:0,step:f.step},
    {wide:ui.mode===1,h:0,zoom,yaw:ui.yaw,pitch:ui.pitch,hide:ui.hide,mesh:ui.wire},quick);
  c.line=null;
  if(ui.plane&&f.plane&&c.stats&&!ui.hide)c.line=line(c.canvas,f.plane,focus,zoom);
}
function card(c,quick){
  const d=c.d,r=d.run,idx=atOrBefore(r.frames,ui.t),f=r.frames[idx];
  c.now=f;c.line=null;
  const end=!!f&&ui.t>r.frames.at(-1).clock;
  const state=c.get('.state'),tag=c.get('.tag'),jump=c.get('button');
  jump.disabled=!d.release;
  jump.textContent=d.release?'定位脱开':'未确认脱开';
  if(!r.usable)jump.textContent='无延长读数';
  c.block.classList.toggle('card-off',!f);
  state.className='state';
  if(!f){
    state.textContent=r.usable?'尚无快照':'不判读';
    tag.textContent=r.usable?'首帧 +'+ms(r.frames[0].clock)+' ms':r.status;
    c.get('time').textContent='—';
    for(const dd of c.block.querySelectorAll('dd'))dd.textContent='—';
    return
  }
  c.get('time').textContent=(end?'末帧 ':'')+'+'+ms(f.clock)+' ms';
  c.get('time').title='批末 +'+(f.clock/1e6).toFixed(6)+' ms · 步 '+f.step+' · '+r.status;
  c.get('.foot').textContent=force(f.force_N);
  c.get('.fork').textContent=force(f.fork_N);
  c.get('.travel').textContent=f.shoe_mm.toFixed(2);
  const [arm,pad,left,right,pivot,shaft]=f.lost;
  if(f.split)state.textContent='整臂断开';
  else if(f.plane)state.textContent=shaft?'销余部已分离':'已确认脱出';
  else if(f.torn)state.textContent='孔边撕穿';
  else if(left+right)state.textContent='支架局部失效';
  else if(arm+pad+pivot+shaft)state.textContent='单元失效';
  else state.textContent='无单元失效';
  if(f.plane)state.classList.add('free');
  else if(f.torn||f.split||f.lost.some(Boolean))state.classList.add('tearing');
  tag.textContent=f.plane?'间隙 ≥ '+f.plane.lower_mm.toFixed(2)+' mm':end?r.status:
        left+right?'支架失效 '+(left+right)+' 格':f.torn?'仍有另一侧连接':'尚无分离证据';
  if(ui.hide)tag.textContent='推杆销已隐藏';
  if(f.split&&!f.plane)tag.textContent='整臂路径中断';
  draw(c,idx,quick)
}
function show(quick=false){
  if(!ui.ready)return;
  const t=ui.t,S=ui.stamps;
  slider.value=String(t);slider.setAttribute('aria-valuetext',ms(t)+' 毫秒');
  $('#stamp').textContent='+'+ms(t);
  $('#prev').disabled=t===S[0];$('#next').disabled=t===S.at(-1);
  for(const c of ui.cards)card(c,quick);
  const stats=[0,1].map(k=>{
    const list=ui.cards.filter(c=>c.law===k&&c.now);
    return list.filter(c=>c.now.plane).length+' / '+list.length
  });
  $('#count').textContent='已确认销分离的快照　继续加力 '+stats[0]+'　·　保持脚力 '+stats[1];
}
function scrub(t,quick=false){
  const S=ui.stamps;ui.t=clip(t,S[0],S.at(-1));show(quick)
}
function next(dir){
  if(!ui.ready)return;
  stop();
  const S=ui.stamps;
  scrub(dir>0?(S.find(v=>v>ui.t)??S.at(-1)):([...S].reverse().find(v=>v<ui.t)??S[0]))
}
let handle;
function stop(){ui.run=false;cancelAnimationFrame(handle);$('#play').textContent='播放'}
function play(){
  if(!ui.ready)return;
  if(ui.run){stop();show();return}
  const S=ui.stamps;
  if(ui.t>=S.at(-1))ui.t=S[0];
  const t0=ui.t;
  let start;
  ui.run=true;$('#play').textContent='暂停';
  function update(now){
    if(!ui.run)return;
    if(start===undefined)start=now;
    const t=clip(t0+Math.round((now-start)*500),ui.t,S.at(-1));
    if(t!==ui.t)scrub(t,true);
    if(t===S.at(-1)){stop();show()}
    else handle=requestAnimationFrame(update)
  }
  handle=requestAnimationFrame(update)
}
function reset(){
  stop();ui.wire=true;ui.hide=false;
  const r=ui.cards.find(c=>c.law===0&&c.d.src.grid===2);
  const firstAll=Math.max(...ui.cards.filter(c=>c.d.run.usable).map(c=>c.d.run.frames[0].clock));
  const focus=db.names[ui.name]==='deepseek'?db.spot:(r?.d.release?.clock||0);
  ui.t=Math.min(ui.stamps.at(-1),Math.max(firstAll,focus));
  chooseView(0,true)
}
function bind(c){
  c.get('button').onclick=()=>{
    if(!c.d.release)return;
    stop();ui.t=c.d.release.clock;ui.hide=false;chooseView(0,true)
  };
  const a=c.canvas;
  let from,last;
  function turn(dx,dy){
    ui.plane=false;ui.yaw+=dx;ui.pitch=clip(ui.pitch+dy,-89,89);
    sync();show(true);clearTimeout(last);last=setTimeout(()=>show(),90)
  }
  a.onpointerdown=e=>{from=[e.clientX,e.clientY];a.setPointerCapture(e.pointerId)};
  a.onpointermove=e=>{
    if(!from||!a.hasPointerCapture(e.pointerId))return;
    turn((e.clientX-from[0])*.53,(e.clientY-from[1])*.55);from=[e.clientX,e.clientY]
  };
  a.onlostpointercapture=()=>{from=null;show()};
  a.ondblclick=()=>chooseView(ui.mode,ui.mode===0);
  a.onkeydown=e=>{
    const delta={ArrowRight:[7,0],ArrowLeft:[-7,0],ArrowUp:[0,-7],ArrowDown:[0,7]}[e.key];
    if(delta){e.preventDefault();turn(...delta)}
  };
  a.addEventListener('wheel',e=>{
    e.preventDefault();ui.zoom=clip(ui.zoom*Math.exp(-.0015*e.deltaY),.6,3);sync();show()
  },{passive:false})
}
async function select(name){
  stop();ui.ready=false;
  const seq=++ui.seq;
  $('nav').setAttribute('aria-busy','true');
  const cols=await Promise.all(db.models.filter(d=>d.name===db.names[name]).map(branch));
  if(seq!==ui.seq)return;
  const S=Array.from(new Set(cols.flat(1).flatMap(d=>d.run.frames.map(f=>f.clock)))).sort((a,b)=>a-b);
  if(S.length<2)throw Error('缺少有效时程');
  ui.name=name;ui.stamps=S;
  all('nav button').forEach((btn,i)=>btn.setAttribute('aria-pressed',i===name));
  for(const c of ui.cards){
    const d=c.d=cols[c.i][c.law];
    c.get('b').textContent='G'+d.src.grid;
    c.get('.column small').textContent=d.src.cells.toLocaleString('en-US')+' 个单元';
    c.canvas.setAttribute('aria-label','G'+d.src.grid+' '+(c.law?'保持脚力':'继续加力')+'，用方向键旋转网格');
  }
  slider.min=S[0];slider.max=S.at(-1);
  $('.ruler').replaceChildren();
  for(let i=0;i<=4;i++){
    const item=document.createElement('span');
    item.textContent=((S[0]+i*(S.at(-1)-S[0])/4)/1e6).toFixed(2)+(i===4?' ms':'');
    $('.ruler').appendChild(item)
  }
  $('nav').removeAttribute('aria-busy');
  ui.ready=true;$('#issue').hidden=true;reset()
}
function fail(e){
  stop();ui.ready=false;$('#issue').hidden=false;
  $('#issue').textContent='无法读取离线记录，请使用支持 gzip 的新版浏览器。'+String(e)
}
for(let law=0;law<2;law++)for(let i=0;i<db.levels.length;i++){
  const block=$('#card').content.firstElementChild.cloneNode(true);
  all('.grid')[law].append(block);
  const get=s=>block.querySelector(s),canvas=get('canvas');
  const c={law,i,block,get,canvas,render:painter(canvas)};
  bind(c);ui.cards.push(c)
}
for(const [n,label] of db.labels.entries()){
  const b=document.createElement('button');b.textContent=label;
  b.onclick=()=>select(n).catch(fail);$('nav').appendChild(b);
}
controls.forEach((id,k)=>$(id).onclick=()=>chooseView(k));
$('#line').onclick=()=>{ui.hide=false;chooseView(0,!ui.plane)};
$('#mesh').onclick=()=>{ui.wire=!ui.wire;sync();show()};
$('#hide').onclick=()=>{ui.hide=!ui.hide;if(ui.hide)ui.plane=false;sync();show()};
$('#zoom').oninput=e=>{ui.zoom=Number(e.target.value)/100;show(true)};
$('#zoom').onchange=()=>show();
slider.oninput=()=>{stop();scrub(Number(slider.value),true)};slider.onchange=()=>show();
slider.onkeydown=e=>{if(e.key==='ArrowRight'||e.key==='ArrowLeft'){e.preventDefault();next(e.key==='ArrowRight'?1:-1)}};
$('#reset').onclick=()=>{if(ui.ready)reset()};
$('#prev').onclick=()=>next(-1);$('#next').onclick=()=>next(1);
$('#first').onclick=()=>{if(ui.ready){stop();scrub(ui.stamps[0])}};
$('#all').onclick=()=>{if(ui.ready){stop();scrub(ui.stamps.at(-1))}};
$('#play').onclick=play;
window.addEventListener('resize',()=>show());
document.addEventListener('visibilitychange',()=>{if(document.hidden)stop()});
select(Math.min(ui.name,db.names.length-1)).catch(fail);
