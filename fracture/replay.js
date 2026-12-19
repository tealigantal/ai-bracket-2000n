"use strict";
const $=id=>document.getElementById(id),raw=JSON.parse($("payload").textContent);
const names=["豆包","Qwen","DeepSeek","Kimi"],keys=["doubao","qwen","deepseek","kimi"];
const colors=["#037764","#9a6510","#4f53b9","#b42f51"];
const data=[],palette=[[152,191,211],[55,220,180],[250,224,118],[252,149,62],[255,68,59]];
let model=0,offset=0,at=0,wire=false,yaw=.37,tilt=.5,timer=0,down=null;
let lastDraw=0;
const run=()=>data[model].runs[offset],mesh=()=>data[model].mesh;
const cap=(x,a,b)=>Math.max(a,Math.min(x,b));
const nf=v=>(v/1000).toFixed(2);
async function unpack(b,type){
 const bytes=Uint8Array.from(atob(b),x=>x.charCodeAt(0));
 const stream=new Blob([bytes]).stream().pipeThrough(new DecompressionStream("gzip"));
 return new type(await new Response(stream).arrayBuffer());
}
async function loadModel(id){
 let {mesh:m,run:runs}=raw[id];
 let [base,faces,part]=await Promise.all([unpack(m.base,Float32Array),unpack(m.faces,Int16Array),unpack(m.part,Uint8Array)]);
 const n=base.length/3;
 const ids=[[],[],[],[]],hot=[];
 for(let i=0;i<n;i++){
    const x=base[3*i],y=base[3*i+1],z=base[3*i+2];
    if(Math.abs(x-75)<7.2&&Math.abs(z)<7.2&&Math.abs(y)<7) hot.push(i);
    if(x==300&&z==-30&&(y==0||y==35))ids[y==35?1:0].push(i);
 }
 for(let r of runs){
   let [u,field,dead]=await Promise.all([unpack(r.disp,Int16Array),unpack(r.field,Uint8Array),unpack(r.dead,Uint16Array)]);
   for(let i=base.length;i<u.length;i++)u[i]+=u[i-base.length];
   r.u=u;r.field=field;r.dead=dead;
   if(u.length!==r.frames.length*base.length||field.length!==r.frames.length*part.length)throw Error("快照长度错误");
 }
 return {mesh:{base,faces,part,n,ids,hot},runs};
}
function prepare(el,ratio=1.35){
 const b=el.getBoundingClientRect(),d=cap(devicePixelRatio,1,ratio);
 const w=Math.max(1,Math.round(b.width*d)),h=Math.max(1,Math.round(b.height*d));
 if(el.width!==w||el.height!==h){el.width=w;el.height=h}
 const c=el.getContext("2d");c.clearRect(0,0,w,h);
 return [c,w,h];
}
function colour(v,group){
 if(v===0&&group!==0)return [[136,186,216],[208,218,218],[95,138,158],
  [95,138,158],[190,213,232],[187,214,222]][group];
 const x=Math.min(v/50,3.9999),i=Math.floor(x);
 return palette[i].map((a,k)=>a+(palette[i+1][k]-a)*(x-i));
}
function positions(){
 const r=run(),m=mesh(),xyz=new Float32Array(m.base);
 if(at>0)for(let i=0;i<xyz.length;i++)xyz[i]+=.01*r.u[(at-1)*xyz.length+i];
 return xyz;
}
function renderSolid(el,xyz,section){
 const [c,w,h]=prepare(el);
 const r=run(),m=mesh(),faces=m.faces,part=m.part;
 let p=new Float32Array(xyz.length),limits=[Infinity,Infinity,-Infinity,-Infinity];
 const mode=section?(offset?-3:-2):0;
 const cy=Math.cos(yaw),sy=Math.sin(yaw),ct=Math.cos(tilt),st=Math.sin(tilt);
 const co=Math.cos(-.105),si=Math.sin(-.105);
 let cx=0,cz=0;
 for(let i=0;i<m.n;i++){
    let x=xyz[3*i],y=xyz[3*i+1],z=xyz[3*i+2];
    let a=cy*x+sy*y,b=cy*y-sy*x,d=ct*z-st*b;
    p[3*i]=section?(offset?y:x):a*co-d*si;
    p[3*i+1]=section?(offset?x:z):d*co+a*si;
    p[3*i+2]=section?(offset?z:y):ct*b+st*z;
    if(!section){
      limits[0]=Math.min(limits[0],p[3*i]);limits[1]=Math.min(limits[1],p[3*i+1]);
      limits[2]=Math.max(limits[2],p[3*i]);limits[3]=Math.max(limits[3],p[3*i+1]);
    }
 }
 let scale,dx,dy;
 if(section){
   for(let i of m.hot){cx+=p[i*3];cz+=p[i*3+1]}
   cx/=m.hot.length;cz/=m.hot.length;
   scale=offset?Math.min(w/37,h/25):Math.min(w/86,h/74);
   dx=w*.5-cx*scale;dy=h*.56-cz*scale;
 }else{
   const [x0,y0,x1,y1]=limits;
   scale=Math.min(w*.89/(x1-x0),h*.365/(y1-y0));
   dx=w*.5-(x0+x1)*scale/2;dy=h*.371-(y0+y1)*scale/2;
 }
 for(let i=0;i<m.n;i++){p[i*3]=dx+p[i*3]*scale;p[i*3+1]=dy+p[i*3+1]*scale;p[i*3+2]*=scale}
 const image=c.createImageData(w,h),pix=image.data,Z=new Float32Array(w*h).fill(-1e8);
 const tags=new Uint8Array(w*h);
 const field=(at-1)*part.length;
 const visible=owner=>!r.dead[owner]||r.dead[owner]>at;
 function tri(i,j,k,col,group){
   const ax=p[i],ay=p[i+1],az=p[i+2],bx=p[j],by=p[j+1],bz=p[j+2],ux=bx-ax,uy=by-ay,uz=bz-az;
   const qx=p[k],qy=p[k+1],vx=qx-ax,vy=qy-ay,vz=p[k+2]-az;
   const nx=uy*vz-uz*vy,ny=uz*vx-ux*vz,nz=ux*vy-vx*uy;
   if(Math.abs(nz)<.01)return;
   const l=Math.hypot(nx,ny,nz);
   const sy0=Math.max(0,Math.ceil(Math.min(ay,by,qy))),sy1=Math.min(h-1,Math.floor(Math.max(ay,by,qy)));
   const sx0=Math.max(0,Math.ceil(Math.min(ax,bx,qx))),sx1=Math.min(w-1,Math.floor(Math.max(ax,bx,qx)));
   const light=section?1:.49+.55*Math.abs((-.31*nx-.43*ny+.85*nz)/l);
   const du=vy/nz,dv=-uy/nz;
   const wu=(section||wire)?.7*Math.hypot(vx,vy)/Math.abs(nz):0;
   const wv=(section||wire)?.7*Math.hypot(ux,uy)/Math.abs(nz):0;
   for(let y=sy0;y<=sy1;y++){
     let a=((sx0-ax)*vy-(y-ay)*vx)/nz,b=(ux*(y-ay)-uy*(sx0-ax))/nz;
     for(let x=sx0;x<=sx1;x++,a+=du,b+=dv){
       if(a<-.00001||b<-.00001||a+b>1.00001)continue;
       const z=az+a*uz+b*vz,q=y*w+x;
       if(z<Z[q])continue;
       Z[q]=z;tags[q]=group+1;
       const s=light*((a<wu||b<wv)?.57:1);
       pix[q*4]=col[0]*s;pix[q*4+1]=col[1]*s;pix[q*4+2]=col[2]*s;pix[q*4+3]=255;
     }
   }
 }
 for(let j=0;j<faces.length;j+=6){
   const o=faces[j+4],v=faces[j+5];
   if((section?v!==mode:v<-1)||!visible(o)||(v>=0&&visible(v)))continue;
   const a=3*faces[j],b=3*faces[j+1],d=3*faces[j+2],e=3*faces[j+3],g=part[o];
   const col=colour(at?r.field[field+o]:0,g);
   tri(b,a,d,col,g);tri(e,d,a,col,g);
 }
 for(let i=w+1;i<tags.length-w-1;i++)if(tags[i]&&(tags[i]!==tags[i+1]||tags[i]!==tags[i+w])){
    pix[4*i]*=.51;pix[4*i+1]*=.61;pix[4*i+2]*=.66;
 }
 c.putImageData(image,0,0);
 if(section){
    c.fillStyle="#0b202a";c.fillRect(0,0,w,.171*h);
    return;
 }
 const px=m.ids[offset][0]*3,sz=cap(w/55,9,23);
 const x=p[px],y=p[px+1];
 c.strokeStyle=frame()[3]<1?"#b8c8cc":"#77f5bf";c.fillStyle=c.strokeStyle;c.lineWidth=sz*.18;
 const dirx=-si*ct,diry=co*ct,L=sz*2.4;
 c.beginPath();c.moveTo(x-dirx*L,y-diry*L);c.lineTo(x,y);c.stroke();
 c.beginPath();c.moveTo(x,y);c.lineTo(x-sz*.58,y-sz*.76);c.lineTo(x+sz*.4,y-sz*.84);c.fill();
 c.beginPath();c.arc(x,y,.26*sz,0,Math.PI*2);c.fill();
 for(let i of m.hot){cx+=p[3*i];cz+=p[3*i+1]}
 cx/=m.hot.length;cz/=m.hot.length;
 const rr=cap((offset?19:30)*scale,.041*w,.078*w);
 c.strokeStyle="#ffbe67";c.lineWidth=Math.max(1,w/520);c.setLineDash([.28*sz,.25*sz]);
 c.beginPath();c.arc(cx,cz,rr,0,Math.PI*2);c.stroke();c.setLineDash([]);
 if(cz+rr<h*.57){c.strokeStyle="#95b8c8";c.lineWidth=1;c.beginPath();c.moveTo(cx,cz+rr);c.lineTo(cx,h*.57);c.lineTo(.233*w,h*.57);c.stroke()}
}
function graph(){
 const el=$("plot"),[c,w,h]=prepare(el,2),r=run(),rec=r.report;
 const fsize=cap(w*.035,11,26),l=fsize*1.72,t=fsize*.97,b=h-fsize*1.5,x1=w-fsize*1.21;
 const X=v=>l+(x1-l)*v/160,Y=F=>b-(b-t)*F/16000;
 c.font=fsize+"px Consolas, monospace";c.textBaseline="middle";
 c.lineWidth=1;c.strokeStyle="#d8e1e1";c.fillStyle="#516875";
 for(let i=0;i<=16;i+=4){c.textAlign="right";c.fillText(i,l-fsize*.31,Y(i*1000));c.beginPath();c.moveTo(l,Y(i*1000));c.lineTo(x1,Y(i*1000));c.stroke()}
 c.textAlign="center";
 for(let i=0;i<=160;i+=40)c.fillText(i,X(i),b+fsize*.93);
 c.lineJoin="round";c.lineCap="round";
 for(const j of [0,1,2,3,model]){
    const a=data[j].runs[offset].curve;
    c.lineWidth=(j===model?.007:.0036)*w;c.strokeStyle=j===model?colors[j]:"#bac7c9";
    c.beginPath();c.moveTo(l,b);
    for(let k=0;k<a.length;k++)c.lineTo(X((k+1)*.1),Y(a[k]));
    c.stroke();
 }
 const ev=rec.first_loss;
 if(ev){
   let x=X(ev.trigger_head_mm);
   c.lineWidth=Math.max(1,w*.003);c.strokeStyle="#cb5416";c.setLineDash([4,4]);
   c.beginPath();c.moveTo(x,t);c.lineTo(x,b);c.stroke();c.setLineDash([]);
 }
 const q=frame(),x=X(Math.min(q[1],160)),y=Y(q[3]);
 c.strokeStyle="#182e35";c.lineWidth=Math.max(1,w*.0024);c.beginPath();c.moveTo(x,y);c.lineTo(x,b);c.stroke();
 c.beginPath();c.arc(x,y,fsize*.36,0,Math.PI*2);c.fillStyle=colors[model];c.fill();c.lineWidth=fsize*.13;c.strokeStyle="#fff";c.stroke();
 el.where=event=>160*(w*(event.clientX-el.getBoundingClientRect().left)/el.getBoundingClientRect().width-l)/(x1-l);
}

function frame(){return at===0?[0,0,0,0,0,0]:run().frames[at-1]}
function nearest(x){
 let k=0,d=Math.abs(x);
 for(let i=0;i<run().frames.length;i++){let diff=Math.abs(run().frames[i][1]-x);if(diff<d){k=i+1;d=diff}}
 return k;
}
function indexOf(s){return s?run().frames.findIndex(q=>q[0]>=s.step)+1:0}
function state(){
 const r=run().report;
 return {zero:0,begin:indexOf(r.onset),crest:nearest(r.peak.head_mm),cut:indexOf(r.first_loss),
         through:indexOf(r.paths.negative_z),end:run().frames.length};
}
function set(id,v){$(id).textContent=v}
function show(){
 const r=run(),rec=r.report,q=frame(),ended=at===r.frames.length;
 const turn=rec.status==="numerical_limit";
 const phase=state(),hasCut=!!q[5];
 set("run",names[model]+"　/　"+(offset?"右偏 35 mm":"正踩"));
 set("current",nf(q[3]));set("peak",nf(rec.peak.foot_N));
 set("peakTitle",rec.first_loss&&!turn?"破坏前峰值":"已观测最大值");
 set("count","退出 "+q[5]+" 单元");set("pos",at+" / "+r.frames.length+" 帧");
 set("mode",offset?"推杆销 · 纵剖":"踏板臂 · 销孔剖面");
 set("travel","行程 "+Math.min(q[1],160).toFixed(1)+" mm");
 let finding="压头尚未接触",detail="箭头标出加载位置。下方剖面取自真实计算网格，空白圆孔原本就存在。";
 if(offset)detail="脚力移到右侧。下方沿推杆销轴线剖开，观察销轴内部的受力变化。";
 if(at){
   finding="仍有完整的金属路径";
   detail="压头向前推进，踏面位移 "+q[2].toFixed(1)+" mm。颜色变暖表示损伤累积，尚未达到软化条件。";
 }
 if(q[4]){
   finding="材料开始局部软化";
   detail="已有 "+q[4]+" 个单元达到损伤起始条件，尚无单元退出承载。";
 }
 if(at===phase.crest&&rec.first_loss&&!hasCut){
   finding="接近最大阻力";
   detail="破坏前的峰值为 "+nf(rec.peak.foot_N)+" kN。峰值附近的这帧仍未发生单元删除。";
 }
 if(hasCut){
   finding=offset?"推杆销局部破坏":"孔边出现局部缺口";
   detail=offset?"推杆销局部单元失效。此处网格已严重畸变，裂口发展不能可靠判定。":"失效单元已退出承载。裂口正在从推杆销孔向一侧外缘扩展。";
 }
 if(phase.through&&at>=phase.through){
   finding="一侧撕穿，另一侧仍连着";
   detail=q[3]<1?"压头暂时离开踏面，脚力降到零。另一侧仍相连，压头可能再次接触。":"裂口从销孔通到一侧外缘。另一侧仍有金属相连，局部撕裂已显著削弱承载。";
 }
 if(ended&&turn){
   finding="网格畸变，计算中止";
   detail="最后一段记录内推杆销局部变形过大。没有得到完整断开的结论。";
 }
 if(ended&&!rec.first_loss){
   finding="达到行程上限，未见单元失效";
   detail="踏面已经大幅翻转。此处只给出模拟观测值，真实断裂力仍然未知。";
 }
 set("finding",finding);set("detail",detail);
 set("warning",offset?"偏踩后踏面会扭转，压头跟随受力斑。网格中止或达到行程上限均未证明整件断裂。":
     "单侧撕穿不等于踏板断成两段。材料未经实物标定，数值不能作为实车断裂力。");
 $("seek").max=r.frames.length;$("seek").value=at;
 for(const id in phase){
   const el=$(id);el.disabled=(!phase[id]&&id!=="zero");
   el.classList.toggle("on",at===phase[id]&&!el.disabled);
 }
 const xyz=positions();renderSolid($("assembly"),xyz,false);renderSolid($("section"),xyz,true);graph();
}
function buttons(){
 for(let [id,k] of [["models",model],["offsets",offset]]){
   [...$(id).children].forEach((b,i)=>{b.classList.toggle("on",i===k);b.setAttribute("aria-pressed",i===k?"true":"false")});
 }
 set("tableTitle",offset?"右偏 35 mm · 四组记录":"正踩 · 四组记录");
 const table=$("table");table.replaceChildren();
 function row(cells,i){
   cells.forEach((s,j)=>{
     const box=document.createElement("div");
     box.className=(j===0?"first ":"")+(i<0?"label ":i===model?"active link ":"link ")+(i>=0&&j>0&&j<3?"value":"");
     box.textContent=s;
     if(i>=0){
       box.onclick=()=>select(i,offset);
       if(j===0){box.style.color=colors[i];box.style.fontWeight="700"}
     }
     table.appendChild(box);
   });
 }
 row(["设计","峰值","首裂前","终点状态"],-1);
 data.forEach((a,i)=>{
   const r=a.runs[offset].report;
   row([names[i],nf(r.peak.foot_N),r.status==="numerical_limit"?"待定":r.first_loss?nf(r.first_loss.last_intact_sample.foot_N):"—",
        r.status==="numerical_limit"?"计算中止":r.paths.negative_z?"单侧撕穿":"行程用尽"],i);
 });
}
function stop(){clearInterval(timer);timer=0;set("play","▶ 播放")}
function jump(k){stop();at=cap(k,0,run().frames.length);show()}
function select(i,j,keep=false){
 stop();model=i;offset=j;
 if(!keep){yaw=.37;tilt=.5;wire=false;$("wire").classList.remove("on")}
 buttons();
 const s=state();
 jump(s.through||s.end);
}
function playback(){
 if(timer)return stop();
 if(at>=run().frames.length)at=0;
 set("play","Ⅱ 暂停");show();
 timer=setInterval(()=>{at++;show();if(at>=run().frames.length)stop()},300);
}
async function start(){
 for(const id of keys)data.push(await loadModel(id));
 for(const k in state())$(k).onclick=()=>jump(state()[k]);
 $("play").onclick=playback;
 $("wire").onclick=()=>{wire=!wire;$("wire").classList.toggle("on",wire);show()};
 $("reset").onclick=()=>{yaw=.37;tilt=.5;show()};
 $("seek").oninput=e=>jump(+e.target.value);
 $("plot").onclick=e=>jump(nearest($("plot").where(e)));
 [...$("models").children].forEach((b,i)=>b.onclick=()=>select(i,offset));
 [...$("offsets").children].forEach((b,i)=>b.onclick=()=>select(model,i));
 const stage=$("assembly");
 stage.onpointerdown=e=>{stage.setPointerCapture(e.pointerId);down=[e.clientX,e.clientY,yaw,tilt]};
 stage.onpointermove=e=>{if(!down)return;yaw=down[2]+(e.clientX-down[0])*.008;tilt=cap(down[3]+(e.clientY-down[1])*.007,-1.3,1.3);
    cancelAnimationFrame(lastDraw);lastDraw=requestAnimationFrame(()=>renderSolid(stage,positions(),false))};
 stage.onpointerup=stage.onpointercancel=()=>{down=null};
 document.addEventListener("keydown",e=>{
   if(e.target.tagName==="INPUT"||e.target.tagName==="BUTTON")return;
   if(e.key==="ArrowLeft")jump(at-1);
   else if(e.key==="ArrowRight")jump(at+1);
   else if(e.key===" "){e.preventDefault();playback()}
 });
 await document.fonts.ready;
 select(0,0);
 window.addEventListener("resize",()=>{cancelAnimationFrame(lastDraw);lastDraw=requestAnimationFrame(show)});
 $("error").hidden=true;
 window.ready=true;
}
start().catch(e=>{console.error(e);set("error","无法解码记录，请用支持 DecompressionStream 的现代浏览器打开完整文件。")});
