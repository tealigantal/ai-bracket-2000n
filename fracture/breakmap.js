'use strict';
const $=s=>document.querySelector(s);
const db=JSON.parse($('#trials').textContent);
const {low,high,div,still}=db;
const names=['踏板臂','踏面','左支架','右支架','转轴','推杆销'];
const heavy=['粗网格','中网格','细网格'];
const ui={ready:false,seq:0,name:2,tick:still,mode:2,mesh:true,only:false,mark:false,hide:false,
          yaw:24,pitch:10,zoom:1,playing:false};
const range=$('#head');
range.min=low;range.max=high;range.step=1;range.value=still;
const cards=Array.from({length:3},(_,k)=>{
  const block=$('#card').content.firstElementChild.cloneNode(true);
  $('.group').appendChild(block);
  const pick=s=>block.querySelector(s),canvas=pick('canvas');
  canvas.setAttribute('aria-label',heavy[k]+'三维模型，聚焦后可按方向键旋转或按加减键缩放');
  return {block,pick,canvas,render:painter(canvas),k};
});
const flag=(el,v)=>el.setAttribute('aria-pressed',String(v));
const setNav=(group,n)=>[...document.querySelectorAll(group+' button')].forEach((b,j)=>flag(b,j===n));
function err(e){ui.ready=false;stop();$('#err').hidden=false;$('#err').textContent='读取停止，请使用支持 gzip 解压的新版浏览器。'+String(e)}
async function unpack(data,T){
  const bytes=Uint8Array.from(atob(data),v=>v.charCodeAt(0));
  const stream=new Blob([bytes]).stream().pipeThrough(new DecompressionStream('gzip'));
  return new T(await new Response(stream).arrayBuffer());
}
async function decode(src){
  const [base,part,fac,ids,when,shaft,pivot,raw]=await Promise.all([
    unpack(src.base,Float32Array),unpack(src.part,Uint8Array),unpack(src.faces,Int16Array),
    unpack(src.ids,Int16Array),unpack(src.when,Int32Array),unpack(src.shaft,Int16Array),
    unpack(src.pivot,Int16Array),unpack(src.motion,Int16Array)
  ]);
  const stride=src.n,n=src.steps.length;
  if(raw.length!==3*stride*n||base.length!==3*stride||fac.length%6||part.length!==src.cells||
     when.length!==src.cells||src.values.length!==high-low+1)throw Error('数据长度异常');
  const frames=Array.from({length:n},()=>new Float32Array(base.length));
  for(let axis=0;axis<3;axis++){
    const total=new Int32Array(stride);
    for(let j=0;j<n;j++){
      const offset=(axis*n+j)*stride,frame=frames[j];
      for(let i=0;i<stride;i++){
        total[i]+=raw[offset+i];
        frame[i*3+axis]=base[i*3+axis]+total[i]*db.unit;
      }
    }
  }
  const vert=new Float32Array(ids.length*3),pos=new Float32Array(vert.length);
  return {src,base,part,fac,ids,when,shaft,pivot,frames,vert,pos,debris:new Int32Array(part.length),red:new Uint8Array(part.length).fill(6),
          hidden:fac.filter((v,i)=>part[fac[i-i%6+4]]!==5),
          isolated:fac.filter((v,i)=>src.focus&&part[fac[i-i%6+4]]===src.focus.part)};
}
function pose(d,mm){
  const h=d.src.times;
  let i=0;
  while(i<h.length-2&&h[i+1]<mm)i++;
  const f=(mm-h[i])/(h[i+1]-h[i]);
  if(!(0<=f&&f<=1))throw Error('行程超出三维证据范围');
  const a=d.frames[i],b=d.frames[i+1];
  return (id,k)=>{
    const t=3*id+k;
    return ui.mark?d.base[t]:a[t]+(b[t]-a[t])*f
  };
}
function centre(lookup,list){
  const v=[0,0,0];
  for(const i of list)for(let k=0;k<3;k++)v[k]+=lookup(i,k)/list.length;
  return v;
}
function project(c,quick){
  const d=c.data,t=ui.tick,mm=t/div,row=d.src.values[t-low];
  const xyz=pose(d,mm);
  let aim,scale;
  if(ui.mode===0){
    aim=ui.mark?[115,0,0]:[70,0,70];scale=ui.mark?1.00:1.10;
  }else if(ui.mode===1){
    const pivot=centre(xyz,d.pivot);
    aim=[-51+.5*pivot[0],0,.5*pivot[2]];scale=2.70;
  }else if(ui.mode===2){
    aim=centre(xyz,d.shaft);scale=6.6;
  }else{
    const follow=d.src.focus;
    aim=follow?centre(xyz,follow.nodes):centre(xyz,d.shaft);
    scale=8.2;
  }
  const off=[115-aim[0],-aim[1],-5-aim[2]];
  for(let i=0;i<d.ids.length;i++)for(let a=0;a<3;a++){
    d.vert[3*i+a]=xyz(d.ids[i],a)+off[a];
  }
  const count=[0,0,0,0,0,0];
  for(let i=0;i<d.part.length;i++){
    const out=d.when[i]>0&&d.when[i]<=t;
    if(out)count[d.part[i]]++;
    d.debris[i]=out?0:1
  }
  if(count.some((v,k)=>v!==row[4+k]))throw Error('退出事件错位');
  const draw={fac:ui.only?d.isolated:ui.hide?d.hidden:d.fac,pos:d.pos,part:d.part,when:d.when,states:[d.vert,d.vert]};
  const camera={wide:true,h:0,zoom:scale*ui.zoom,yaw:ui.yaw,pitch:ui.pitch,hide:false,mesh:ui.mesh};
  c.last=c.render(draw,{idx:0,mix:0,step:ui.mark?0:t},camera,quick);
  c.ghostFaces=0;
  // Invert the live/dead mask to expose the exact exterior of the set of deleted cells.
  // Draw in reference coordinates only. Even a wholly internal void will be visible.
  if(ui.mark&&c.last){
    const a=c.canvas,ctx=a.getContext('2d'),sheet=c.sheet??=document.createElement('canvas');
    sheet.width=a.width;sheet.height=a.height;
    sheet.getContext('2d').drawImage(a,0,0);
    const cells=c.render({...draw,part:d.red,when:d.debris},{idx:0,mix:0,step:1},camera,quick);
    c.ghostFaces=cells.faces;
    ctx.save();ctx.globalCompositeOperation='destination-over';
    ctx.globalAlpha=c.ghostFaces?.37:1;ctx.drawImage(sheet,0,0);ctx.restore();
  }
  c.aim=aim;
  const r=x=>Math.abs(x)<5?'0.00':(x/1000).toFixed(2);
  c.pick('.footforce dd').textContent=r(row[2]);
  c.pick('.rodforce dd').textContent=r(row[3]);
  c.pick('.shoe dd').textContent=row[1].toFixed(2);
  c.pick('.tick').setAttribute('transform','translate('+sx(t-low)+' 0)');
  const circles=c.block.querySelectorAll('circle');
  circles[0].setAttribute('cy',sy(row[3]));
  circles[1].setAttribute('cy',sy(row[2]));
  let out=count.map((v,k)=>v?names[k]+' '+v:'').filter(Boolean);
  const lost=count.reduce((a,b)=>a+b,0)>0;
  const id=d.src.focus,style=ui.mark?'原始位置透视':'加载变形';
  const tag=ui.mode===3&&id?'  ·  '+(lost?'':'尚未失效  ')+names[id.part]+' #'+id.eid:'';
  c.pick('.tag').textContent=style+tag+(ui.only?'  ·  单件':ui.hide?'  ·  销已隐藏':'');
  c.pick('.loss strong').textContent=lost?'失效单元　'+out.join('  ·  '):'尚无单元退出承载';
  c.pick('.loss strong').style.color=lost?'var(--red)':'var(--muted)';
  c.pick('.loss p').textContent=lost?'首次失效在'+names[id.part]+'，压头走到 '+
       d.src.first[id.part].toFixed(2)+' mm':'只计已发生的退出事件';
}
function display(quick=false){
  if(!ui.ready)return;
  const mm=(ui.tick/div).toFixed(1);
  range.value=ui.tick;range.setAttribute('aria-valuetext',mm+' 毫米');
  $('#pos').textContent=mm;
  $('#red').textContent=ui.mark?'失效单元的原始位置，含内部':'退出单元留下的新表面';
  for(const c of cards)project(c,quick);
  const part=cards.map(c=>c.data.src.values[ui.tick-low].slice(4).map((x,i)=>x?names[i]:'').filter(Boolean));
  let text;
  if(ui.name===2){
    text='失效位置随网格改变。'+part.map((v,i)=>'G'+(i+1)+(v.length?' 在'+v.join('、'):' 尚未失效')).join('，')+'。';
  }else{
    text=part.every(v=>v.length===1&&v[0]===names[0])?'三档网格的失效单元都在踏板臂上。':'观察各部分单元退出的位置。';
  }
  $('#note').textContent=db.labels[ui.name]+'  ·  '+text+' 三档共用 '+(bottom/1000).toFixed(0)+' 至 '+
        (topN/1000).toFixed(0)+' kN 纵轴。读数为最近 1 mm 均值，失效单元数不能用来排名。';
}
let topN,bottom;
const sx=i=>420*i/(high-low),sy=y=>68-(y-bottom)*64/(topN-bottom);
function graph(c){
  const v=c.data.src.values;
  for(const [cls,k] of [['footcurve',2],['rodcurve',3]]){
    c.pick('.'+cls).setAttribute('d',v.map((r,i)=>(i?'L':'M')+sx(i).toFixed(2)+' '+sy(r[k]).toFixed(2)).join(' '));
  }
  for(const a of ['y1','y2'])c.pick('.zero').setAttribute(a,sy(0));
}
let animation;
function stop(){
  ui.playing=false;cancelAnimationFrame(animation);
  $('#play').textContent='播放';$('#play').setAttribute('aria-label','沿压头行程播放');
}
function setTick(t){
  stop();ui.tick=clip(Math.round(t),low,high);display()
}
function play(){
  if(!ui.ready)return;
  if(ui.playing){stop();display();return}
  if(ui.tick>=high)ui.tick=low;
  ui.playing=true;
  $('#play').textContent='暂停';$('#play').setAttribute('aria-label','暂停');
  const from=ui.tick;
  let start;
  function move(now){
    if(!ui.playing)return;
    // A refresh timestamp can precede the play event that scheduled it.
    // Start on the first presented frame and never rewind an active run.
    if(start===undefined)start=now;
    ui.tick=clip(from+Math.round((now-start)*.06),ui.tick,high);
    display(true);
    if(ui.tick<high)animation=requestAnimationFrame(move);
    else {stop();display()}
  }
  animation=requestAnimationFrame(move)
}
function mode(i){
  if(i!==3){ui.only=false;flag($('#only'),false)}
  ui.mode=i;ui.zoom=1;ui.yaw=[20,36,24,31][i];ui.pitch=[-11,-20,10,-13][i];
  setNav('#view',i);display()
}
function reset(){
  stop();ui.mark=ui.hide=ui.only=false;ui.mesh=true;flag($('#only'),false);
  flag($('#mark'),false);flag($('#shaft'),false);flag($('#wire'),true);
  ui.tick=still;mode(2)
}
async function choose(j){
  stop();ui.ready=false;
  const seq=++ui.seq;
  // Retain the previous model and label together until every new grid is decoded.
  $('nav').setAttribute('aria-busy','true');
  const models=await Promise.all(db.trials.slice(3*j,3*j+3).map(decode));
  if(seq!==ui.seq)return;
  ui.name=j;setNav('nav',j);$('nav').removeAttribute('aria-busy');
  const values=models.flatMap(d=>d.src.values.flatMap(r=>r.slice(2,4)));
  bottom=Math.min(0,Math.floor(Math.min(...values)/1000)*1000);
  topN=Math.max(1000,Math.ceil(Math.max(...values)/1000)*1000);
  cards.forEach((c,i)=>{
    c.data=models[i];
    c.pick('h2').innerHTML='<b>G'+c.data.src.grid+'</b>'+heavy[i];
    c.pick('.cap span').textContent=c.data.src.cells.toLocaleString('en-US')+' 个单元';
    graph(c);
  });
  $('#err').hidden=true;ui.ready=true;display()
}
for(const [i,name] of db.labels.entries()){
  const b=document.createElement('button');
  b.textContent=name;b.onclick=()=>choose(i).catch(err);$('nav').append(b)
}
[...document.querySelectorAll('#view button')].forEach((b,i)=>b.onclick=()=>mode(i));
for(const [key,sel] of [['only','#only'],['mark','#mark'],['hide','#shaft'],['mesh','#wire']]){
  $(sel).onclick=()=>{
    ui[key]=!ui[key];flag($(sel),ui[key]);
    if(ui.only&&key==='only'){ui.hide=false;flag($('#shaft'),false);mode(3);return}
    if(ui.hide&&key==='hide'){ui.only=false;flag($('#only'),false)}
    display()
  }
}
range.oninput=()=>{stop();ui.tick=Number(range.value);display(true)};
range.onchange=()=>display();
$('#play').onclick=play;
$('#still').onclick=()=>setTick(still);
$('#reset').onclick=reset;
let settle;
function quick(){
  clearTimeout(settle);display(true);settle=setTimeout(()=>display(),110)
}
for(const c of cards){
  const a=c.canvas;
  let last;
  a.onpointerdown=e=>{a.setPointerCapture(e.pointerId);last=[e.clientX,e.clientY]};
  a.onpointermove=e=>{
    if(!last||!a.hasPointerCapture(e.pointerId))return;
    ui.yaw+=(e.clientX-last[0])*.56;ui.pitch=clip(ui.pitch+(e.clientY-last[1])*.5,-89,89);
    last=[e.clientX,e.clientY];quick()
  };
  a.onlostpointercapture=()=>{last=null;display()};
  a.ondblclick=()=>mode(ui.mode);
  a.addEventListener('wheel',e=>{
    e.preventDefault();ui.zoom=clip(ui.zoom*Math.exp(-.0015*e.deltaY),.35,5);quick()
  },{passive:false});
  a.onkeydown=e=>{
    if(e.key==='ArrowLeft')ui.yaw-=6;
    else if(e.key==='ArrowRight')ui.yaw+=6;
    else if(e.key==='ArrowUp')ui.pitch=clip(ui.pitch-6,-89,89);
    else if(e.key==='ArrowDown')ui.pitch=clip(ui.pitch+6,-89,89);
    else if(e.key==='='||e.key==='+')ui.zoom=Math.min(5,ui.zoom*1.12);
    else if(e.key==='-')ui.zoom=Math.max(.35,ui.zoom/1.12);
    else if(e.key==='Home')mode(ui.mode);
    else return;
    e.preventDefault();display()
  };
}
window.addEventListener('resize',quick);
document.addEventListener('visibilitychange',()=>{if(document.hidden)stop()});
mode(2);choose(ui.name).catch(err);
