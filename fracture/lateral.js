'use strict';
const $=k=>document.getElementById(k);
const raw=JSON.parse($('packet').textContent);
const keys=Object.keys(raw),names=['豆包','Qwen','DeepSeek','Kimi'];
const colors=['#73efcf','#ffbf72'];
const format=(x,p=2)=>Number(x.toFixed(p))===0?Math.abs(x).toFixed(p):x.toFixed(p);
const view={h:160,yaw:130,pitch:9,zoom:1.055,wide:true,hide:false,mesh:false,selected:3};
const widgets=[$('centre'),$('right')].map(el=>{
  const canvas=el.querySelector('canvas');
  return {canvas,render:painter(canvas),nodes:Object.fromEntries(
    ['force','status','state','degrees','shift','fork','limit div','needle'].map(k=>[k,el.querySelector('.'+k)]))};
});
let models=[],playing=false,moving=false,ready=false,drag=null,tickId=0,stamp=0,scheduled=0;
steel.push([253,213,53]);
async function decode(blob,kind){
  const input=Uint8Array.from(atob(blob),x=>x.charCodeAt(0));
  const stream=new Blob([input]).stream().pipeThrough(new DecompressionStream('gzip'));
  return new kind(await new Response(stream).arrayBuffer());
}
async function unpack(q){
  const [base,inc,fac,materials,deaths]=await Promise.all([decode(q.x,Float32Array),decode(q.dx,Int16Array),
     decode(q.faces,Int16Array),decode(q.parts,Uint8Array),decode(q.dead,Int32Array)]);
  if(inc.length!==(q.frames.length-1)*base.length||base.length!==q.vertices*3||
     materials.length!==q.cells||deaths.length!==q.cells||fac.length%6)throw Error('三维记录大小不符');
  // Private surface palette entry, separate from the count of solver elements.
  const part=new Uint8Array(q.cells+1),when=new Int32Array(q.cells+1);
  part.set(materials);part[q.cells]=7;when.set(deaths);
  for(const j of q.patch){
    if(fac[6*j+5]!==-1||deaths[fac[6*j+4]])throw Error('加载面不符');
    fac[6*j+4]=q.cells;
  }
  const states=[base],sum=new Int32Array(base.length);
  for(let i=0;i<inc.length;i+=base.length){
    const pos=new Float32Array(base.length);
    for(let j=0;j<base.length;j++){sum[j]+=inc[i+j];pos[j]=base[j]+sum[j]/100}
    states.push(pos);
  }
  const drop=deaths.filter(s=>s>0);
  for(const f of q.frames)if(f[2]!==drop.filter(s=>s<=f[0]).length)throw Error('退出步不符');
  return {...q,part,when,drop,fac,states,pos:new Float32Array(base.length)};
}
function sample(model,h){
  const f=model.frames;
  let idx=0;
  while(idx+2<f.length&&f[idx+1][1]<=h)idx++;
  const a=f[idx],b=f[idx+1],mix=clip((h-a[1])/(b[1]-a[1]),0,1);
  const step=a[0]+(b[0]-a[0])*mix;
  return {idx,mix,step,gone:model.drop.filter(s=>s<=step).length};
}
function signal(model,h){
  let first=0,stop=model.samples.length;
  while(first<stop){
    const j=(first+stop)>>1;
    if(model.samples[j][0]<=h)first=j+1;
    else stop=j;
  }
  const latest=first?model.samples[first-1]:[0,0,0,0,0,0];
  const k=Math.round(h*10)-1;
  const phase=h>=model.onset?(model.cut!=null&&h>=model.cut?'单侧撕穿':
                   model.loss!=null&&h>=model.loss?'局部破坏':'已触发软化'):h>0?'加载中':'初始位置';
  return {time:latest[1],at:latest[0],shift:latest[3],angle:latest[5],foot:k<0?0:model.foot[k],
          rod:k<0?0:model.fork[k],phase};
}
function statusText(i){
  const w=widgets[i],n=w.nodes,m=models[view.selected][i];
  const r=signal(m,view.h),s=sample(m,view.h);
  const shown=w.render(m,s,view,moving||playing);
  n.force.textContent=format(r.foot/1000)+' kN';
  n.fork.textContent=format(r.rod/1000);
  n.shift.textContent=format(r.shift);
  n.degrees.textContent=format(r.angle)+'°';
  n.needle.setAttribute('transform','rotate('+(-r.angle)+' 12 73)');
  n['limit div'].style.width=clip(r.angle/90*100,0,100)+'%';
  n.status.textContent=r.phase;
  n.status.className='status'+(s.gone?' loss':view.h>=m.onset?' damage':'');
  n.state.textContent='退出单元　'+s.gone;
  w.report={...r,...s,shown};
}
function plot(){
  const canvas=$('plot'),rect=canvas.getBoundingClientRect(),w=rect.width,h=rect.height;
  if(!w||!h)return;
  const scale=Math.min(devicePixelRatio,2);
  if(canvas.width!==Math.round(w*scale)||canvas.height!==Math.round(h*scale)){
    canvas.width=Math.round(w*scale);canvas.height=Math.round(h*scale);
  }
  const g=canvas.getContext('2d');
  g.setTransform(scale,0,0,scale,0,0);g.clearRect(0,0,w,h);
  const X=t=>28+t*(w-55)/160,Y=a=>h-22-a*(h-30)/90;
  const line=(x,y,x1,y1,col,width=1)=>{g.beginPath();g.moveTo(x,y);g.lineTo(x1,y1);g.strokeStyle=col;g.lineWidth=width;g.stroke()};
  g.textBaseline='middle';g.textAlign='right';g.font='13px Consolas, monospace';g.fillStyle='#a7c0d0';
  for(const y of [0,45,90]){
    line(28,Y(y),w-27,Y(y),'#314550');g.fillText(y+'°',23,Y(y));
  }
  g.textAlign='center';
  for(const x of [0,40,80,120,160])g.fillText(x+(x===160?' mm':''),X(x),h-8);
  const t=X(view.h);line(t,6,t,h-20,'#fff',1.3);
  models[view.selected].forEach((m,k)=>{
    g.strokeStyle=colors[k];g.lineWidth=2;g.beginPath();g.moveTo(X(0),Y(0));
    for(const a of m.samples)g.lineTo(X(a[0]),Y(a[5]));
    g.stroke();
    const r=widgets[k].report;
    g.fillStyle=colors[k];g.beginPath();g.arc(X(r.at),Y(r.angle),4.4,0,Math.PI*2);g.fill();
  });
}
function draw(){
  if(!ready)return;
  const h=view.h;
  $('head').textContent=format(h,1)+' mm';
  $('track').value=Math.round(h*10);
  $('track').setAttribute('aria-valuetext','压头行程 '+format(h,1)+' 毫米');
  $('assembly').textContent=names[view.selected]+'　/　压头行程　·　中网格';
  for(const [i,el] of [...$('family').children].entries())el.setAttribute('aria-pressed',i===view.selected);
  $('mesh').setAttribute('aria-pressed',view.mesh);
  statusText(0);statusText(1);plot();
  const a=widgets[0].report,b=widgets[1].report;
  if(a.at!==b.at)throw Error('行程没有对齐');
  $('stepTag').textContent='角度和侧移取自 '+format(b.at,3)+' mm';
  $('detail').textContent='倾角取受力区最大值。侧移从每次的起点算起。'+
    (b.angle>75?'受力面已接近侧转，加载器仍沿原方向推动。未撕穿不能当作安全。':
    '力取此前 1 mm 的均值，起步不足 1 mm 时取已有区间。');
}
function refresh(){
  if(!scheduled)scheduled=requestAnimationFrame(()=>{scheduled=0;draw()});
}
function seek(h){
  view.h=Math.round(clip(h,0,160)*10)/10;refresh();
}
function freeze(){
  playing=false;cancelAnimationFrame(tickId);$('play').textContent='播放';refresh();
}
function toggle(){
  if(!ready)return;
  if(playing){freeze();return}
  const start=view.h>=160?0:view.h;
  playing=true;$('play').textContent='暂停';stamp=performance.now();
  const tick=now=>{
    if(!playing)return;
    const h=start+160*(now-stamp)/(1000*Number($('duration').value));
    seek(h);
    if(h>=160){freeze();return}
    tickId=requestAnimationFrame(tick);
  };
  tickId=requestAnimationFrame(tick);
}
function select(i){
  freeze();view.selected=i;refresh();
}
function preset(y,p,z){
  view.yaw=y;view.pitch=p;view.zoom=z;refresh();
}
function jump(h){freeze();seek(h)}
function exportRows(){
  const [a,b]=models[view.selected];
  const rows=[['设计','工位','模拟时间 ms','压头 mm','加载区 x 位移 mm','额外侧移 mm','加载区 z 位移 mm','最大局部倾角 °']];
  for(const source of [a,b]){
    for(const [h,t,x,y,z,tilt] of source.samples)rows.push([names[view.selected],source.offset?'右偏 35 mm':'正踩',t,h,x,y,z,tilt]);
  }
  const link=document.createElement('a');
  link.href=URL.createObjectURL(new Blob(['\ufeff'+rows.map(row=>row.join(',')).join('\r\n')+'\r\n'],{type:'text/csv;charset=utf-8'}));
  link.download=keys[view.selected]+'-paired.csv';link.click();setTimeout(()=>URL.revokeObjectURL(link.href),1000);
}
function bind(){
  names.forEach((name,i)=>{
    const a=document.createElement('button');a.textContent=name;a.onclick=()=>select(i);$('family').append(a);
  });
  for(const {canvas} of widgets){
    canvas.onpointerdown=e=>{
      if(e.button!==0)return;drag={x:e.clientX,y:e.clientY,id:e.pointerId};canvas.setPointerCapture(e.pointerId);moving=true;
    };
    canvas.onpointermove=e=>{
      if(!drag||e.pointerId!==drag.id)return;
      view.yaw+=(e.clientX-drag.x)*.5;view.pitch=clip(view.pitch+(e.clientY-drag.y)*.5,-86,86);
      drag.x=e.clientX;drag.y=e.clientY;refresh();
    };
    canvas.onlostpointercapture=()=>{drag=null;moving=false;refresh()};
    canvas.onwheel=e=>{e.preventDefault();view.zoom=clip(view.zoom*Math.exp(-e.deltaY*.001),.65,2.65);refresh()};
    canvas.onkeydown=e=>{
      const [y,p]=({ArrowLeft:[-5,0],ArrowRight:[5,0],ArrowDown:[0,5],ArrowUp:[0,-5]})[e.key]||[];
      if(y==null)return;e.preventDefault();preset(view.yaw+y,clip(view.pitch+p,-86,86),view.zoom);
    };
  }
  $('play').onclick=toggle;$('duration').onchange=freeze;
  $('start').onclick=()=>jump(0);$('final').onclick=()=>jump(160);
  $('damage').onclick=()=>jump(Math.ceil(models[view.selected][1].onset*10)/10);
  $('tear').onclick=()=>jump(Math.ceil(models[view.selected][0].cut*10)/10);
  $('save').onclick=exportRows;
  $('front').onclick=()=>preset(90,0,1.05);$('angle').onclick=()=>preset(46,-18,1.05);
  $('side').onclick=()=>preset(8,-4,1.05);
  $('reset').onclick=()=>{view.mesh=false;preset(130,9,1.055)};
  $('mesh').onclick=()=>{view.mesh=!view.mesh;refresh()};
  $('track').oninput=e=>jump(e.target.value/10);
  $('plot').onclick=e=>{const r=$('plot').getBoundingClientRect();jump((e.clientX-r.left-28)*160/(r.width-55))};
  document.onkeydown=e=>{
    if(e.code==='Space'&&!['BUTTON','SELECT'].includes(e.target.tagName)){e.preventDefault();toggle()}
  };
  document.addEventListener('visibilitychange',()=>{if(document.hidden)freeze()});
  window.addEventListener('resize',refresh);
}
async function init(){
  for(const name of keys)models.push(await Promise.all(raw[name].map(unpack)));
  bind();ready=true;draw();
}
init().catch(e=>{$('failure').hidden=false;$('failure').textContent='本地数据读取失败。请用支持 gzip 解压的浏览器打开。'+e.message;throw e});
