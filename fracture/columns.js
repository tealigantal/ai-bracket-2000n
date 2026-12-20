'use strict';
const $=id=>document.getElementById(id), data=JSON.parse($('data').textContent);
const tests={stroke:['压头推进','mm','压头行程',94],rise:['持续加力','kN','踏面正中脚力',15.94],
             keep:['保持 15 kN','ms','达到设定力后',7.1],
             rise16:['持续加力 · 粗网格复核','kN','踏面正中脚力',15.94],
             keep16:['保持 15 kN · 粗网格复核','ms','达到设定力后',7.1],
             rise4:['持续加力 · G2 至 G4','kN','踏面正中脚力',15.94],
             keep4:['保持 15 kN · G2 至 G4','ms','达到设定力后',7.1]};
const grid=['粗网格','中网格','细网格','加密 G4'];
const meshIndex=i=>i+(mode.endsWith('4')?1:0);
let design='deepseek',mode='stroke',scene=[],choose,frame=0,at=0,upper=0,low=0,last;
function element(tag,cls,content){
 const n=document.createElement(tag); if(cls)n.className=cls;
 if(content!=null)n.textContent=content;return n;
}
for(const [id,text] of Object.entries(data.labels)){
 const button=element('button','',text);button.dataset.key=id;
 button.onclick=()=>{stop();design=id;load(false)};$('tabs').append(button);
}
for(const id of Object.keys(data.runs))$('test').add(new Option(tests[id][0],id));
const ns='http://www.w3.org/2000/svg';
function graphic(tag,attrs){
 const node=document.createElementNS(ns,tag);
 for(const [k,v] of Object.entries(attrs))node.setAttribute(k,v);
 return node;
}
function section(i,model,record){
 const root=element('article'),top=element('div','pad top'),count=element('div','small');
 count.append(element('b','count',model.total.toLocaleString('en-US')),' 个实体');
 top.append(element('h2','',grid[meshIndex(i)]),count);root.append(top);
 const svg=graphic('svg',{viewBox:'0 0 64 52',role:'group','aria-label':grid[meshIndex(i)]+'销孔和推杆销投影'});
 svg.setAttribute('tabindex','0');
 svg.setAttribute('aria-keyshortcuts','ArrowLeft ArrowRight ArrowUp ArrowDown');
 const defs=graphic('defs',{}),pattern=graphic('pattern',{id:'stripe'+i,width:1.16,height:1.16,
  patternUnits:'userSpaceOnUse',patternTransform:'rotate(35)'});
 pattern.append(graphic('rect',{width:1.16,height:1.16,fill:'#fbb661'}),
                graphic('rect',{width:.44,height:1.16,fill:'#674122'}));
 const clip=graphic('clipPath',{id:'bounds'+i});clip.append(graphic('rect',{x:6,y:0,width:52,height:52}));
 defs.append(pattern,clip);svg.append(defs);
 const group=graphic('g',{'clip-path':'url(#bounds'+i+')'});svg.append(group);
 const events=new Map(record.events.map(([e,x,s])=>[e,{x,s}]));
 const cells=model.columns.map(([p,poly,ids],j)=>{
   const points=poly.map(([x,z])=>(x-43)+','+(26-z)).join(' ');
   const fill=p===5?'#915c2f':'#547387';
   const rect=graphic('polygon',{points,fill,'data-index':j});
   const info=graphic('title',{});info.textContent=(p===5?'推杆销':'踏板臂')+'，沿厚度 '+ids.length+' 层';
   rect.append(info);group.append(rect);
   const hits=ids.map(([e])=>events.get(e)?.x).filter(x=>x!==undefined);
   rect.addEventListener('click',()=>select(i,j));
   const center=poly.reduce((v,[x,z])=>[v[0]+x/4,v[1]+z/4],[0,0]);
   return {p,rect,ids,fill,hits,center};
 });
 // Terminal labels are independent of the visible slice and element count.
 for(const [x,y,t] of [[3,27,'−x'],[61,27,'+x']]){
   const txt=graphic('text',{x,y,fill:'#a9c4cf','font-size':2.4,'text-anchor':'middle'});
   txt.textContent=t;svg.append(txt);
 }
 svg.addEventListener('focus',()=>{if(choose?.i!==i)select(i)});
 svg.addEventListener('keydown',ev=>{
   const motion={ArrowLeft:[-1,0],ArrowRight:[1,0],ArrowUp:[0,1],ArrowDown:[0,-1]}[ev.key];
   if(!motion)return;
   ev.preventDefault();
   const [x,z]=choose.cell.center,[u,v]=motion;
   let best=Infinity,which=choose.j;
   cells.forEach(({center:[a,b]},k)=>{
     const along=u*(a-x)+v*(b-z),across=Math.abs(u*(b-z)-v*(a-x));
     const metric=along+across*2.45;
     if(along>1e-5&&metric<best){best=metric;which=k}
   });
   select(i,which);
 });
 root.append(svg);
 const pad=element('div','pad'),stats=element('div','space'),status=element('div','stat'),
 num=element('div','rn'),hint=element('div','small'),links=element('div','nums');
 stats.append(status,num);pad.append(stats,hint,links);root.append(pad);
 for(const [label,key] of [['首次退出','first'],['孔边单侧撕穿','cut']]){
   const cell=element('div');cell.append(element('div','small',label));
   const marker=record[key];
   if(marker!=null){
     const b=element('button','jump',fmt(marker,3));b.title='跳到'+label+'的计算步';
     b.onclick=()=>{stop();go(marker);if(key==='first')select(i)};
     cell.append(b);
   }else cell.append(element('span','inactive',record.stopped?'不判读':'未观察到'));
   links.append(cell);
 }
 const inspect=element('div','inspect');root.append(inspect);
 $('cards').append(root);
 return {root,svg,record,cells,status,num,hint,events,i,inspect,mutable:cells.filter(c=>c.hits.length)};
}
function fmt(x,digits=2){return x.toFixed(digits)+' '+tests[mode][1]}
function select(i,j,layer){
 const s=scene[i];if(choose){choose.cell.rect.classList.remove('active');choose.s.root.classList.remove('chosen')}
 s.root.classList.add('chosen');
 if(j===undefined){
   const soon=Math.min(...s.record.events.map(e=>e[1]));
   const k=s.cells.findIndex(c=>c.hits.includes(soon));
   const firstArm=s.cells.findIndex(c=>c.p===0);
   j=k>=0?k:firstArm;
 }
 const cell=s.cells[j];
 if(layer===undefined){
   layer=0;let earliest=Infinity;
   cell.ids.forEach(([e],l)=>{const v=s.events.get(e);if(v&&v.x<earliest){earliest=v.x;layer=l}});
 }
 choose={s,cell,i,j,layer};
 cell.rect.classList.add('active');
 $('layers').replaceChildren();
 cell.ids.forEach(([id,a,b],l)=>{
   const btn=element('button');btn.style.flex=(b-a)+' 1 0px';btn.title='第 '+(l+1)+' 层　·　单元 '+id;
   btn.setAttribute('aria-label',btn.title);btn.setAttribute('aria-pressed',l===layer);
   btn.onclick=()=>{select(i,j,l);$('layers').children[l].focus({preventScroll:true})};
   $('layers').append(btn);
 });
 detail();
}
function detail(){
 const {s,cell,i,layer}=choose;
 let lost=0;
 const limit=Math.min(at,s.record.end);
 cell.ids.forEach(([e],l)=>{
    const gone=(s.events.get(e)?.x??Infinity)<=limit;
    if(gone)lost++;
    $('layers').children[l].className=(gone?'off ':'')+(l===layer?'selected':'');
 });
 if(s.record.stopped){
   s.inspect.textContent='只显示初始网格';
   $('detail').textContent=data.labels[design]+'　/　'+grid[meshIndex(i)]+'　·　数值中止';
   $('explain').textContent='单元 '+cell.ids[layer][0]+'　·　原始轨迹已保留，停止前后的事件均不参加比较。';
   return;
 }
 const txt=(cell.p===5?'推杆销':'踏板臂')+'　选中列 '+lost+' / '+cell.ids.length+' 层已退出';
 if(s.inspect.textContent!==txt)s.inspect.textContent=txt;
 const [eid,a,b]=cell.ids[layer],ev=s.events.get(eid);
 $('detail').textContent=data.labels[design]+'　/　'+grid[meshIndex(i)]+'　·　'+(cell.p===5?'推杆销':'踏板臂')+
  '　'+lost+' / '+cell.ids.length+' 层已退出';
 const range=v=>String(+v.toFixed(3));
 const label=ev?(ev.x<=limit?'已退出，发生在 ':'尚未退出，将在 ')+fmt(ev.x,4)+'　·　第 '+ev.s+' 步':'截至本次终点未退出';
 const msg='第 '+(layer+1)+' 层　·　单元 '+eid+'　·　y 从 '+range(a)+' 到 '+range(b)+' mm　·　'+label;
 if($('explain').textContent!==msg)$('explain').textContent=msg;
}
function paint(){
 $('read').textContent=fmt(at,3);$('seek').setAttribute('aria-valuetext',$('read').textContent);
 for(const {record:r,mutable,status,num,hint,i} of scene){
   if(r.stopped){
     status.textContent='数值中止';status.className='stat warn';num.textContent='不判读';
     hint.textContent='仅显示初始网格，已排除该轨迹';
     continue;
   }
   const h=Math.min(at,r.end);
   const gone=r.events.filter(e=>e[1]<=h).map(e=>e[0]);
   const outside=r.outside.filter(x=>gone.includes(x)).length;
   for(const c of mutable){
      const n=c.hits.filter(v=>v<=h).length;
      c.rect.setAttribute('fill',n===0?c.fill:n===c.ids.length?'#ff7365':'url(#stripe'+i+')');
   }
   const hit=k=>r[k]!=null&&h>=r[k];
   const tag=hit('span')?'整臂路径中断':hit('pin')?'推杆销路径中断':hit('cut')?'孔边单侧撕穿':
             gone.length?'局部单元退出':'尚无单元退出';
   status.textContent=tag;status.className='stat'+(gone.length?' warn':'');
   num.textContent=gone.length+' 个退出';
   const suffix=outside?'　·　其中 '+outside+' 个在窗口外':'';
   hint.textContent=(at>r.end+1e-7?(r.stopped?'数值中止于 ':'已停在 ')+fmt(r.end,3):
     '臂厚 '+2*(meshIndex(i)+1)+' 层，销长 '+8*(meshIndex(i)+1)+' 层')+suffix;
 }
 detail();
}
function go(x){at=Math.min(upper,Math.max(low,x));$('seek').value=at;paint()}
function stop(){if(frame)cancelAnimationFrame(frame);frame=0;$('replay').textContent='从头播放'}
function play(){
 if(frame){stop();return}
 last=performance.now();$('replay').textContent='暂停';go(low);
 function advance(now){
   const ratio=Math.min(1,(now-last)/12400);
   let t=ratio;
   if(mode==='stroke')t=ratio<.2?ratio*1.65:ratio<.8?.33+(ratio-.2)*.53:.648+(ratio-.8)*1.76;
   if(mode.startsWith('rise'))t=ratio<.22?ratio*3.5:.77+(ratio-.22)*(.23/.78);
   go(low+t*(upper-low));if(ratio<1)frame=requestAnimationFrame(advance);else stop();
 }
 frame=requestAnimationFrame(advance);
}
function load(reset=true){
 const rows=data.runs[mode][design];const entry=tests[mode];
 $('cards').replaceChildren();choose=null;
 scene=rows.map((r,i)=>section(i,data.mesh[design][meshIndex(i)],r));
 for(const b of $('tabs').children)b.setAttribute('aria-pressed',b.dataset.key===design);
 low=mode.startsWith('keep')?Math.min(0,Math.floor(Math.min(...rows.map(q=>q.first??0)))):0;
 upper=mode==='stroke'?160:Math.ceil(Math.max(...rows.map(q=>q.end))*10)/10;
 $('seek').min=low;$('seek').max=upper;$('seek').step=.001;
 $('unit').textContent=entry[2];$('zero').textContent=fmt(low,0);$('upper').textContent=fmt(upper,1);
 $('message').textContent=mode==='stroke'?'三次都按同一压头行程对齐。首次退出和单侧撕穿的数字可跳转到对应积分步。':
  (mode.startsWith('rise')?'三组都从零加力，平滑起步后每毫秒加 200 N。':'脚力升到 15 kN 后保持，从达到设定值开始计时。')+
  (mode.endsWith('16')?'粗网格每 16 步重建接触候选，中、细网格仍用原记录。':'')+
  '到达行程上限后保留末态。数值中止的工位只显示初始网格。';
 const initial=rows.findIndex(r=>r.events.length>0&&!r.outside.length);
 select(initial<0?1:initial);go(reset?entry[3]:at);
}
$('test').onchange=()=>{stop();mode=$('test').value;load()};
$('seek').oninput=()=>{stop();go(+$('seek').value)};
$('replay').onclick=play;
load();
