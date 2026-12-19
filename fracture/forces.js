'use strict';
const $=s=>document.getElementById(s);
const {profiles,records}=JSON.parse($('records').textContent);
const people={doubao:'豆包',qwen:'Qwen',deepseek:'DeepSeek',kimi:'Kimi'};
const methods={hull:'实体间距对照',ring:'整圈分力',surface:'三维面搜索',smooth:'三维曲面搜索',dense:'加密孔壁取样',axis:'初版轴心',fixed:'固定配对'};
const groups={centre160:'正踩 · 160 mm',right160:'右偏 35 · 160 mm',centre300:'正踩 · 延长到 300 mm'};
const stops={numerical_limit:'网格畸变中止',contact_search:'接触搜索中止',patch_lost:'加载面脱离',
             face_turned:'踏面背转',crossed_fork:'越过推杆位置',shoe_free:'踏面路径断开',arm_span:'踏板臂断开'};
const colors=['#006c60','#a44b05','#245bb5','#823e97','#7d6120','#545e77','#6e3b24'];
let series=[],channel='foot',span=160,pad=0,plotWidth=0,pinned=null;
const valid=(r)=>r.stage!=='censored_numerics';
function options(id,labels,allowed){
  const target=$(id),was=target.value;
  const keys=Object.keys(labels).filter(k=>allowed(k));
  if(!keys.length)throw Error('Missing condition '+id);
  target.replaceChildren(...keys.map(k=>new Option(labels[k],k)));
  target.value=keys.includes(was)?was:keys[0];
}
function pretty(value,digits=2){return value==null?'—':(value/1000).toFixed(digits)}
const variants={
  mesh:{title:'同一设计看网格',heading:'网格',list:{coarse:'粗 · 1848',main:'中 · 8424',fine:'细 · 22608'}},
  metal:{title:'同一设计看材料',heading:'材料假设',list:{main:'参考参数',short:'较早破坏',long:'较晚破坏',soft:'低硬化',hard:'高硬化'}},
  speed:{title:'同一设计看速度',heading:'压头速度',list:{main:'2 mm/ms',half_speed:'1 mm/ms',quarter_speed:'0.5 mm/ms'}}
};
const modes={design:'同一工况看各家',algorithm:'同一设计看算法'};
for(const [key,v] of Object.entries(variants)){
  const allowed=records.filter(r=>Object.hasOwn(v.list,r.profile));
  const groups={};
  for(const r of allowed){
    const k=[r.solver,r.name,r.where,r.limit].join('/');
    (groups[k]??=[]).push(r);
  }
  v.pool=Object.values(groups).filter(a=>a.length>=2&&a.some(r=>r.profile==='main')).flat();
  if(v.pool.length)modes[key]=v.title;
}
function apply(){
  pinned=null;
  const mode=$('mode').value,variant=variants[mode],all=mode==='design',keys=all?methods:people;
  $('axis').firstChild.nodeValue=all?'接触算法':'踏板方案';
  $('variant').firstChild.nodeValue=variant?'接触算法':'网格和材料假设';
  const sel=all?'solver':'name',compare=variant?'profile':all?'name':'solver';
  const data=variant?variant.pool:records;
  options('solver',keys,k=>data.some(r=>r[sel]===k));
  let set=data.filter(r=>r[sel]===$('solver').value);
  options('condition',groups,k=>set.some(r=>r.where+r.limit===k));
  set=set.filter(r=>r.where+r.limit===$('condition').value);
  const filter=variant?'solver':'profile';
  options('profile',variant?methods:profiles,k=>set.some(r=>r[filter]===k));
  set=set.filter(r=>r[filter]===$('profile').value);
  const order=variant?variant.list:all?people:methods;
  series=Object.keys(order).flatMap((key,i)=>set.filter(r=>r[compare]===key)
                                       .map(r=>({...r,color:colors[i],label:order[key]})));
  if(set.length!==series.length||!series.length)throw Error('Case lookup failed');
  span=series[0].limit;
  $('seek').max=span*10;
  let note=span===300?'延长行程超出原模型的 160 mm，只观察数学模型能否分离。':'正踩和偏踩都从未受损状态开始，行程包括压头弹簧压缩。';
  if(mode==='mesh')note+=' 网格名称后的数字为整套实体单元数。';
  if(mode==='metal')note+=' 材料选型保持交卷原样，只改变失效或硬化参数。';
  if(series.some(r=>r.solver==='hull'))note+=' 实体间距对照在整圈分力基础上加入金属间短程斥力。';
  if(series.some(r=>r.solver==='ring'))note+=' 整圈分力的部分中网格快照存在金属穿透。';
  if(series.some(r=>!valid(r)))note+=' 棕色方块处计算中止，后续状态未知。';
  if(series.some(r=>r.profile.startsWith('qt')))note+=' 仅两款方案使用了 Q 材料。';
  const hit=series.filter(r=>valid(r)&&r.span!=null).length;
  const count=series.filter(valid).length;
  const first=document.createElement('strong');
  first.textContent=hit?'有 '+hit+' 组发生踏板臂或踏面的金属路径中断。':count?'未观察到踏板臂或踏面的金属路径完全中断。':'所选算例均遇到计算限制。';
  $('context').replaceChildren(first,' '+note+' 只显示已有记录，线条在最后一个完整区间结束。');
  render();
}
const pieces={arm:'踏板臂',output:'推杆销',pivot:'主轴',pad:'踏面',left:'左吊耳',right:'右吊耳'};
function event(r){
  if(!valid(r))return stops[r.stop]||'数值中止';
  if(r.span!=null)return '整段路径中断';
  if(r.pin!=null)return '销轴路径中断';
  if(r.cut!=null)return r.both?'孔边两侧撕穿':'孔边单侧撕穿';
  if(r.loss!=null)return (pieces[r.part]||'')+'局部破坏';
  return stops[r.stop]||'未见局部破坏';
}
function render(){
  const force=channel==='foot'?'脚下阻力':'推杆反力';
  $('title').textContent=force+'随压头行程的变化';
  for(const k of ['foot','fork'])$(k).setAttribute('aria-pressed',k===channel);
  const titles=[variants[$('mode').value]?.heading||($('mode').value==='design'?'设计':'算法'),'当前'+(channel==='foot'?'脚力':'推力'),'脚力峰值¹','局部破坏前','撕穿前脚力','撕穿行程','本次结果','原表'];
  const table=$('sheet');
  table.replaceChildren();
  function div(cls,txt){
    const el=document.createElement('div');
    el.className=cls;el.textContent=txt;return el;
  }
  const top=div('row labels','');
  titles.forEach((t,i)=>top.append(div(i===7?'link':'',t+(i>=1&&i<=4?' kN':i===5?' mm':''))));
  table.append(top);
  series.forEach(r=>{
    const row=div('row','');row.style.setProperty('--color',r.color);
    const first=div('name','');
    const btn=document.createElement('button');
    btn.type='button';btn.textContent=r.label;
    btn.setAttribute('aria-label','突出显示 '+r.label+' 的曲线');
    btn.setAttribute('aria-pressed',pinned===r);
    btn.prepend(div('chip',''));first.append(btn);row.append(first);
    btn.onclick=()=>{
      pinned=pinned===r?null:r;
      render();
      table.querySelectorAll('.name button')[series.indexOf(r)].focus({preventScroll:true});
    };
    if(pinned&&pinned!==r)row.classList.add('fade');
    function cell(i,v){
      const c=div(i===1?'read cell':'cell','');
      const small=document.createElement('small');small.textContent=titles[i];
      const data=document.createElement('span');data.textContent=v;
      c.append(small,data);row.append(c);
      return data;
    }
    r.read=cell(1,'');
    cell(2,valid(r)?pretty(r.peak):'—');
    const loss=cell(3,valid(r)?pretty(r.pre):'—');
    if(valid(r)&&pieces[r.part]){
      const part=document.createElement('span');
      part.className='part';part.textContent=pieces[r.part]+'先坏';
      loss.append(part);
    }
    cell(4,valid(r)?pretty(r.cutForce):'—');
    const mark=cell(5,'—');
    if(valid(r)&&r.cut!=null){
      const jump=document.createElement('button');
      jump.type='button';jump.className='linkSeek';jump.textContent=r.cut.toFixed(1);
      jump.setAttribute('aria-label',r.label+'，定位到撕穿行程 '+jump.textContent+' 毫米');
      jump.onclick=()=>{$('seek').value=Math.round(r.cut*10);paint()};
      mark.replaceChildren(jump);
    }
    row.append(div('state'+(valid(r)?'':' warn'),event(r)));
    const a=document.createElement('a');
    a.className='link';a.target='_blank';a.rel='noopener';
    a.href='https://github.com/tealigantal/ai-bracket-2000n/blob/main/results/fracture/'+r.source;
    a.textContent='CSV';a.setAttribute('aria-label',r.label+' 原始区间均值 CSV');
    row.append(a);table.append(row);
  });
  paint();
}
function paint(){
  if(!series.length)return;
  const can=$('chart'),dpr=window.devicePixelRatio||1;
  const w=can.clientWidth,h=can.clientHeight;
  if(w<20||h<20)return;
  const font=Math.max(12,Math.min(20,Math.round(w/90)));
  const ctx=can.getContext('2d');
  can.width=w*dpr;can.height=h*dpr;ctx.scale(dpr,dpr);
  ctx.font=font+'px "Segoe UI",sans-serif';
  pad=font*2.3;plotWidth=w-pad-font*1.2;
  $('seek').style.marginLeft=(pad-8)+'px';
  $('seek').style.width=(plotWidth+16)+'px';
  const height=h-font*3;
  const j=+$('seek').value;
  const label=(j/10).toFixed(1)+' mm';
  $('pos').textContent=label;
  $('seek').setAttribute('aria-valuetext',label);
  const X=i=>pad+i/10/span*plotWidth;
  let low=0,high=1;
  for(const r of series){
    const q=r[channel];
    low=Math.min(low,...q);high=Math.max(high,...q);
    r.read.textContent=pretty(q[j]);
  }
  const step=channel==='foot'?4:16;
  high=step*Math.ceil(high/(step*1000));low=step*Math.floor(low/(step*1000));
  const Y=f=>font+height*(high-f/1000)/(high-low);
  function line(x,y,xx,yy,c,t=1){
    ctx.strokeStyle=c;ctx.lineWidth=t;ctx.beginPath();ctx.moveTo(x,y);ctx.lineTo(xx,yy);ctx.stroke();
  }
  ctx.fillStyle='#49656d';ctx.textAlign='right';ctx.textBaseline='middle';
  for(let f=low;f<=high;f+=step){
    const y=Y(f*1000);
    line(pad,y,w-font*1.2,y,f===0?'#96acaf':'#dce5e3');
    ctx.fillText(f,pad-8,y);
  }
  ctx.textAlign='center';ctx.textBaseline='bottom';
  const dist=span===160?(w<520?40:20):(w<520?75:50);
  for(let x=0;x<=span;x+=dist)ctx.fillText(x,X(x*10),h);
  if(span>160){
    ctx.fillStyle='rgba(221,134,34,.07)';ctx.fillRect(X(1600),font,X(3000)-X(1600),height);
    ctx.fillStyle='#884510';ctx.textAlign='left';ctx.textBaseline='top';
    ctx.fillText('延长段',X(1600)+6,font+3);
    line(X(1600),font,X(1600),font+height,'#cda261');
  }
  const circle=(x,y,r,c,fill)=>{
    ctx.fillStyle=fill;ctx.strokeStyle=c;ctx.lineWidth=2;
    ctx.beginPath();ctx.arc(x,y,r,0,2*Math.PI);ctx.fill();ctx.stroke();
  };
  for(const r of pinned?[...series.filter(k=>k!==pinned),pinned]:series){
    ctx.globalAlpha=!pinned||r===pinned?1:.115;
    const q=r[channel],n=q.length-1;
    const k=r.loss==null||!valid(r)?n:Math.min(n,Math.round(r.loss*10));
    function path(start,end,dashed){
      ctx.beginPath();ctx.lineJoin='round';ctx.lineWidth=w>980?2.4:1.82;
      ctx.setLineDash(dashed?[6,4]:[]);ctx.strokeStyle=r.color;ctx.moveTo(X(start),Y(q[start]));
      for(let i=start+1;i<=end;i++)ctx.lineTo(X(i),Y(q[i]));
      ctx.stroke();ctx.setLineDash([]);
    }
    path(0,k,false);if(k<n)path(k,n,true);
    if(r.loss!=null&&valid(r))circle(X(k),Y(q[k]),4,r.color,'white');
    if(r.cut!=null&&valid(r)){
      const idx=Math.min(n,Math.round(r.cut*10));
      ctx.save();ctx.translate(X(idx),Y(q[idx]));ctx.rotate(Math.PI/4);
      ctx.fillStyle=r.color;ctx.fillRect(-4,-4,8,8);ctx.lineWidth=1;ctx.strokeStyle='white';
      ctx.strokeRect(-4,-4,8,8);ctx.restore();
    }
    if(!valid(r)){ctx.fillStyle='#a24d0f';ctx.fillRect(X(n)-4,Y(q[n])-4,8,8)}
  }
  ctx.globalAlpha=1;
  line(X(j),font,X(j),font+height,'#30484f',1.3);
  for(const r of pinned?[pinned]:series)if(j<r[channel].length)circle(X(j),Y(r[channel][j]),4,'white',r.color);
}
function position(e){
  const x=e.clientX-$('chart').getBoundingClientRect().left;
  $('seek').value=Math.round((x-pad)/plotWidth*span*10);
  paint();
}
options('mode',modes,()=>true);
for(const id of ['mode','solver','condition','profile'])$(id).onchange=apply;
for(const k of ['foot','fork'])$(k).onclick=()=>{channel=k;render()};
$('seek').oninput=paint;
$('chart').onpointerdown=position;
$('chart').onpointermove=e=>{if(e.buttons===1)position(e)};
new ResizeObserver(paint).observe($('chart'));
apply();
