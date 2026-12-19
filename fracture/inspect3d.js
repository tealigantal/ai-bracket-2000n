'use strict';
const $=q=>document.getElementById(q);
const raw=JSON.parse($('data').textContent),ids=Object.keys(raw);
const labels={doubao:'豆包',qwen:'Qwen',deepseek:'DeepSeek',kimi:'Kimi'};
const shades=['#87f1d4','#ffbf70','#9dc5ff','#e4a8ff'];
const controls=['solo','wide','hide','mesh'];
const view={h:71.6,wide:false,hide:false,mesh:false,solo:false,yaw:-12,pitch:5,zoom:1,selected:0};
let rigs=[],anim=0,stamp=null,dirty=0,drag=null,fresh=true;
const f=(n,p=2)=>n.toFixed(p),kn=n=>f(n/1000),chosen=()=>rigs[view.selected];
const sampleAt=(d,h)=>{
 const frames=d.frames;
 let i=0;
 while(i+2<frames.length && frames[i+1][1]<=h)i++;
 const a=frames[i],b=frames[i+1];
 const t=clip((h-a[1])/(b[1]-a[1]),0,1);
 const exact=Math.abs(h-a[1])<1.e-7?i:Math.abs(h-b[1])<1.e-7?i+1:-1;
 const step=a[0]+(b[0]-a[0])*t;
 let gone=0;
 for(const time of d.drop)if(time<=step)gone++;
 return {idx:i,mix:t,exact,step,gone};
};
function measured(arr,h){
 const x=clip(h*10,0,arr.length),i=Math.floor(x),a=i?arr[i-1]:0;
 return a+((arr[i]??a)-a)*(x-i);
}
async function decoded(s,kind){
 const bytes=Uint8Array.from(atob(s),ch=>ch.charCodeAt(0));
 const stream=new Blob([bytes]).stream().pipeThrough(new DecompressionStream('gzip'));
 return new kind(await new Response(stream).arrayBuffer());
}
async function read(key,index){
 const source=raw[key];
 const [x,delta,fac,part,when]=await Promise.all([
  decoded(source.x,Float32Array),decoded(source.dx,Int16Array),decoded(source.faces,Int16Array),
  decoded(source.parts,Uint8Array),decoded(source.dead,Int32Array)]);
 const states=[x],stride=x.length,offset=new Int32Array(stride);
 if(stride!==source.vertices*3||delta.length!==(source.frames.length-1)*stride)throw Error('位移数量不符');
 for(let k=0;k<delta.length;k+=stride){
   const v=new Float32Array(stride);
   for(let j=0;j<stride;j++){offset[j]+=delta[k+j];v[j]=x[j]+offset[j]*.01}
   states.push(v);
 }
 const drop=when.filter(t=>t>0);
 for(let frame of source.frames)if(drop.filter(s=>s<=frame[0]).length!==frame[2])throw Error('单元状态不符');
 const d={...source,key,index,fac,part,when,drop,states,pos:new Float32Array(stride)};
 return d;
}
function card(d){
 const panel=document.createElement('figure');
 panel.className='panel';panel.style.setProperty('--id',shades[d.index]);
 const name=labels[d.key];
 panel.innerHTML='<canvas tabindex="0" aria-label="'+name+'的三维网格，可用方向键旋转"></canvas>'+
  '<div class="pick"><button type="button" title="查看这套方案的读数">'+name+'</button><b></b></div>'+
  '<div class="meta"><strong></strong><span></span></div>';
 $('scene').append(panel);
 d.panel=panel;d.canvas=panel.querySelector('canvas');d.paint=painter(d.canvas);
 d.force=panel.querySelector('b');d.status=panel.querySelector('strong');d.mode=panel.querySelector('.meta span');
 d.pick=panel.querySelector('button');d.pick.onclick=()=>select(d.index);
 d.canvas.onpointerdown=e=>{
  if(e.button!==0||drag)return;
  select(d.index);
  drag={x:e.clientX,y:e.clientY,yaw:view.yaw,pitch:view.pitch,id:e.pointerId};
  d.canvas.setPointerCapture(e.pointerId);
 };
 d.canvas.onpointermove=e=>{
   if(!drag||drag.id!==e.pointerId)return;
   view.yaw=drag.yaw+(e.clientX-drag.x)*.42;
   view.pitch=clip(drag.pitch+(e.clientY-drag.y)*.38,-86,86);
   schedule();
 };
 d.canvas.onlostpointercapture=d.canvas.onpointercancel=d.canvas.onpointerup=()=>{drag=null;schedule()};
 d.canvas.addEventListener('wheel',e=>{
   e.preventDefault();view.zoom=clip(view.zoom*Math.exp(-e.deltaY*.0011),.46,3.3);schedule();
 },{passive:false});
 d.canvas.onkeydown=e=>{
  const k=e.key;
  if(!['ArrowUp','ArrowRight','ArrowDown','ArrowLeft','+','=','-','Home'].includes(k))return;
  e.preventDefault();
  if(k==='Home')reset();
  if(k==='ArrowLeft'||k==='ArrowRight')view.yaw+=k==='ArrowLeft'?-7:7;
  if(k==='ArrowUp'||k==='ArrowDown')view.pitch=clip(view.pitch+(k==='ArrowUp'?-7:7),-86,86);
  if(['+','=','-'].includes(k))view.zoom=clip(view.zoom*(k==='-'?.84:1/.84),.46,3.3);
  schedule();
 };
}
function setHead(h){
 view.h=clip(h,0,chosen().frames.at(-1)[1]);
 $('head').value=view.h;
 schedule();
}
function select(i){
 view.selected=i;
 const d=chosen(),spec=d.design;
 $('focus').selectedIndex=i;
 $('focus').style.color=shades[i];
 $('spec').textContent='臂厚 '+spec.arm[1]+' mm　·　吊耳厚 '+spec.cheeks[1]+' mm'+
   '　·　主轴 '+spec.pivot[0]+' 级 '+spec.pivot[1]+' mm　·　推杆销 '+spec.output[0]+' 级 '+spec.output[1]+' mm';
 $('events').replaceChildren();
 d.jump=[];
 for(const [text,val] of [['破坏前峰值',d.peak],['首处破坏前',d.loss],['单侧撕穿前',d.side]]){
   const jump=document.createElement('button');
   jump.innerHTML='<span>'+text+'</span><b>'+kn(val.force)+' kN</b><span>'+f(val.at,1)+' mm</span>';
   const target=val.sample==null?val.at:d.frames[val.sample][1];
   jump.title=val.sample==null?'跳至破坏前峰值':'跳至该事件后的第一张存储快照，行程 '+f(target,2)+' mm';
   jump.setAttribute('aria-label',text+' '+kn(val.force)+' 千牛，'+jump.title);
   jump.onclick=()=>{pause();setHead(target)};
   d.jump.push([val,jump,target]);$('events').append(jump);
 }
 for(const q of rigs){
   q.panel.classList.toggle('selected',q===d);
   q.pick.setAttribute('aria-pressed',String(q===d));
   q.panel.hidden=view.solo&&q!==d;
 }
 $('scene').classList.toggle('solo',view.solo);
 schedule();
}
function plot(){
 const canvas=$('plot'),r=canvas.getBoundingClientRect(),w=r.width,h=r.height;
 if(w<1||h<1)return;
 const dpr=Math.min(devicePixelRatio||1,2);
 const W=Math.round(w*dpr),H=Math.round(h*dpr);
 if(canvas.width!==W||canvas.height!==H){canvas.width=W;canvas.height=H}
 const c=canvas.getContext('2d');
 c.setTransform(dpr,0,0,dpr,0,0);c.clearRect(0,0,w,h);
 const left=27,right=w-14,bottom=h-23,top=10;
 const X=v=>left+Math.min(v,160)*(right-left)/160,Y=v=>bottom-v*(bottom-top)/16000;
 const line=(a,b,e,d,col,width=1)=>{c.strokeStyle=col;c.lineWidth=width;c.beginPath();c.moveTo(a,b);c.lineTo(e,d);c.stroke()};
 c.fillStyle='#a6bdcc';c.font=Math.max(11,Math.min(16,w/25))+'px Consolas, monospace';c.textAlign='right';c.textBaseline='middle';
 for(const y of [0,4000,8000,12000,16000]){
   line(left,Y(y),right,Y(y),'#2c4350');
   c.fillText(y/1000,left-7,Y(y));
 }
 c.textAlign='center';
 for(const x of [0,40,80,120,160])c.fillText(x,X(x),h-8);
 for(const q of [...rigs.filter(q=>q!==chosen()),chosen()]){
   c.beginPath();c.moveTo(left,bottom);c.strokeStyle=shades[q.index];c.lineWidth=q===chosen()?2:1.1;
   c.globalAlpha=q===chosen()?1:.36;
   q.foot.forEach((v,i)=>c.lineTo(X((i+1)*.1),Y(v)));c.stroke();
 }
 c.globalAlpha=1;
 line(X(view.h),top,X(view.h),bottom,'#f2f6fd',1.2);
 c.fillStyle=shades[view.selected];c.beginPath();c.arc(X(view.h),Y(measured(chosen().foot,view.h)),4.5,0,Math.PI*2);c.fill();
}
function seekGraph(e){
 const r=$('plot').getBoundingClientRect();pause();
 setHead(Math.round(1600*(e.clientX-r.left-27)/(r.width-41))*.1);
}
function draw(){
 const h=view.h;
 $('position').textContent=f(h,Math.abs(h*10-Math.round(h*10))<1.e-6?1:2)+' mm';
 $('head').setAttribute('aria-valuetext',$('position').textContent);
 const target=chosen();
 for(const q of rigs){
   const t=sampleAt(q,h);
   q.now=t;
   q.force.textContent=kn(measured(q.foot,h))+' kN';
   q.status.textContent=t.step>=q.side.step?'销孔单侧撕穿':t.gone?'局部破坏':h>0?'加载中':'起点';
   q.status.className=t.gone?'warm':'';
   q.mode.textContent=(t.exact<0?'插值':'快照 '+(t.exact+1))+' · 退出 '+t.gone;
   q.mode.title=t.gone+' 个实体单元已退出承载';
   if(!q.panel.hidden)q.visible=q.paint(q,t,view,Boolean(anim||drag));
 }
 const current=target.now;
 $('foot').textContent=kn(measured(target.foot,h));
 $('fork').textContent=kn(measured(target.fork,h));
 $('prev').disabled=h<1.e-7;
 $('next').disabled=h>=target.frames.at(-1)[1]-1.e-7;
 for(const [ev,btn,at] of target.jump){
   btn.classList.toggle('done',ev.step?current.step>=ev.step:h>=ev.at);
   btn.classList.toggle('on',Math.abs(h-at)<.0001);
 }
 const rough=current.exact<0?'相邻快照插值':'原始快照 '+(current.exact+1)+' / '+target.frames.length;
 const hint=h>160?'这是最后一个积分批次。力沿用 160 mm 的末段读数。':'事件行显示发生时的行程和事件前脚力。后两行跳至确认破坏的首张快照。';
 $('key').textContent=labels[target.key]+'　'+rough+'。'+hint;
 plot();
 fresh=false;
}
function schedule(){
 if(!rigs.length||dirty)return;
 dirty=requestAnimationFrame(()=>{dirty=0;draw()});
}
function pause(){
 if(anim)cancelAnimationFrame(anim);
 anim=0;stamp=null;$('play').textContent='▶ 播放';schedule();
}
function tick(t){
 if(stamp===null)stamp=t;
 view.h=clip(view.h+Math.min(110,t-stamp)*.001*Number($('speed').value),0,160);
 stamp=t;$('head').value=view.h;
 if(view.h>=160){pause();return}
 draw();anim=requestAnimationFrame(tick);
}
function reset(){
 view.yaw=view.wide?-34:-12;
 view.pitch=view.wide?11:5;
 view.zoom=1;schedule();
}
function jump(direction){
 pause();
 const keys=chosen().frames.map(v=>v[1]);
 const cmp=h=>direction>0?h>view.h+.00001:h<view.h-.00001;
 const t=(direction>0?keys:keys.reverse()).find(cmp);
 if(t!=null)setHead(t);
}
async function start(){
 if(!window.DecompressionStream)throw Error('请用可解码 gzip 的新版浏览器打开本地页面');
 rigs=await Promise.all(ids.map(read));
 for(const d of rigs){card(d);$('focus').add(new Option(labels[d.key],d.key))}
 $('focus').onchange=()=>select($('focus').selectedIndex);
 $('head').oninput=()=>{pause();setHead(+$('head').value)};
 $('plot').onpointerdown=e=>{if(e.button===0){$('plot').setPointerCapture(e.pointerId);seekGraph(e)}};
 $('plot').onpointermove=e=>{if($('plot').hasPointerCapture(e.pointerId))seekGraph(e)};
 $('prev').onclick=()=>jump(-1);$('next').onclick=()=>jump(1);
 $('zero').onclick=()=>{pause();setHead(0)};
 $('reset').onclick=reset;
 $('play').onclick=()=>{
   if(anim){pause();return}
   if(view.h>=160)setHead(0);
   stamp=null;anim=requestAnimationFrame(tick);$('play').textContent='Ⅱ 暂停';
 };
 document.addEventListener('visibilitychange',()=>{if(document.hidden)pause()});
 for(const id of controls)$(id).onclick=()=>{
   view[id]=!view[id];$(id).setAttribute('aria-pressed',String(view[id]));
   if(id==='wide')reset();
   if(id==='solo')select(view.selected);
   schedule();
 };
 select(0);
 new ResizeObserver(schedule).observe($('scene'));
 new ResizeObserver(schedule).observe($('plot'));
}
start().catch(e=>{$('key').textContent='打开失败。'+e.message;console.error(e)});
