'use strict';
const $=q=>document.getElementById(q);
const data=JSON.parse($('data').textContent),raw=data.cases,ids=Object.keys(raw);
const labels={doubao:'豆包',qwen:'Qwen',deepseek:'DeepSeek',kimi:'Kimi'};
const shades=['#87f1d4','#ffbf70','#9dc5ff','#e4a8ff'];
const controls=['solo','wide','hide','mesh'];
const view={t:data.start,h:0,wide:false,hide:true,mesh:true,solo:false,yaw:-12,pitch:5,zoom:1,selected:0};
let rigs=[],anim=0,stamp=null,dirty=0,drag=null,fresh=true;
const f=(n,p=2)=>n.toFixed(p),kn=n=>f(n/1000),chosen=()=>rigs[view.selected];
const command=t=>Math.min(20000,t>=12?200*(t-6):Math.max(0,100*(t-12/Math.PI*Math.sin(t*Math.PI/12))));
function inverse(value){
 let l=0,r=data.duration;
 for(let j=0;j<44;j++){let t=(l+r)/2;if(command(t)<value)l=t;else r=t}
 return (l+r)/2;
}
async function decoded(s,kind){
 const bytes=Uint8Array.from(atob(s),ch=>ch.charCodeAt(0));
 const stream=new Blob([bytes]).stream().pipeThrough(new DecompressionStream('gzip'));
 return new kind(await new Response(stream).arrayBuffer());
}
async function read(key,index){
 const source=raw[key];
 const [x,delta,fac,part,when]=await Promise.all([
   decoded(source.x,Float32Array),decoded(source.delta,Int16Array),decoded(source.faces,Int16Array),
   decoded(source.parts,Uint8Array),decoded(source.dead,Int32Array)]);
 const n=x.length/3,b=source.z.length-1,prefix=source.first_batches||b;
 const tail=source.tail?await decoded(source.tail,Int32Array):new Int32Array();
 if(delta.length!==n*prefix*3||tail.length!==3*n*(b-prefix)||part.length!==8424||part.length!==when.length)throw Error('表面数据不匹配');
 // Decode in place to 0.01 mm absolute displacements to limit memory on phones.
 for(let axis=0;axis<3;axis++)for(let k=1;k<prefix;k++){
   const a=(axis*prefix+k)*n;
   for(let j=0;j<n;j++){
     const dx=delta[a+j]+delta[a+j-n];
     if(Math.abs(dx)>32767)throw Error('位移越界');
     delta[a+j]=dx;
   }
 }
 const drop=when.filter(v=>v>0);
 const d={...source,key,index,x,n,b,delta,tail,prefix,fac,part,when,drop,cursor:-1,
     states:[new Float32Array(x.length),new Float32Array(x.length)],pos:new Float32Array(x.length)};
 return d;
}
function sample(d,t){
 const live=Math.min(d.end,t);
 const step=live/d.dt;
 const loc=clip(step/d.batch,0,d.b);
 const i=Math.min(Math.floor(loc),d.b-1);
 const mix=loc-i;
 const h=d.z[i]+mix*(d.z[i+1]-d.z[i]);
 let gone=0;
 for(const k of d.drop)if(k<=step+1.e-7)gone++;
 return {step:step+1.e-7,idx:0,frame:i,mix,gone,h,live,finished:t>=d.end-1.e-8};
}
function project(d,q){
 if(q.frame!==d.cursor){
   d.cursor=q.frame;
   for(let k=0;k<2;k++){
     const offset=d.cursor+k-1,dest=d.states[k];
     if(offset<0){dest.set(d.x);continue}
     if(offset>=d.prefix){
       const start=(offset-d.prefix)*d.x.length;
       for(let i=0;i<dest.length;i++)dest[i]=d.x[i]+.01*d.tail[start+i];
       continue;
     }
     for(let axis=0;axis<3;axis++){
       const base=(axis*d.prefix+offset)*d.n;
       for(let i=0;i<d.n;i++){
         const j=i*3+axis;
         dest[j]=d.x[j]+.01*d.delta[base+i];
       }
     }
   }
 }
 const late=clip((q.h-143)/157,0,1);
 const h=view.wide?q.h:q.h+220*late;
 const zoom=view.zoom/(1+(view.wide?.18:.62)*late);
 return d.paint(d,q,{...view,h,zoom},Boolean(anim||drag));
}
/*PANEL*/
function reset(){
 view.yaw=view.wide?-34:-12;view.pitch=view.wide?11:5;view.zoom=1;schedule();
}
function move(t){view.t=clip(t,0,data.duration);$('head').value=view.t;schedule()}
function seek(t){pause();move(t)}
function select(i){
 view.selected=i;
 const d=chosen();
 $('focus').selectedIndex=i;
 $('focus').style.color=shades[i];
 $('events').replaceChildren();d.jump=[];
 const points=[['首次局部破坏',d.loss],['孔边撕穿',d.side]];
 if(data.extended)points.push(['确认销脱出',d.release]);
 points.push(['整臂中断',d.span]);
 for(const [text,event] of points){
   const row=document.createElement('button');
   row.disabled=!event;
   row.innerHTML='<span>'+text+'</span><b>'+(event?kn(event.n)+' kN':'—')+'</b><span>'+
    (event?f(event.t)+' ms':d.censored?'中止':'未测到')+'</span>';
   if(event){
     row.onclick=()=>{
       if(event===d.release&&view.hide)$('hide').click();
       seek(event.t)
     };
     row.title=event===d.release?'首张有连续分离证据的快照':'跳至该事件的实际积分步';
   }
   $('events').append(row);d.jump.push([event,row]);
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
 const dpr=Math.min(2,devicePixelRatio||1),W=Math.round(w*dpr),H=Math.round(h*dpr);
 if(canvas.width!==W||canvas.height!==H){canvas.width=W;canvas.height=H}
 const c=canvas.getContext('2d');
 c.setTransform(dpr,0,0,dpr,0,0);c.clearRect(0,0,w,h);
 const left=33,right=w-15,bottom=h-23,top=11;
 const range=data.extended?320:160;
 const X=n=>left+n/20000*(right-left),Y=y=>bottom-y*(bottom-top)/range;
 const line=(a,b,e,d,col,width=1)=>{c.strokeStyle=col;c.lineWidth=width;c.beginPath();c.moveTo(a,b);c.lineTo(e,d);c.stroke()};
 c.fillStyle='#a6bdcc';c.font=Math.max(11,Math.min(16,w/25))+'px Consolas, monospace';c.textAlign='right';c.textBaseline='middle';
 for(const y of [0,range/4,range/2,3*range/4,range]){
    line(left,Y(y),right,Y(y),'#2c4350');c.fillText(y,left-7,Y(y));
 }
 c.textAlign='center';
 for(const n of [0,5,10,15,20])c.fillText(n,X(n*1000),h-8);
 c.save();c.beginPath();c.rect(left,top-3,right-left+2,bottom-top+6);c.clip();
 for(const d of [...rigs.filter(q=>q!==chosen()),chosen()]){
   c.strokeStyle=shades[d.index];c.lineWidth=d===chosen()?2:1.2;c.globalAlpha=d===chosen()?1:.42;
   c.beginPath();c.moveTo(X(0),Y(0));
   for(let j=1;j<d.z.length;j++){
     const t=j*d.batch*d.dt;
     if(t>=d.end)break;
     c.lineTo(X(command(t)),Y(d.z[j]));
   }
   c.lineTo(X(command(d.end)),Y(sample(d,d.end).h));c.stroke();
 }
 c.restore();
 const point=chosen().now,x=X(command(point.live));
 line(x,top,x,bottom,'#f2f6fd',1.2);
 c.fillStyle=shades[view.selected];c.beginPath();c.arc(x,Y(point.h),4.5,0,Math.PI*2);c.fill();
}
function seekGraph(e){
 const r=$('plot').getBoundingClientRect();
 seek(inverse(clip((e.clientX-r.left-33)/(r.width-48),0,1)*20000));
}
function draw(){
 const t=view.t;
 $('position').textContent=kn(command(t))+' kN';
 $('time').textContent=f(t)+' ms';
 $('head').setAttribute('aria-valuetext',$('position').textContent+' '+$('time').textContent);
 const target=chosen();
 for(const d of rigs){
   const q=d.now=sample(d,t);
   d.force.textContent=f(q.h,1)+' mm';
   const reached=ev=>ev&&q.live+1.e-8>=ev.t;
   const state=reached(d.span)?'整臂中断':reached(d.free)?'踏面脱离':reached(d.release)?'推杆销已脱出':reached(d.side)?'孔边单侧撕穿':
       q.gone?'局部破坏':reached(d.damage)?'材料已触发损伤':q.live>0?'加载中':'起点';
   d.status.textContent=q.finished&&d.censored?'计算中止':q.finished&&state==='加载中'?'未见破坏':state;
   d.status.className=q.gone||q.finished&&d.censored?'warm':'';
   d.mode.textContent=q.finished?'停在 '+kn(command(q.live))+' kN':'退出 '+q.gone;
   if(!d.panel.hidden)d.visible=project(d,q);
 }
 $('shoe').textContent=f(target.now.h);
 $('end').textContent=f(target.end);
 $('prev').disabled=t<=1.e-8;
 $('next').disabled=t>=target.end-1.e-8;
 for(const [event,row] of target.jump){
   row.classList.toggle('done',!!event&&event.t<=t+1.e-8);
   row.classList.toggle('on',!!event&&Math.abs(event.t-t)<1.e-6);
 }
 const description=target.now.finished?target.stop+'，显示末态。':'时间同步，退出数指已失效单元数。';
 const first=target.release,cert=first&&target.now.live+1.e-8>=first.t;
 $('key').textContent=labels[target.key]+'　'+(cert?
   '首次确认时踏面位移 '+f(first.shoe)+' mm，间距下界 '+f(first.lower)+' mm。':
   description+'材料断裂参数未经实测。');
 plot();fresh=false;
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
 if(stamp==null)stamp=t;
 view.t=Math.min(view.t+Math.min(120,t-stamp)*.001*Number($('speed').value),data.duration);
 stamp=t;$('head').value=view.t;
 if(view.t>=data.duration){pause();return}
 draw();anim=requestAnimationFrame(tick);
}
function jump(dir){
 const d=chosen(),dt=d.dt*d.batch;
 const u=dir>0?(Math.floor(view.t/dt+1.e-7)+1)*dt:(Math.ceil(view.t/dt-1.e-7)-1)*dt;
 seek(Math.min(d.end,u));
}
async function start(){
 if(!window.DecompressionStream)throw Error('请用可解码 gzip 的新版浏览器打开本地页面');
 rigs=await Promise.all(ids.map(read));
 for(const d of rigs){card(d);$('focus').add(new Option(labels[d.key],d.key))}
 $('head').max=data.duration;
 $('limit').textContent=data.extended?'300':'160';
 $('exitNote').hidden=!data.extended;
 for(let k=0;k<=4;k++){
   const txt=document.createElement('span');
   txt.textContent=f(data.duration*k/4,k===0?0:1)+(k===4?' ms':'');$('ticks').append(txt);
 }
 $('focus').onchange=()=>select($('focus').selectedIndex);
 $('head').oninput=()=>seek(+$('head').value);
 $('head').onkeydown=e=>{
   if(!['ArrowRight','ArrowLeft','ArrowUp','ArrowDown'].includes(e.key))return;
   e.preventDefault();seek(view.t+(e.key==='ArrowRight'||e.key==='ArrowUp'?.1:-.1));
 };
 $('plot').onpointerdown=e=>{if(e.button===0){$('plot').setPointerCapture(e.pointerId);seekGraph(e)}};
 $('plot').onpointermove=e=>{if($('plot').hasPointerCapture(e.pointerId))seekGraph(e)};
 for(const b of document.querySelectorAll('#onset button')){
   const n=+b.dataset.n;
   b.disabled=command(data.duration)<n;
   b.onclick=()=>seek(inverse(n));
 }
 $('prev').onclick=()=>jump(-1);$('next').onclick=()=>jump(1);
 $('zero').onclick=()=>seek(0);$('reset').onclick=reset;
 $('play').onclick=()=>{
   if(anim){pause();return}
   if(view.t>=data.duration)move(0);
   stamp=null;anim=requestAnimationFrame(tick);$('play').textContent='Ⅱ 暂停';
 };
 document.addEventListener('visibilitychange',()=>{if(document.hidden)pause()});
 for(const id of controls){
   $(id).setAttribute('aria-pressed',String(view[id]));
   $(id).onclick=()=>{
     view[id]=!view[id];$(id).setAttribute('aria-pressed',String(view[id]));
     if(id==='wide')reset();
     if(id==='solo')select(view.selected);
     schedule();
   };
 }
 select(data.selected);move(view.t);
 new ResizeObserver(schedule).observe($('scene'));
 new ResizeObserver(schedule).observe($('plot'));
}
start().catch(e=>{$('key').textContent='打开失败。'+e.message;console.error(e)});
