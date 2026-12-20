'use strict';
const $=id=>document.getElementById(id),source=JSON.parse($('records').textContent);
const {fps,frames,names,keys,chapters,files}=source;
const video=$('screen'),last=frames.length-1;
const short=['同力巡视','四家原稿','保持脚力','同程对比','推杆脱开','网格对照','试验结论'];
const marks=[['15.94 kN 同力',408],['豆包两处缺口',808],['原稿和预算',48*fps],['保持 7.10 ms',75*fps],
             ['压头 80.10 mm',2141],['Qwen 只剩表层',2142],['确认销臂分开',96*fps+495],['三种网格 94 mm',135*fps]];
const phases={loading:'加载中',no_onset:'未触发损伤',peak_reached:'已到峰值',damage:'已触发软化',
 damage_onset:'已触发软化',local_loss:'局部破坏',loss:'局部破坏',one_side_open:'单侧撕穿',
 tear:'单侧撕穿',split:'路径中断',arm_span:'整臂断开',shoe_free:'踏面脱开',
 separation_certified:'销臂已分开',no_loss:'未见退出',pin_loss:'销内破坏'};
const keyState=q=>['local_loss','one_side_open','loss','tear','pin_loss','separation_certified','split'].includes(q)?'loss':
 ['damage_onset','damage','peak_reached'].includes(q)?'damage':'';
const text=(id,s)=>{const v=$(id);if(v.textContent!==String(s))v.textContent=s};
const fixed=(n,p=2)=>{const v=n.toFixed(p);return +v===0?Math.abs(n).toFixed(p):v};
const z=(n,l=2)=>String(n).padStart(l,'0');
function tc(n){return z(Math.floor(n/(60*fps)))+':'+z(Math.floor(n/fps)%60)}
function node(name,s){
 const n=document.createElement(name);if(s!=null)n.textContent=s;return n;
}
const ui={i:-1,idx:-1,clip:null,mode:'data',running:false,restore:null,token:0,raf:0,monitor:0,blob:null};
const lower=()=>ui.clip?.first??0,upper=()=>(ui.clip?.last??frames.length)-1;
function getView(i){
 const idx=chapters.findIndex(q=>i>=q.first&&i<q.last),ch=chapters[idx];
 const d=frames[i];
 let tag,number,note,head,lines,focus='',tones=[],tips=[];
 switch(ch.id){
  case 'force':{
    const [t,pause,hero,a]=d;focus=hero;
    const same=a.every(r=>r[0]===a[0][0]);
    tag=pause?'同力定格':same?'施加脚力':'各工位先后停止';
    number=same?fixed(a[0][0])+' kN':fixed(t,3)+' ms';
    head=['设计','脚力 kN','位移 mm','状态'];
    lines=a.map(([f,x,s,done],k)=>[names[k],fixed(f),fixed(x),phases[s]+(done?' *':'')]);
    tones=a.map(r=>keyState(r[2]));
    note=(pause?'相机在移动，四个工位保持在同一模拟时刻。':'平滑起步后每毫秒加力 200 N。')+
         '模拟时间 '+fixed(t,3)+' ms。'+(a.some(r=>r[3])?'星号表示该工位已到行程，保留末态。':'位移取踏面加载区。');
    if(i===808)note='豆包销孔左侧有 12 个单元退出，已经贯穿。右侧新增 8 个退出单元，缺口还没到外缘。';
    break;
  }
  case 'design':{
    tag='每套可用预算';number='100 点';head=['设计','用点','金属 kg','2 kN 位移'];
    lines=d.map(([price,mass,x,p,q,w],k)=>{
       tips.push('吊耳 '+w+' mm，主轴 '+p[0]+' 级 '+p[1]+' mm，推杆销 '+q[0]+' 级 '+q[1]+' mm');
       return [names[k],fixed(price),fixed(mass,3),fixed(x,3)+' mm'];
    });
    note='四家都选了 12 mm 厚的 S 级钢臂。DeepSeek 两根销都用 Q 级，Kimi 只在推杆销用 Q 级。点数是本题计价单位。';
    break;
  }
  case 'hold':{
    const [n,t,a]=d;
    tag='保持 '+n+' kN';number=fixed(t)+' ms';head=['设计','反力 kN','位移 mm','状态'];
    lines=a.map(([f,x,s,done,asof,stop],k)=>{
        tips.push('位移截至 '+fixed(stop,3)+' ms，反力批次截至 '+fixed(asof,3)+' ms');
        return [names[k],fixed(f),fixed(x),phases[s]+(done?' *':'')];
    });
    tones=a.map(r=>keyState(r[2]));
    note='从达到设定脚力开始计时。反力取当时最近四个完整批次的均值，时间窗约 0.96 ms。'+
         (a.some(r=>r[3])?'星号表示该工位已停止。':'曲线上的竖线标出单侧撕穿时刻。');
    break;
  }
  case 'compare':{
    const [h,a]=d;tag='压头行程';number=fixed(h)+' mm';head=['设计','阻力 kN','退出个数','状态'];
    lines=a.map(([f,n,s],k)=>[names[k],fixed(f),String(n),phases[s]]);
    tones=a.map(r=>keyState(r[2]));
    note=i===2142?'Qwen 外缘一列的中间两层已经退出，两面各剩一层。按右方向键看下一帧。':
        '阻力取此前 1 mm 的均值。表格统计全件，色块只标一侧的 12 个单元。撕穿另按三维连通性判断。';
    break;
  }
  case 'transfer':{
    const [h,f,force,gone,s,t,step,gap]=d;
    tag='DeepSeek　/　压头行程';number=fixed(h)+' mm';head=['两路仪表','中网格正踩'];
    lines=[['脚下阻力',fixed(f)+' kN'],['推杆反力',fixed(force)+' kN'],['退出单元',String(gone)],['进度',phases[s]]];
    tones=['','','',keyState(s)];
    note=step?'最近一张分离快照在第 '+step+' 步，间距至少 '+fixed(gap)+' mm。两帧之间的间距未作证明。':
      '模拟时间 '+fixed(t,3)+' ms。推杆支座反力按压缩取正。两根指针的量程不同。超过 160 mm 只为观察模型后续运动。';
    break;
  }
  case 'mesh':{
    const [h,a]=d;tag='DeepSeek　/　压头行程';number=fixed(h,3)+' mm';head=['网格','实体总数','退出个数','状态'];
    lines=a.map(([n,s],k)=>[['粗','中','细'][k],['1848','8424','22608'][k],String(n),phases[s]]);
    tones=a.map(r=>keyState(r[1]));
    note='颜色标记退出单元在原始网格上的位置。各次都压到 160 mm。网格会改变计算出的破坏模式，不能用图中格数比较损伤程度。';
    break;
  }
  case 'limits':{
    tag='正踩　/　持续加力';number='200 N/ms';head=['设计','孔边单侧撕穿','整臂断开力'];
    lines=d.map((n,k)=>[names[k],fixed(n)+' kN','未测到']);
    note='这一组用中网格。单侧撕穿后，另一侧仍可能连接。改变加力快慢、网格和材料假设，读数也会变化。';
    break;
  }
 }
 return {idx,ch,tag,number,note,head,lines,focus,tones,tips};
}
function table(view){
 const panel=$('samples');
 if(ui.idx!==view.idx||!panel.rows.length){
    panel.replaceChildren();
    const tr=panel.createTHead().insertRow();
    for(const key of view.head){const th=node('th',key);th.scope='col';tr.append(th)}
    const body=panel.createTBody();
    for(const cols of view.lines){
      const row=body.insertRow();for(let j=0;j<cols.length;j++)row.insertCell();
    }
 }
 view.lines.forEach((cells,k)=>{
   const row=panel.tBodies[0].rows[k];
   row.className=view.head.length===2?'detail':keys[k]===view.focus?'focus':'';
   if(view.tips[k])row.title=view.tips[k];
   cells.forEach((s,j)=>{
      const td=row.cells[j];if(td.textContent!==s)td.textContent=s;
      td.className=j===cells.length-1?view.tones[k]||'':'';
   });
 });
}
function draw(n,force=false){
 n=Math.min(upper(),Math.max(lower(),Math.round(n)));
 if(n===ui.i&&!force)return;
 const v=getView(n);table(v);
 if(ui.idx!==v.idx||force){
   text('chapter',z(v.idx+1)+'　/　'+short[v.idx]);
   text('subheading',v.ch.title);$('evidence').href=v.ch.link;
   for(const [j,b] of [...$('chapters').children].entries())b.setAttribute('aria-current',v.idx===j);
 }
 ui.idx=v.idx;ui.i=n;
 updatePanel(n,v);
 text('kind',v.tag);text('metric',v.number);text('caption',v.note);
 text('time',tc(n)+'.'+z(Math.floor(100*(n%fps)/fps)));
 text('frame','帧 '+z(n,4)+' / 3599');
 $('prev').disabled=n===lower();$('next').disabled=n===upper();
 $('seek').value=n;$('seek').setAttribute('aria-valuetext',tc(n)+' 第 '+n+' 帧');
}
function showProblem(s){$('tip').hidden=!s;text('tip',s||'')}
function freeze(){
 ui.running=false;
 if(!video.paused)video.pause();
 if(ui.raf)cancelAnimationFrame(ui.raf);
 if(ui.monitor&&video.cancelVideoFrameCallback)video.cancelVideoFrameCallback(ui.monitor);
 ui.raf=ui.monitor=0;text('play','播放');
}
function seek(n){
 freeze();draw(n,true);
 if(ui.clip&&video.readyState>=1)video.currentTime=(ui.i-lower()+.22)/fps;
}
function onDecoded(time,exact=false){
 if(!ui.clip||!ui.running||video.seeking)return;
 const raw=fps*time;
 draw(lower()+(exact?Math.round(raw):Math.floor(raw+1.e-6)));
}
function observe(){
 if(!ui.running||!ui.clip)return;
 if(video.requestVideoFrameCallback){
   ui.monitor=video.requestVideoFrameCallback((_,v)=>{onDecoded(v.mediaTime,true);observe()});
 }else{
   ui.raf=requestAnimationFrame(()=>{onDecoded(video.currentTime);observe()});
 }
}
async function toggle(){
 if(ui.running){seek(ui.i);return}
 if(ui.i===upper())seek(lower());
 ui.running=true;text('play','暂停');
 if(ui.clip){
    try{video.playbackRate=+$('speed').value;await video.play();if(ui.running)observe()}
    catch(e){freeze();if(e.name!=='AbortError')showProblem('不能开始播放。可选择本地 MP4 或切到数据模式。')}
 }else{
    let then=performance.now(),x=ui.i;
    const tick=now=>{
       if(!ui.running||ui.clip)return;
       x+=(now-then)/1000*fps*Number($('speed').value);then=now;draw(Math.floor(x));
       if(ui.i>=last)freeze();else ui.raf=requestAnimationFrame(tick);
    };
    ui.raf=requestAnimationFrame(tick);
 }
}
function setControls(clip,frame,verified=false){
 ui.clip=clip;
 text('data',!clip&&ui.restore?'返回视频':'只看数据');
 $('data').disabled=!clip&&!ui.restore;
 const a=lower(),b=upper();
 $('seek').min=a;$('seek').max=b;
 for(const el of document.querySelectorAll('[data-jump]'))el.disabled=!(a<=+el.dataset.jump&&+el.dataset.jump<=b);
 $('blank').hidden=!!clip;$('screen').hidden=!clip;
 $('mute').disabled=!clip||clip.id==='compare';$('expand').disabled=!$('stage').requestFullscreen;
 text('status',clip?(clip.width===3840?'4K':'1080p')+'　·　24 fps'+(verified?'　·　文件已核对':''):'数据模式　·　24 fps');
 text('origin',clip?clip.file+'　/　'+(clip.last-clip.first)/fps+' 秒　'+(a||b!==last?'总片 '+tc(a)+' 至 '+tc(b+1)+'。按“只看数据”可查其他章节。':'完整回放'):
      (ui.restore?'可查七节数据。点“返回视频”回到对应画面。':'只看数据　/　3600 帧。点“选择本地视频”可同步观看。'));
 draw(frame,true);
}
function reset(){
 freeze();ui.token++;
 video.onerror=video.onloadedmetadata=null;
 video.removeAttribute('src');video.load();
 if(ui.blob){URL.revokeObjectURL(ui.blob);ui.blob=null}
}
function dataMode(msg=''){
 const frame=ui.i<0?408:ui.i;
 reset();setControls(null,frame);showProblem(msg);
}
function loadMovie(clip,url,verified=false,fallback=null,frame=clip.first){
 reset();const token=ui.token,local=url;
 if(typeof url!=='string'){ui.blob=URL.createObjectURL(url);url=ui.blob}
 text('status','正在核对视频时长');showProblem('');
 video.onloadedmetadata=()=>{
    if(ui.token!==token)return;
    if(video.videoWidth!==clip.width||video.videoHeight!==clip.width*9/16||
       Math.abs(video.duration-(clip.last-clip.first)/fps)>.03){
       if(fallback)fallback();else dataMode('分辨率或时长与项目记录不符，已切换为只读帧表。');return;
    }
    ui.restore={clip,local,verified};
    setControls(clip,frame,verified);
    video.playbackRate=+$('speed').value;
    seek(frame);
 };
 video.onerror=()=>{if(ui.token===token){if(fallback)fallback();else dataMode('视频未能解码。可重新选择原片。')}};
 video.src=url;video.load();
}
async function selected(f){
 if(!f)return;
 const clip=files.find(r=>r.bytes===f.size);
 if(!clip){showProblem('文件大小与项目记录不符。请选择未经转码的合辑或支持的单段视频。');return}
 freeze();showProblem('');
 const token=++ui.token;
 try{
    text('status','正在本机核对文件');
    if(!window.crypto?.subtle){dataMode('当前浏览器无法核对文件摘要。可使用支持本地文件校验的浏览器。');return}
    const hash=await crypto.subtle.digest('SHA-256',await f.arrayBuffer());
    if(ui.token!==token)return;
    const code=Array.from(new Uint8Array(hash),k=>k.toString(16).padStart(2,'0')).join('');
    if(code!==clip.sha256){dataMode('视频摘要与发布记录不符，已停止画面同步。');return}
    loadMovie(clip,f,true);
 }catch(e){if(ui.token===token)dataMode('本机无法核对这份文件，已切换为只读帧表。')}
}
function jump(parent,title,n){
 const b=node('button',title);b.dataset.jump=n;b.onclick=()=>seek(n);parent.append(b);return b;
}
$('windowSize').onchange=()=>draw(ui.i,true);
for(const [i,c] of chapters.entries()){
 const b=jump($('chapters'),null,c.first),row=node('span');row.className='chap';
 row.append(node('b',tc(c.first)),node('small',(c.last-c.first)/fps+' s'));
 b.append(row,node('span',short[i]));b.title=c.title;
}
for(const [title,n] of marks)jump($('tags'),title,n);
$('browse').onclick=()=>$('movie').click();
$('movie').onchange=async e=>{const f=e.target.files[0];e.target.value='';await selected(f)};
$('data').onclick=()=>{
 if(ui.clip){ui.restore.frame=ui.i;dataMode();return}
 if(!ui.restore)return;
 const {clip,local,verified,frame}=ui.restore;
 const dest=ui.i>=clip.first&&ui.i<clip.last?ui.i:frame??clip.first;
 loadMovie(clip,local,verified,null,dest);
};
$('play').onclick=toggle;$('prev').onclick=()=>seek(ui.i-1);$('next').onclick=()=>seek(ui.i+1);
$('speed').onchange=()=>{if(ui.clip)video.playbackRate=+$('speed').value};
$('mute').onclick=()=>{video.muted=!video.muted;text('mute',video.muted?'取消静音':'静音')};
$('expand').onclick=()=>{if(!document.fullscreenElement)$('stage').requestFullscreen();else document.exitFullscreen()};
video.onclick=toggle;
video.onended=()=>{if(ui.clip){freeze();draw(upper())}};
video.onpause=()=>{if(ui.clip&&video.paused&&ui.running&&!video.ended)freeze()};
$('seek').oninput=e=>seek(+e.target.value);
document.addEventListener('keydown',e=>{
 if(e.altKey||e.ctrlKey||e.metaKey||e.target.tagName==='SELECT')return;
 if(e.code==='ArrowLeft'||e.code==='ArrowRight'){e.preventDefault();seek(ui.i+(e.code==='ArrowLeft'?-1:1))}
 if(e.code==='Space'&&e.target.tagName!=='BUTTON'){e.preventDefault();toggle()}
});
document.addEventListener('visibilitychange',()=>{if(document.hidden)freeze()});
$('tsv').onclick=()=>{
 const v=getView(ui.i);
 const list=[['总片帧号','秒','章节',v.tag],[''+ui.i,(ui.i/fps).toFixed(6),v.ch.title,v.number],[],v.head,...v.lines,[],[v.note],[v.ch.link]];
 if(v.ch.id==='force')list.push([],...instrumentCSV(ui.i));
 if(v.ch.id==='compare')list.push([],...sectionCSV(ui.i));
 const csv='\ufeff'+list.map(a=>a.map(x=>'"'+String(x).replaceAll('"','""')+'"').join(',')).join('\r\n')+'\r\n';
 const link=node('a');link.href=URL.createObjectURL(new Blob([csv],{type:'text/csv;charset=utf-8'}));
 link.download='pedal-frame-'+z(ui.i,4)+'.csv';link.click();setTimeout(()=>URL.revokeObjectURL(link.href),1000);
};
function discover(){
 const near=files.filter(q=>['compact','full','preview'].includes(q.id));
 const check=()=>{
   const next=near.shift();
   if(!next){dataMode();return}
   loadMovie(next,next.file,false,check);
 };
 if(location.protocol==='file:')check();else dataMode();
}
setControls(null,408);
discover();
