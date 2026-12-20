'use strict';
const $=id=>document.getElementById(id);
const {times,timeline,names,proof,shapes,runs,allThrough}=JSON.parse($('source').textContent);
const digits=(x,p=2)=>Number(x).toFixed(p);
const ui={index:1,wide:false,mesh:true,ready:false,job:null};
const last=timeline.length-1,tiles=[],badges=[];
const show=(a,s)=>{if(a.textContent!==s)a.textContent=s};
const fmt=x=>(Math.abs(x)<.5?0:x/1000).toFixed(3);
const states=['未确认脱出','已确认脱出'];
const posOf=run=>run.events.findIndex(x=>x.step===run.release);
function valueAt(row,i){
 const j=i+row.offset;
 const k=Math.min(j,row.events.length-1);
 const obs=row.events[k],stopped=j!==k;
 if(!stopped&&obs.step!==timeline[i]||stopped&&obs.step>=timeline[i])throw Error('快照与时间轴不匹配');
 return {obs,k,stopped};
}
async function decode(str,Type){
 const buffer=Uint8Array.from(atob(str),ch=>ch.charCodeAt(0));
 const bytes=new Blob([buffer]).stream().pipeThrough(new DecompressionStream('gzip'));
 return new Type(await new Response(bytes).arrayBuffer())
}
async function load(){
 await Promise.all(shapes.map(async m=>{
  m.xy=await decode(m.base,Float32Array);m.fc=await decode(m.faces,Uint16Array);
  if(m.xy.length!==2*m.count||m.fc.length%6)throw Error('切面长度错误');
  m.layers=[1,0,4,5].map(t=>({t,indices:[]}));
  for(let i=0;i<m.fc.length;i+=6)m.layers.find(x=>x.t===m.fc[i+1]).indices.push(i)
 }));
 await Promise.all(runs.map(async(v,i)=>{
  v.motion=await decode(v.motion,Int32Array);
  v.death=await decode(v.death,Int32Array);
  const count=shapes[i%4].count;
  if(v.motion.length!==count*2*v.events.length||v.death.length!==8424)throw Error('快照长度错误')
 }));
}
function draw(c,m,v,obs,index){
 const ctx=c.getContext('2d'),rect=c.getBoundingClientRect(),d=Math.min(2,devicePixelRatio||1);
 const w=Math.round(rect.width),h=Math.round(rect.height);if(w<2||h<2)return;
 if(c.width!==Math.round(d*w)||c.height!==Math.round(h*d)){
   c.width=Math.round(d*w);c.height=Math.round(d*h)
 }
 ctx.setTransform(d,0,0,d,0,0);ctx.clearRect(0,0,w,h);
 const large=ui.wide,scale=large?Math.min(w/385,h/385):Math.min(w/96,h/70);
 const X=z=>w/2+(z-(large?133:21))*scale,Y=x=>h/2+(x-(large?148:64))*scale;
 const loc=new Float64Array(m.xy.length),offset=loc.length*index;
 for(let q=0;q<loc.length;q+=2){
    loc[q]=X(m.xy[q+1]+v.motion[offset+q+1]*.01);
    loc[q+1]=Y(m.xy[q]+v.motion[offset+q]*.01)
 }
 const size=large?50:10;
 ctx.beginPath();ctx.strokeStyle='#243946';ctx.lineWidth=.7;
 for(let i=-100;i<460;i+=size){
  ctx.moveTo(X(i),0);ctx.lineTo(X(i),h);ctx.moveTo(0,Y(i));ctx.lineTo(w,Y(i))
 }
 ctx.stroke();
 const f=m.fc;
 for(const {t,indices} of m.layers){
  const gradient=ctx.createLinearGradient(0,0,w,w*.2);
  let colors=t===5?['#c37030','#ffca75','#e78932']:t===4?['#288d86','#72f5dc','#469d93']:['#476274','#bdced9','#658499'];
  for(const [j,x] of colors.entries())gradient.addColorStop(j*.5,x);
  ctx.fillStyle=gradient;ctx.strokeStyle=!large&&ui.mesh?(t===5?'#733e1788':'#223d50ca'):gradient;
  ctx.lineWidth=large?.48:.68;ctx.beginPath();
  for(const k of indices){
    let cell=f[k];
    if(v.death[cell]&&v.death[cell]<=obs.step)continue;
    let a=f[k+2]*2,b=f[k+3]*2,g=f[k+4]*2,z=f[k+5]*2;
    ctx.moveTo(loc[a],loc[a+1]);ctx.lineTo(loc[b],loc[b+1]);ctx.lineTo(loc[g],loc[g+1]);ctx.lineTo(loc[z],loc[z+1]);ctx.closePath()
  }
  ctx.fill();ctx.stroke()
 }
 if(obs.plane){
   const [a,b]=obs.plane.unit_xz,t=obs.plane.plane_mm/(a*a+b*b);
   ctx.beginPath();ctx.moveTo(X(b*t+500*a),Y(a*t-500*b));ctx.lineTo(X(b*t-500*a),Y(a*t+500*b));
   ctx.strokeStyle='#0a1e28';ctx.lineWidth=3.7;ctx.stroke();
   ctx.setLineDash([7,5]);ctx.strokeStyle='#81ffdf';ctx.lineWidth=1.8;ctx.stroke();ctx.setLineDash([])
 }
 if(w>=170){
   ctx.strokeStyle='#c0dce8';ctx.lineWidth=1.5;
   const b=size*scale;
   ctx.beginPath();ctx.moveTo(10,h-13);ctx.lineTo(10,h-9);ctx.lineTo(10+b,h-9);ctx.lineTo(10+b,h-13);ctx.stroke();
   ctx.font='11px Consolas,monospace';ctx.strokeStyle='#071820';ctx.lineWidth=3;
   ctx.strokeText(size+' mm',10,h-17);ctx.fillStyle='#e0f2f9';ctx.fillText(size+' mm',10,h-17)
 }
}
function make(){
 $('heads').innerHTML='<div></div>'+names.map(x=>'<div>'+x+'</div>').join('');
 for(let j=0;j<2;j++){
   const lane=document.createElement('section');
   lane.className='lane';lane.innerHTML='<div class="cap"><h2>'+(j?'保持脚力':'继续加力')+'</h2><strong></strong><small></small></div>';
   $('bench').appendChild(lane);
   badges.push(lane.querySelector('.cap'));
   for(let k=0;k<4;k++){
     const tile=document.createElement('div');
     tile.className='tile';
     tile.innerHTML='<div class="top"><span>'+names[k]+'</span><span class="badge"></span><small></small></div>'+
       '<canvas role="img"></canvas><div class="read"><div><small>踏面 mm</small><span class="value"></span></div><div><small>推杆 kN</small><span class="value"></span></div></div>';
     lane.appendChild(tile);
     tiles.push({tile,c:tile.querySelector('canvas'),flag:tile.querySelector('.badge'),hint:tile.querySelector('.top small'),vals:tile.querySelectorAll('.value')});
   }
 }
 let off=[0,1,timeline.indexOf(allThrough),timeline.indexOf(Math.max(...runs.map(x=>x.release)))];
 for(let j=0;j<off.length;j++){
   const b=document.createElement('button');b.type='button';b.dataset.index=off[j];
   b.textContent=['起点','首批脱出','同步末帧','全部脱出'][j];b.onclick=()=>set(off[j]);$('jump').appendChild(b)
 }
 for(let k=0;k<4;k++){
  const tr=document.createElement('tr');
  const summary=[names[k]];
  for(const row of [runs[k],runs[k+4]]){
    const s=row.events[posOf(row)];summary.push(digits(row.tear_ms),digits(s.after_ms),digits(s.foot_N/1000))
  }
  for(const item of summary){let td=document.createElement('td');td.textContent=item;tr.appendChild(td)}
  $('summary').appendChild(tr)
 }
 $('step').max=last;$('beg').textContent=digits(times[0]);$('end').textContent=digits(times[last])+' ms'
}
function paint(i){
 if(!ui.ready)return;
 i=ui.index=Math.min(last,Math.max(0,i));
 const step=timeline[i];
 show($('elapsed'),digits(times[i],3));$('step').value=i;
 $('prev').disabled=i===0;$('next').disabled=i===last;
 for(let b of $('jump').children)b.setAttribute('aria-pressed',String(+b.dataset.index===i));
 const rows=runs.map(r=>valueAt(r,i));
 for(const [k,{obs:o,k:j,stopped}] of rows.entries()){
   const e=tiles[k];
   const gap=o.plane;
   const status=states[+!!gap],when=digits(o.after_ms,3)+' ms';
   show(e.flag,status);
   show(e.hint,stopped?'停在 '+when+' · '+digits(o.foot_N/1000)+' kN':gap?'间隙 ≥ '+digits(gap.lower_mm)+' mm':'单侧已撕穿');
   show(e.vals[0],digits(o.shoe_mm));show(e.vals[1],fmt(o.fork_N));
   e.tile.classList.toggle('ended',stopped);e.tile.classList.toggle('done',!!gap);
   let detail=names[k%4]+'，'+(stopped?'已停止，末批 ':'')+when+'，'+status+'，脚力 '+digits(o.foot_N/1000,3)+' kN，踏面 '+digits(o.shoe_mm)+' mm，推杆 '+fmt(o.fork_N)+' kN';
   e.tile.title=detail;e.c.setAttribute('aria-label',detail);
   draw(e.c,shapes[k%4],runs[k],o,j);
 }
 let out=[],halt=0;
 for(let k=0;k<2;k++){
    const group=rows.slice(k*4,k*4+4);
    const active=group.filter(a=>!a.stopped);
    halt+=4-active.length;
    const count=group.filter(a=>a.obs.plane).length;
    out.push(count);
    const badge=badges[k],n=badge.querySelector('strong');
    if(active.length){
      n.innerHTML=digits(active[0].obs.foot_N/1000,2)+'<em>kN</em>';
      if(!active.every(a=>a.obs.foot_N===active[0].obs.foot_N))throw Error('当前组脚力不一致')
    }else{n.innerHTML='<em>均已到限位</em>'}
    show(badge.querySelector('small'),count+' / 4 已确认脱出')
 }
 show($('count'),'计算步 '+step+'　·　'+(halt===0?'八个工位同步':halt+' 个工位已停'));
 const explain=halt?'停下的工位继续显示各自末批的位移和反力。左侧脚力只对应当前仍在计算的工位。':
   '上排每毫秒再加 200 N，下排保持原力。';
 show($('note'),out[1]===4?'八次试验都已确认推杆销脱出。孔的另一侧仍有材料相连，没有测到整臂断开力。':
   '整根销已确认脱出　·　继续加力 '+out[0]+' 套，保持脚力 '+out[1]+' 套。'+explain)
}
function halt(){clearInterval(ui.job);ui.job=null;show($('run'),'播放')}
function set(i){halt();paint(i)}
function exportRows(){
 const i=ui.index;
 const a=['case,clock_step,clock_ms,stopped,shown_step,shown_ms,foot_N,fork_N,shoe_mm,removed,separation_confirmed,lower_mm'];
 for(const r of runs){
   const {obs:x,stopped}=valueAt(r,i);
   a.push([r.key,timeline[i],times[i],+stopped,x.step,x.after_ms,x.foot_N,x.fork_N,x.shoe_mm,x.removed,+!!x.plane,x.plane?.lower_mm??''].join(','))
 }
 const url=URL.createObjectURL(new Blob([a.join('\n')+'\n'],{type:'text/csv'}));
 const link=document.createElement('a');link.href=url;link.download='paired-'+timeline[i]+'.csv';link.click();setTimeout(()=>URL.revokeObjectURL(url),60000)
}
async function begin(){
 await load();make();
 $('step').oninput=()=>set(+$('step').value);
 $('prev').onclick=()=>set(ui.index-1);$('next').onclick=()=>set(ui.index+1);
 for(const id of ['wide','mesh'])$(id).onclick=()=>{
    ui[id]=!ui[id];$(id).setAttribute('aria-pressed',String(ui[id]));
    $('mesh').disabled=ui.wide;
    $('wide').textContent=ui.wide?'看销孔':'看全臂';paint(ui.index)
 };
 $('run').onclick=()=>{
    if(ui.job){halt();return}
    if(ui.index===last)paint(0);
    show($('run'),'暂停');ui.job=setInterval(()=>{paint(ui.index+1);if(ui.index===last)halt()},760)
 };
 $('save').onclick=exportRows;
 document.addEventListener('visibilitychange',()=>{if(document.hidden)halt()});
 new ResizeObserver(()=>paint(ui.index)).observe($('bench'));
 ui.ready=true;paint(ui.index)
}
begin().catch(e=>{show($('note'),'读取失败，请使用较新的 Chrome 或 Edge 打开完整文件。');console.error(e)});
