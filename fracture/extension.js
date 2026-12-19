"use strict";
const $=id=>document.getElementById(id);
const data=JSON.parse($("payload").textContent), names=Object.keys(data);
const label={doubao:"豆包",qwen:"Qwen",deepseek:"DeepSeek",kimi:"Kimi"};
const dec=(v,d=1)=>Number(v).toFixed(d);
const force=v=>dec(Math.abs(v)<5?0:v/1000,2);
const dataset=()=>data[names[selected]];
const frame=()=>dataset().frames[at];
const mix=(a,b,f)=>a+(b-a)*f;
let selected=0,at=0,timer=null;
async function decode(t,T){
 const raw=Uint8Array.from(atob(t),c=>c.charCodeAt(0));
 const body=new Blob([raw]).stream().pipeThrough(new DecompressionStream("gzip"));
 return new T(await new Response(body).arrayBuffer());
}
async function unpack(name){
 const d=data[name];
 const [p,dead,base,delta]=await Promise.all([
   decode(d.panels,Uint16Array),decode(d.dead,Int32Array),
   decode(d.original,Float32Array),decode(d.delta,Int16Array)]);
 d.p=p;d.cut=dead;d.base=base;d.coords=[base];
 const n=d.nn*2, offset=new Int32Array(n);
 if(delta.length!==(d.frames.length-1)*n)throw Error("frame count");
 for(let i=0;i<delta.length;i+=n){
   const a=new Float32Array(n);
   for(let j=0;j<n;j++){offset[j]+=delta[i+j];a[j]=base[j]+offset[j]/100}
   d.coords.push(a);
 }
 const q=d.reference, tear=q.paths.negative_z||q.paths.positive_z;
 const reach=h=>d.frames.findIndex(f=>f[1]>=h);
 const snap=s=>d.frames.findIndex(f=>f[0]>=s);
 d.marks={zero:0,peak:reach(q.peak.head_mm),cut:snap(tear.step),limit:reach(160),
          gap:d.frames.findIndex(f=>f[5]),end:d.frames.length-1};
 d.tear=tear;
 d.pin=[...new Set(Array.from({length:p.length/6},(_,j)=>6*j)
   .filter(i=>p[i+1]===5).flatMap(i=>Array.from(p.subarray(i+2,i+6))))];
}
function canvas(id){
 const p=$(id),c=p.getContext("2d"), r=p.getBoundingClientRect();
 const t=Math.min(2,devicePixelRatio||1);
 if(!r.width||!r.height)return null;
 const w=Math.round(r.width*t),h=Math.round(r.height*t);
 if(p.width!==w||p.height!==h){p.width=w;p.height=h}
 c.setTransform(t,0,0,t,0,0);c.clearRect(0,0,r.width,r.height);
 c.lineJoin="round";c.lineCap="round";
 return [c,r.width,r.height];
}
function stroke(c,x,y,u,v,color,width=1,dash=[]){
 c.beginPath();c.moveTo(x,y);c.lineTo(u,v);
 c.lineWidth=width;c.strokeStyle=color;c.setLineDash(dash);c.stroke();c.setLineDash([]);
}
function view(full){
 const args=canvas(full?"overview":"zoom");
 if(!args)return;
 const [c,w,h]=args,d=dataset(),f=frame(),p=d.p,a=d.coords[at];
 let ax=0,az=0;
 for(let k of d.pin){ax+=a[2*k];az+=a[2*k+1]}
 ax/=d.pin.length;az/=d.pin.length;
 const t=Math.max(0,Math.min(1,(f[1]-134)/166));
 const W=full?410:mix(102,148,t),H=full?391:mix(63,96,t);
 const cx=full?148:ax-12*t,cz=full?129:az+23*t;
 const s=Math.min(w/W,h/H);
 const X=x=>w/2+s*(x-cx),Y=z=>h/2+s*(z-cz);
 if(!full){
   for(let i=-400;i<500;i+=10){
     stroke(c,X(i),0,X(i),h,"#19333e",.7);
     stroke(c,0,Y(i),w,Y(i),"#19333e",.7);
   }
 }
 function draw(vertices,ghost){
   for(let k=0;k<p.length;k+=6){
     let g=p[k+1],lost=d.cut[p[k]];
     if(!ghost&&lost>0&&lost<=f[0])continue;
     let outside=0,code=15;
     c.beginPath();
     for(let j=k+2;j<=k+5;j++){
       let m=2*p[j],x=X(vertices[m]),y=Y(vertices[m+1]);
       outside=(x<0?1:x>w?2:0)+(y<0?4:y>h?8:0);
       code&=outside;
       if(j===k+2)c.moveTo(x,y);else c.lineTo(x,y);
     }
     if(code)continue;
     c.closePath();
     c.fillStyle=ghost?"#234452":g===5?"#ffc364":g===1?"#dbeaf0":g===4?"#5d7885":"#95bdcf";
     c.fill();c.lineWidth=full?.68:1;
     c.strokeStyle=full?c.fillStyle:g===5?"#ba7d27":"#365867";
     c.stroke();
   }
 }
 if(full)draw(d.base,true);
 draw(a,false);
 if(f[5]){
   const {unit_xz:[nx,nz],plane_mm:v}=f[5];
   stroke(c,X(nx*v-nz*500),Y(nz*v+nx*500),X(nx*v+nz*500),Y(nz*v-nx*500),
          "#75f4ce",full?1.25:2.2,full?[4,4]:[9,7]);
 }
 if(full){
   c.beginPath();c.arc(X(ax),Y(az),Math.max(6,s*18),0,2*Math.PI);
   c.strokeStyle="#f2b357";c.lineWidth=1.4;c.stroke();
 }else{
   const fs=Math.max(10,Math.min(18,w*.02));
   c.font="600 "+fs+"px Consolas, monospace";c.textAlign="left";
   c.fillStyle="rgba(8,29,38,.94)";c.fillRect(0,h-fs*2.1,s*10+fs*5.6,fs*2.1);
   const y=h-fs;
   stroke(c,fs,y,fs+s*10,y,"#bcd5df",1.5);
   for(let x of [fs,fs+s*10])stroke(c,x,y-4,x,y+4,"#bcd5df",1.5);
   c.fillStyle="#cce1e8";c.fillText("10 mm",fs*1.65+s*10,y+fs*.31);
 }
}
function chart(){
 const args=canvas("chart");if(!args)return;
 const [c,w,h]=args,d=dataset(),f=frame();
 const fs=Math.min(18,Math.max(10,Math.min(h/14,w/32)));
 const left=2*fs,right=w-.95*fs,top=1.55*fs,bottom=h-1.75*fs;
 const X=x=>left+(right-left)*x/300;
 const cursor=X(Math.min(f[1],300));
 c.fillStyle="#fff5e8";c.fillRect(X(160),top,right-X(160),bottom-top);
 c.font=fs+"px Microsoft YaHei, sans-serif";
 c.fillStyle="#54707b";c.textAlign="left";c.fillText("kN",0,fs);
 c.textAlign="center";c.fillStyle="#a3540c";c.fillText("延长段",X(230),fs);
 for(let x of [0,80,160,230,300]){
   c.fillStyle="#526d77";
   c.fillText(x===230?"230":String(x),X(x),h-fs*.25);
   stroke(c,X(x),top,X(x),bottom,x===160?"#c48639":"#e6ecec",x===160?1.35:.9,x===160?[5,5]:[]);
 }
 const topY=bottom-top,gap=1.9*fs,ph=(topY-gap)/2;
 const lines=[["foot",0,16,[0,8,16],"#007d69","脚力"],["fork",-8,64,[0,30,60],"#b96311","推杆"]];
 for(let j=0;j<lines.length;j++){
   const [key,lo,hi,labels,color,name]=lines[j],values=d[key];
   const y0=top+j*(ph+gap);
   const Y=y=>y0+ph-ph*(y-lo)/(hi-lo);
   c.fillStyle=color;c.textAlign="left";
   c.fillText(name,X(8),y0-.47*fs);
   for(let y of labels){
     c.fillStyle="#526d77";c.textAlign="right";c.fillText(y,left-fs*.48,Y(y)+fs*.32);
     stroke(c,left,Y(y),right,Y(y),y?"#dce6e5":"#b9ced2");
   }
   c.save();c.beginPath();c.rect(left,y0-3,right-left,ph+6);c.clip();
   c.beginPath();c.moveTo(left,Y(0));
   for(let k=0;k<values.length;k++)c.lineTo(X((k+1)/10),Y(values[k]/1000));
   c.lineWidth=1.85;c.strokeStyle=color;c.stroke();c.restore();
   stroke(c,cursor,y0,cursor,y0+ph,"#193b47",1.2,[3,4]);
   c.beginPath();c.arc(cursor,Y(f[2+j]/1000),Math.max(3,fs*.31),0,2*Math.PI);
   c.lineWidth=1.6;c.fillStyle=color;c.fill();c.strokeStyle="white";c.stroke();
 }
}
function repaint(){view(true);view(false);chart()}
function setFrame(i){
 const d=dataset();at=Math.max(0,Math.min(i,d.marks.end));
 const f=frame(),more=at>d.marks.limit;
 $("foot").textContent=force(f[2]);$("fork").textContent=force(f[3]);
 $("phase").textContent=(more?"延长段 ":"行程 ")+dec(f[1])+" mm";
 $("phase").className=more?"extra":"";
 $("fc").textContent=at+" / "+d.marks.end+" 帧";
 $("seek").value=at;
 let a,b;
 if(f[5]){
   a="推杆销已与踏板臂分离";
   b="绿色虚线两侧分别是推杆销和踏板臂，间距至少 "+dec(f[5].lower_mm,2)+"\u00a0mm。踏板臂仍连成一件。";
 }else if(more){
   a="已超过原定 160 mm 行程";
   b="这里只检查数学模型。瞬时脚力或推杆反力接近零，也可能源于短暂脱离。";
 }else if(at>=d.marks.cut){
   a="销孔一侧撕穿，另一侧仍相连";
   b="从推杆孔到一侧边缘已没有连续金属。继续压入时，注意橙色推杆销与裂口的相对位置。";
 }else if(f[4]){
   a="孔边出现局部破坏";
   b="达到损伤条件的单元已退出承载。裂口尚未贯通到外缘。";
 }else if(f[0]>=d.reference.onset.step){
   a="局部开始软化";
   b="脚下阻力达到过 "+force(Math.max(...d.foot.slice(0,Math.round(f[1]*10))))+" kN。此时仍有连续的金属传力。";
 }else{
   a="踏板臂绕支点转动";
   b="橙色为推杆销，剖面来自三维求解器。下方小图中，深色轮廓标出初始位置。";
 }
 $("title").textContent=a;$("text").textContent=b;
 for(let el of $("jumps").children)el.classList.toggle("on",at===d.marks[el.dataset.mark]);
 repaint();
}
function pause(){clearInterval(timer);timer=null;$("play").textContent="▶ 播放"}
function play(){
 if(timer){pause();return}
 if(at===dataset().marks.end)setFrame(0);
 $("play").textContent="Ⅱ 暂停";
 timer=setInterval(()=>{setFrame(at+1);if(at===dataset().marks.end)pause()},145);
}
function choose(index){
 pause();selected=index;
 const d=dataset();
 $("heading").textContent=label[names[index]]+"　/　推杆销孔";
 $("seek").max=d.marks.end;
 [...$("entries").children].forEach((el,i)=>el.classList.toggle("current",i===index));
 [...$("tabs").children].forEach((el,i)=>el.setAttribute("aria-pressed",String(i===index)));
 for(let el of $("jumps").children)el.disabled=d.marks[el.dataset.mark]<0;
 setFrame(0);
}
async function init(){
 await Promise.all(names.map(unpack));
 for(let [i,name] of names.entries()){
  const d=data[name],v=d.reference,bt=document.createElement("button");
  bt.textContent=label[name];bt.onclick=()=>choose(i);$("tabs").append(bt);
  let row=document.createElement("tr");
  for(let text of [label[name],force(v.peak.foot_N),dec(d.tear.trigger_head_mm),
      d.marks.gap<0?"未检出":dec(d.frames[d.marks.gap][1])]){
   const td=document.createElement("td");td.textContent=text;row.append(td);
  }
  $("entries").append(row);
 }
 const marks={zero:"起点",peak:"峰值附近",cut:"单侧撕穿",limit:"原终点",gap:"确认分离",end:"终点"};
 for(let [id,title] of Object.entries(marks)){
   let button=document.createElement("button");button.textContent=title;button.dataset.mark=id;
   button.onclick=()=>{pause();setFrame(dataset().marks[id])};
   $("jumps").append(button);
 }
 $("seek").oninput=e=>{pause();setFrame(+e.target.value)};$("play").onclick=play;
 choose(0);setFrame(dataset().marks.end);
 new ResizeObserver(repaint).observe($("zoom"));
 window.addEventListener("resize",repaint);
 $("notice").remove();window.ready=true;
}
init().catch(e=>{$("notice").textContent="无法读取快照，请在支持 gzip 解压的新版浏览器打开。";console.error(e)});
