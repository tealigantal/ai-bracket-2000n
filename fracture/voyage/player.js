'use strict';
const $=id=>document.getElementById(id);
const data=JSON.parse($('payload').textContent);
const {fps,n,head,cases,titles,rail,files}=data,last=n-1;
const video=$('video'),seek=$('seek');
const ui={f:0,chosen:0,follow:true,whole:false,mesh:true,ready:false,playing:false,clip:null,
  anchor:0,clock:0,raf:0,decoded:0,token:0,source:null,graphWidth:0,busy:false,pending:-1};
const labels=['加载中','失效前峰值','局部破坏','单侧撕穿','整销脱开'];
const explanations=[
  '还没有单元退出承载。金色的推杆销把踏板臂受到的力传向输出端。',
  '已到过首个单元失效前的阻力峰值。销孔尚未撕穿。',
  '已有单元退出承载，暂未形成孔壁到外缘的贯穿裂口。',
  '孔壁到一侧外缘已撕穿，另一侧仍相连。不能凭反力下降认定销已脱开。',
  '整根推杆销已与踏板臂分开，整条踏板臂仍相连。'
];
const clamp=(x,a,b)=>Math.min(b,Math.max(a,x));
const F=(v,p=2)=>v.toFixed(p);
const pad=(v,k=2)=>String(v).padStart(k,'0');
const time=(f,precise=true)=>pad(Math.floor(f/fps/60))+':'+pad(Math.floor(f/fps)%60)+(precise?':'+pad(f%fps):'');
const showForce=raw=>Math.abs(raw)<5000?'0.00':F(raw/1e6);
const note=t=>$('origin').textContent=t;
const set=(id,content)=>{const x=$(id);if(x.textContent!==content)x.textContent=content};
const rgb=['#a5bfce','#738994','#47606e','#47606e','#4eb9aa','#ffa84e'];
const views=[];
async function array(s,type){
 const src=Uint8Array.from(atob(s),v=>v.charCodeAt(0));
 const stream=new Blob([src]).stream().pipeThrough(new DecompressionStream('gzip'));
 return new type(await new Response(stream).arrayBuffer());
}
async function unpack(model){
 const [base,faces,motion,death]=await Promise.all([array(model.initial,Float32Array),
   array(model.face,Uint16Array),array(model.motion,Int16Array),array(model.death,Int32Array)]);
 const m=base.length;
 if(m!==model.nodes*2||faces.length!==model.nfaces*6||death.length!==8424||
    motion.length!==m*(model.steps.length-1))throw Error('几何数据长度有误');
 const pos=new Int32Array(m*model.steps.length);
 for(let i=m;i<pos.length;i++)pos[i]=pos[i-m]+motion[i-m];
 const by=Array.from({length:6},()=>[]);
 for(let k=0;k<faces.length;k+=6)by[faces[k+1]].push(k);
 return {...model,m,base,faces,pos,death,by};
}
function canvasGrid(canvas){
 const r=canvas.getBoundingClientRect(),k=Math.min(devicePixelRatio||1,2);
 const w=Math.max(1,Math.round(r.width)),h=Math.max(1,Math.round(r.height));
 if(canvas.width!==Math.round(w*k)||canvas.height!==Math.round(h*k)){
   canvas.width=Math.round(w*k);canvas.height=Math.round(h*k)
 }
 const ctx=canvas.getContext('2d');
 ctx.setTransform(k,0,0,k,0,0);ctx.clearRect(0,0,w,h);
 return {ctx,w,h,k};
}
function interval(a,t){
 let l=0,r=a.length-1;
 while(r>l+1){let q=(l+r)>>1;if(a[q]<=t)l=q;else r=q}
 return l;
}
function picture(canvas,m,f,proof=null){
 const {ctx:c,w,h}=canvasGrid(canvas);
 if(w<2||h<2)return;
 const step=proof?proof.step:m.series[f][4],u=proof?proof.h:head[f];
 let j=proof?Math.min(m.steps.length-2,proof.i):interval(m.steps,step);
 const a=clamp((step-m.steps[j])/(m.steps[j+1]-m.steps[j]),0,1);
 const wide=!proof&&ui.whole,q=clamp((u-94)/206,0,1);
 const zc=wide?133:28*q,xc=wide?150:75-8*q;
 const scale=wide?Math.min(h/372,w/380):Math.min(h/(41+33*q),w/(59+50*q));
 const X=z=>w*.5+(z-zc)*scale,Y=x=>h*.5+(x-xc)*scale;
 const px=new Float32Array(m.m);
 for(let i=0;i<m.m;i+=2){
   const b=m.m*j+i;
   px[i]=X(m.base[i+1]+.01*(m.pos[b+1]+a*(m.pos[b+m.m+1]-m.pos[b+1])));
   px[i+1]=Y(m.base[i]+.01*(m.pos[b]+a*(m.pos[b+m.m]-m.pos[b])));
 }
 const grid=wide?50:10;
 c.beginPath();
 for(let s=-100;s<=380;s+=grid){
   c.moveTo(X(s),0);c.lineTo(X(s),h);
   c.moveTo(0,Y(s));c.lineTo(w,Y(s));
 }
 c.strokeStyle='#57748226';c.lineWidth=.6;c.stroke();
 const ids=m.faces;
 for(const k of [1,0,4,5]){
   const shade=c.createLinearGradient(0,0,w,w*.2);
   const metal=k===0,shaft=k===5;
   if(metal){
     shade.addColorStop(0,'#435666');shade.addColorStop(.4,'#a3bccc');
     shade.addColorStop(.52,'#c1d1d8');shade.addColorStop(.79,'#617f95');shade.addColorStop(1,'#344954');
   }else if(shaft){
     shade.addColorStop(0,'#ac5e24');shade.addColorStop(.38,'#ffbd63');shade.addColorStop(1,'#db742f');
   }else{shade.addColorStop(0,rgb[k]);shade.addColorStop(1,rgb[k])}
   c.fillStyle=shade;c.lineWidth=ui.mesh&&!wide?.62:.52;
   c.strokeStyle=ui.mesh&&!wide?(shaft?'#824115a3':'#293f51cc'):shade;
   c.beginPath();
   for(const off of m.by[k]){
     const gone=m.death[ids[off]];
     if(gone>0&&gone<=step)continue;
     let i0=2*ids[off+2],i1=2*ids[off+3],i2=2*ids[off+4],i3=2*ids[off+5];
     const x0=px[i0],x1=px[i1],x2=px[i2],x3=px[i3];
     const y0=px[i0+1],y1=px[i1+1],y2=px[i2+1],y3=px[i3+1];
     if(Math.max(x0,x1,x2,x3)<0||Math.min(x0,x1,x2,x3)>w||
        Math.max(y0,y1,y2,y3)<0||Math.min(y0,y1,y2,y3)>h)continue;
     c.moveTo(x0,y0);c.lineTo(x1,y1);c.lineTo(x2,y2);c.lineTo(x3,y3);c.closePath();
   }
   c.fill();c.stroke()
 }
 if(proof){
   const [nx,nz]=proof.n,v=proof.plane/(nx*nx+nz*nz);
   c.beginPath();c.moveTo(X(nz*v+nx*600),Y(nx*v-nz*600));c.lineTo(X(nz*v-nx*600),Y(nx*v+nz*600));
   c.lineWidth=5;c.strokeStyle='#09161c';c.stroke();
   c.setLineDash([10,5]);c.lineWidth=2.4;c.strokeStyle='#72ffdc';c.stroke();c.setLineDash([])
 }
 const mm=wide?50:10;
 if(w>172&&h>122){
   const b=mm*scale;
   c.beginPath();c.moveTo(12,h-14);c.lineTo(12,h-10);c.lineTo(12+b,h-10);c.lineTo(12+b,h-14);
   c.lineWidth=3;c.strokeStyle='#06131a';c.stroke();c.lineWidth=1.3;c.strokeStyle='#d6eaed';c.stroke();
   c.font='11px Consolas, monospace';c.fillStyle='#e1f4f8';c.strokeStyle='#0d1920';c.lineWidth=3;
   c.strokeText(mm+' mm',11,h-18);c.fillText(mm+' mm',11,h-18)
 }
}
function station(node,i){
 const b=document.createElement('button');
 b.className='station';b.type='button';b.dataset.key=node.key;
 b.innerHTML='<span class="bar"><span class="cluster"><span class="index">0'+(i+1)+'</span><span class="name">'+titles[i]+'</span></span><span class="flag"></span></span>'+
   '<span class="drawing"><canvas aria-hidden="true"></canvas></span>'+
   '<span class="read"><span class="meter"><span class="measure">脚下</span><span class="num gold"></span><span class="unit">kN</span></span>'+
   '<span class="meter"><span class="measure">推杆</span><span class="num sea"></span><span class="unit">kN</span></span></span>';
 b.addEventListener('click',()=>{ui.follow=false;ui.chosen=i;paint(ui.f)});
 $('lab').appendChild(b);
 return {b,canvas:b.querySelector('canvas'),flag:b.querySelector('.flag'),foot:b.querySelector('.gold'),fork:b.querySelector('.sea')};
}
const rowBox={left:33,right:9,top:7,bottom:21};
function chart(m,f,refresh=false){
 const {ctx:c,w,h,k}=canvasGrid($('graph'));
 const {left:L,right:R,top:T,bottom:B}=rowBox;
 const cw=w-L-R,ch=h-B-T;
 const X=j=>L+cw*j/last,Y=y=>T+(66-y)*ch/76;
 if(refresh||!ui.graph||ui.graphWidth!==w||ui.graphHeight!==h||ui.graphModel!==m){
    ui.graphWidth=w;ui.graphHeight=h;ui.graphModel=m;
    c.font='11px Consolas,monospace';c.textAlign='right';c.textBaseline='middle';
    for(const y of [0,20,40,60]){
      c.strokeStyle=y?'#213542':'#4d6676';c.lineWidth=1;
      c.beginPath();c.moveTo(L,Y(y));c.lineTo(w-R,Y(y));c.stroke();
      c.fillStyle='#94adbc';c.fillText(String(y),L-7,Y(y));
    }
    for(const s of [0,50,100,150]){
      c.textAlign=s===150?'right':s===0?'left':'center';
      c.fillText(s+'s',X(s*fps),h-8);
    }
    for(const axis of [0,1]){
      c.strokeStyle=axis?'#6de1ca':'#ffb360';c.lineWidth=1.6;
      c.beginPath();
      m.series.forEach((pair,i)=>c.lineTo(X(i),Y(pair[axis]/1e6)));c.stroke()
    }
    ui.graph=document.createElement('canvas');ui.graph.width=$('graph').width;ui.graph.height=$('graph').height;
    ui.graph.getContext('2d').drawImage($('graph'),0,0)
 }else c.drawImage(ui.graph,0,0,w,h);
 c.beginPath();c.moveTo(X(f),T);c.lineTo(X(f),h-B);c.strokeStyle='#c6dded';c.lineWidth=1.2;c.stroke();
 for(const axis of [1,0]){
    c.beginPath();c.arc(X(f),Y(m.series[f][axis]/1e6),3.5,0,Math.PI*2);
    c.fillStyle=axis?'#6de1ca':'#ffb360';c.fill();c.strokeStyle='#09131a';c.stroke()
 }
}
function events(m){
 if(ui.milestones===m)return;
 ui.milestones=m;
 $('milestones').replaceChildren();$('ticks').replaceChildren();
 [...m.jumps,m.crossing].forEach((f,i)=>{
   const btn=document.createElement('button'),tick=document.createElement('i');
   btn.className='jump';btn.dataset.at=f;btn.type='button';
   btn.innerHTML='<span>'+['峰值','局部破坏','单侧撕穿','整销脱开','镜头穿过'][i]+'</span><b>'+F(head[f])+'</b><em>'+time(f,false)+'</em>';
   btn.title='第 '+f+' 帧';btn.onclick=()=>{ui.follow=false;jump(f)};
   $('milestones').appendChild(btn);
   tick.style.left=(100*f/last)+'%';$('ticks').appendChild(tick)
 })
}
function paint(f,refresh=false){
 f=ui.f=clamp(Math.round(f),0,last);
 if(ui.follow&&rail[f]!==null)ui.chosen=rail[f];
 seek.value=f;set('time',time(f));set('head',F(head[f]));
 set('frames','第 '+f+' 帧 / '+last);
 for(const key of ['mesh','follow','all'])$(key).setAttribute('aria-pressed',String(key==='all'?ui.whole:ui[key]));
 views.forEach(({b,canvas,flag,foot,fork},i)=>{
   const m=boards[i],s=m.series[f],status=labels[s[3]];
   b.setAttribute('aria-pressed',String(i===ui.chosen));
   flag.textContent=status;flag.dataset.k=s[3];
   foot.textContent=showForce(s[0]);fork.textContent=showForce(s[1]);
   b.setAttribute('aria-label',titles[i]+'，'+status+'，脚下 '+foot.textContent+' kN，推杆 '+fork.textContent+' kN');
   picture(canvas,m,f)
 });
 const m=boards[ui.chosen],s=m.series[f],proof=m.probes[s[5]];
 set('focus','0'+(ui.chosen+1)+'　'+titles[ui.chosen]);
 set('loss',s[2]+' 个单元退出 / 8424');set('explain',explanations[s[3]]);
 chart(m,f,refresh);events(m);
 for(const b of $('milestones').children)b.setAttribute('aria-current',String(+b.dataset.at===f));
 $('evidence').disabled=!proof;
 set('proofText',proof?'最近的分离证据来自 '+F(proof.h,3)+' mm 的快照，间距下界 '+F(proof.lower)+' mm。':
     '点“整销脱开”跳到首张能确认分开的快照，再查看分离平面。');
 $('back').disabled=f===0;$('next').disabled=f===last;
 $('play').textContent=ui.playing?'暂停':f===last?'重播':'播放'
}
function stop(){
 ui.playing=false;cancelAnimationFrame(ui.raf);
 if(!video.paused)video.pause();
 if(ui.decoded&&video.cancelVideoFrameCallback)video.cancelVideoFrameCallback(ui.decoded);
 ui.decoded=0;
 if(ui.ready)$('play').textContent=ui.f===last?'重播':'播放'
}
function jump(f){
 stop();paint(f);
 if(ui.clip&&video.readyState>0){
   ui.pending=ui.f;
   video.currentTime=(ui.f+.2)/fps
 }
}
function dataPlay(clock){
 if(!ui.playing||ui.clip)return;
 const f=Math.min(last,ui.anchor+Math.floor((clock-ui.clock)/1000*fps*Number($('speed').value)));
 if(f!==ui.f&&f>=ui.anchor)paint(f);
 if(f>=last)stop();else ui.raf=requestAnimationFrame(dataPlay)
}
function observe(){
 if(!ui.playing||!ui.clip)return;
 const frame=t=>{
    if(!ui.playing||!ui.clip||video.seeking)return;
    const f=clamp(Math.floor(t*fps+.001),0,last);
    if(f!==ui.f)paint(f)
 };
 if(video.requestVideoFrameCallback)ui.decoded=video.requestVideoFrameCallback((clock,info)=>{frame(info.mediaTime);observe()});
 else ui.raf=requestAnimationFrame(()=>{frame(video.currentTime);observe()})
}
async function toggle(){
 if(!ui.ready||ui.busy)return;
 if(ui.playing){stop();return}
 if(ui.f===last)jump(0);
 ui.playing=true;$('play').textContent='暂停';
 if(ui.clip){
   video.playbackRate=Number($('speed').value);
   const token=ui.token;
   try{await video.play();if(ui.playing&&token===ui.token)observe()}
   catch(e){if(ui.playing&&token===ui.token){stop();note('浏览器未开始播放，可以逐帧查看。')}}
 }else{
   ui.anchor=ui.f;ui.clock=performance.now();ui.raf=requestAnimationFrame(dataPlay)
 }
}
function clearMovie(){
 stop();ui.token++;ui.clip=null;ui.busy=false;
 video.removeAttribute('src');video.load();
 if(ui.source){URL.revokeObjectURL(ui.source);ui.source=null}
 document.body.classList.remove('hasMovie');
 $('noVideo').hidden=true;$('mute').hidden=true;
 if(ui.ready)paint(ui.f,true)
}
async function selectMovie(file){
 if(!file||!ui.ready)return;
 clearMovie();
 const token=ui.token;
 const expected=files.find(item=>item.bytes===file.size);
 if(!expected){note('文件不匹配。请选择连续镜头的 1080p 或 4K 版，七章回放使用另一条时间轴。');return}
 ui.busy=true;note('正在本机核对 SHA-256，请稍候…');
 try{
   const result=await crypto.subtle.digest('SHA-256',await file.arrayBuffer());
   if(token!==ui.token)return;
   const hash=Array.from(new Uint8Array(result),x=>x.toString(16).padStart(2,'0')).join('');
   if(hash!==expected.sha256)throw Error('文件摘要不一致');
   const blob=ui.source=URL.createObjectURL(file);
   video.src=blob;
   const ready=new Promise((ok,fail)=>{
     video.onloadedmetadata=()=>ok();video.onerror=()=>fail(Error('视频无法解码'))
   });
   video.load();await ready;
   if(token!==ui.token)return;
   if(video.videoWidth!==expected.width||video.videoHeight!==expected.height||Math.abs(video.duration-n/fps)>.02)throw Error('封装参数不匹配');
   ui.clip=expected;ui.busy=false;
   document.body.classList.add('hasMovie');$('noVideo').hidden=false;$('mute').hidden=false;
   jump(ui.f);note('本地文件已校验　·　'+expected.file+'　·　点击画面可暂停，数字与切面同步');
 }catch(e){
   if(token===ui.token){clearMovie();note('校验未通过，已返回切面。'+(e.message||'请使用桌面版 Chrome 或 Edge。'))}
 }
}
function evidence(){
 stop();
 const i=ui.chosen,m=boards[i],proof=m.probes[m.series[ui.f][5]];
 if(!proof)return;
 set('proofTitle',titles[i]+' · 整销分离证据');
 set('proofHead',F(proof.h,3)+' mm　/　第 '+proof.step+' 步');
 set('proofValue','间距 ≥ '+F(proof.lower)+' mm');
 set('proofNote','判定使用整根推杆销、踏面及踏板臂的全部存活节点。两组须分别位于平面两侧，并扣除坐标舍入余量。图中只画出中间一层，整根销的间距下界可能比图上看到的窄。');
 $('proofDialog').showModal();
 picture($('proofImage'),m,ui.f,proof)
}
function download(){
 stop();
 const table=[['frame','time_s','head_mm','case','foot_N','fork_N','removed','state','step_interpolated','certificate_step','certificate_head_mm','lower_mm']];
 const f=ui.f;
 for(const m of boards){
   const s=m.series[f],gap=m.probes[s[5]];
   table.push([f,F(f/fps,6),F(head[f],6),m.key,F(s[0]/1000,3),F(s[1]/1000,3),s[2],data.states[s[3]],s[4],
       gap?gap.step:'',gap?F(gap.h,5):'',gap?gap.lower:''])
 }
 const a=document.createElement('a');
 a.href=URL.createObjectURL(new Blob([table.map(row=>row.join(',')).join('\n')+'\n'],{type:'text/csv'}));
 a.download='passage-'+pad(f,4)+'.csv';a.click();
 setTimeout(()=>URL.revokeObjectURL(a.href),1000)
}
function noFilm(){
 clearMovie();
 note(files.length?'当前只看切面。可载入连续镜头的 MP4，与四套读数同步。视频只在本机打开。':
 '数据回放 · 四格显示同一行程。单位为 kN，时钟末两位为帧号。')
}
let boards=[];
async function main(){
 note('正在还原四套工位的中面几何…');
 boards=await Promise.all(cases.map(unpack));
 boards.forEach((m,i)=>views.push(station(m,i)));
 const shortcuts=[['起点',0],['Kimi 撕穿',boards[3].jumps[2]],['四套撕穿',Math.max(...boards.map(m=>m.jumps[2]))],
                  ['四销脱开',Math.max(...boards.map(m=>m.jumps[3]))],['穿孔',boards[0].crossing]];
 for(const [caption,j] of shortcuts){
   const b=document.createElement('button');b.type='button';b.textContent=caption;b.dataset.frame=j;
   b.onclick=()=>{ui.follow=true;jump(j)};$('keys').appendChild(b)
 }
 $('follow').onclick=()=>{ui.follow=!ui.follow;paint(ui.f)};
 $('all').onclick=()=>{ui.whole=!ui.whole;paint(ui.f)};
 $('mesh').onclick=()=>{ui.mesh=!ui.mesh;paint(ui.f)};
 seek.oninput=()=>jump(+seek.value);$('back').onclick=()=>jump(ui.f-1);$('next').onclick=()=>jump(ui.f+1);
 $('play').onclick=toggle;video.onclick=toggle;
 $('mute').onclick=()=>{video.muted=!video.muted;set('mute',video.muted?'开启声音':'静音')};
 video.onended=()=>{stop();paint(last)};
 video.onseeked=()=>{if(!ui.playing&&ui.clip)paint(ui.pending>=0?ui.pending:Math.floor(video.currentTime*fps));ui.pending=-1};
 $('speed').onchange=()=>{
   ui.anchor=ui.f;ui.clock=performance.now();video.playbackRate=Number($('speed').value)
 };
 $('noVideo').onclick=noFilm;$('save').onclick=download;
 $('input').onchange=event=>{selectMovie(event.target.files[0]);event.target.value=''};
 $('graph').onclick=e=>{
    const r=$('graph').getBoundingClientRect();
    ui.follow=false;jump((e.clientX-r.x-rowBox.left)/(r.width-rowBox.left-rowBox.right)*last)
 };
 $('evidence').onclick=evidence;$('close').onclick=()=>$('proofDialog').close();
 document.addEventListener('keydown',e=>{
   if(e.altKey||e.ctrlKey||e.metaKey||$('proofDialog').open||e.target.tagName==='SELECT')return;
   if(e.code==='Space'&&(e.target.tagName!=='BUTTON'||e.target===video)){e.preventDefault();toggle()}
   if(e.key==='ArrowRight'||e.key==='ArrowLeft'){e.preventDefault();jump(ui.f+(e.key==='ArrowRight'?1:-1))}
 });
 $('choose').hidden=!files.length;
 ui.ready=true;noFilm();jump(boards[2].jumps[2]);
 let queued=0;
 new ResizeObserver(()=>{
   cancelAnimationFrame(queued);
   queued=requestAnimationFrame(()=>{
      paint(ui.f,true);
      if($('proofDialog').open){
        const m=boards[ui.chosen],p=m.probes[m.series[ui.f][5]];
        if(p)picture($('proofImage'),m,ui.f,p)
      }
   })
 }).observe(document.querySelector('main'));
 document.body.dataset.ready='yes';
}
main().catch(e=>{document.body.dataset.ready='error';note('载入失败。请用近期桌面浏览器打开完整文件。'+e.message);console.error(e)})
