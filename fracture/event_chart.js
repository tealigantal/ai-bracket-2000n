'use strict';
const db=JSON.parse(document.querySelector('#source').textContent);
const $=s=>document.querySelector(s);
const modes=Array.from(document.querySelectorAll('nav button'));
const view={cap:0,name:'deepseek',grid:4,long:false};
function fmt(v,d=2){return Number(v).toFixed(d)}
function parts(r){
  return r.parts.split('+').filter(Boolean).map(k=>db.parts[k]).join('、')
}
function choose(r){
  view.name=r.name;view.grid=r.grid;
  for(const b of $('#rows').children)b.setAttribute('aria-pressed',String(b.dataset.case===r.case));
  const unit=r.unit;
  const body=$('.detail');
  body.replaceChildren();
  function section(title,detail,first=false){
    const box=document.createElement('div');
    for(const [tag,text] of [[first?'h2':'strong',title],['p',detail]]){
      const item=document.createElement(tag);item.textContent=text;box.append(item)
    }
    body.append(box)
  }
  section(db.labels[r.name]+' · G'+r.grid,(view.cap?fmt(view.cap/1000)+' kN 保持':'持续加力')+'，'+unit,true);
  if(!r.used){
    section('未作判读',db.stops[r.stop]+'。不用于破坏、分离或整臂断开判断。');
    return
  }
  const failed=r.loss!=='',open=r.tear!=='',out=r.release!=='';
  section(failed?parts(r)+'最先失效':'未见单元退出',
         (failed?'首失效 '+fmt(r.loss,3)+' '+unit+'。':'')+
         (open?'孔边单侧撕穿 '+fmt(r.tear,3)+' '+unit+'。':'本次有效时段未见孔边单侧撕穿。'));
  if(out){
    section((r.lost_pin_cells?'剩余销体':'推杆销')+'脱开 · '+fmt(r.release,3)+' '+unit,
      '连续两帧的间隙下界为 '+fmt(r.first_gap_mm)+' 和 '+fmt(r.next_gap_mm)+' mm，相隔 '+fmt(r.batch_ms,3)+' ms。')
  }else{
    section('未确认整销分离',r.snapshots<2?
       '本次没有足够的整销分离快照。':'未满足持续分离的几何条件。未确认也不能证明推杆仍在传力。')
  }
  section(db.stops[r.stop]+' · '+fmt(r.end,3)+' '+unit,
     '最后完整批次的踏面位移为 '+fmt(r.last_shoe_mm)+' mm。'+(r.arm===''?'未见整臂断成两段。':'整臂材料路径中断。'))
}
function marker(el,kind,pos,width){
   const i=document.createElement('i');
   i.className=kind;
   i.style.left=pos+'%';
   if(width!==undefined)i.style.width=width+'%';
   el.append(i)
}
function render(){
  const cap=view.cap;
  const rows=db.rows.filter(r=>r.cap_N===cap);
  const grids=Array.from(new Set(rows.map(r=>r.grid)));
  if(!grids.includes(view.grid))view.grid=grids.at(-1);
  const times=rows.filter(r=>r.used).flatMap(r=>[r.loss,r.tear,r.release,r.arm,r.end]).filter(x=>x!=='');
  const lo=cap?0:Math.min(15,Math.floor(Math.min(...times)));
  // Put every observed event inside the initial view. Time-complete records
  // with no further event may extend past it, and are marked by an arrow.
  const relevant=rows.filter(r=>r.used).flatMap(r=>[r.loss,r.tear,r.release,r.arm,r.stop==='time'?'':r.end])
      .filter(v=>v!=='');
  const focus=Math.min(60,Math.max(20,5*Math.ceil(Math.max(0,...relevant)/5)));
  const hi=cap?(view.long?60:focus):Math.max(18,Math.ceil(Math.max(...times)));
  const step=cap?(hi>=40&&hi%10===0?10:5):((hi-lo)>3?1:.5);
  const pct=t=>100*(t-lo)/(hi-lo);
  const ticks=[];
  const axis=$('.axis');axis.replaceChildren();
  for(let t=lo;t<=hi;t+=step){
     ticks.push(t);
     const label=document.createElement('span');
     label.textContent=String(t);label.style.left=pct(t)+'%';axis.append(label)
  }
  for(const b of modes)b.setAttribute('aria-pressed',String(+b.dataset.cap===cap));
  $('#title').textContent=cap?'保持 '+fmt(cap/1000)+' kN，多久会脱开？':'脚力多大，推杆销会脱开？';
  $('#scaleLabel').textContent=cap?'达到目标后计时，单位 ms':'踏面脚力，单位 kN';
  $('#scale').hidden=!cap||focus===60;
  $('#scale').textContent=view.long?'只看前 '+focus+' ms':'显示 60 ms';
  const host=$('#rows');host.replaceChildren();
  for(const r of rows){
    const first=r.grid===grids[0];
    const b=document.createElement('button');
    b.className='line'+(first?' group':'');
    b.dataset.case=r.case;
    function value(s,style){
      const n=document.createElement('span');n.className=style;n.textContent=s;b.append(n);return n
    }
    value(db.labels[r.name],first?'who':'who repeat');
    value('G'+r.grid,'grid');
    const graph=value('','track');graph.setAttribute('aria-hidden','true');
    for(const t of ticks)marker(graph,'tick',pct(t));
    if(r.used){
      const end=Math.min(hi,r.end);
      const band=(from,to,kind)=>{
        if(from!==''&&from<end){
          const a=pct(Math.max(from,lo)),z=pct(Math.min(to,end));
          if(z>a)marker(graph,'bar '+kind,a,z-a)
        }
      };
      band(lo,end,'');band(r.loss,end,'warn');band(r.tear,end,'red');band(r.release,end,'out');
      if(r.end>hi)marker(graph,'more',100);
      else marker(graph,'symbol stop',pct(r.end));
      for(const kind of ['loss','tear','release']){
        if(r[kind]!==''&&r[kind]>=lo&&r[kind]<=hi)marker(graph,'symbol '+kind,pct(r[kind]));
      }
    }
    function entry(k,style){
      const text=r.used?r[k]===''?(k==='release'?'未确认':'未见'):fmt(r[k]):'—';
      const cell=value(text,'value '+(r[k]===''?'none':style));
      if(k==='loss'&&r[k]!==''&&r.parts.split('+').length===1){
        const small=document.createElement('small');small.textContent=parts(r);cell.prepend(small)
      }
      return text
    }
    const a=entry('loss','a'),t=entry('tear','b'),s=entry('release','c'),arm=entry('arm','b');
    const end=value(r.used?fmt(r.end):'停算','ending');
    b.setAttribute('aria-label',db.labels[r.name]+' G'+r.grid+'，首失效 '+parts(r)+' '+a+'，单侧撕穿 '+t+
        '，销脱开 '+s+'，整臂断开 '+arm+'，观察至 '+end.textContent+'，单位 '+r.unit);
    b.onclick=()=>choose(r);
    host.append(b)
  }
  const good=rows.filter(x=>x.used);
  $('#info').textContent='共 '+good.length+' 条有效记录，'+good.filter(x=>x.release!=='').length+
      ' 条确认销脱开，'+good.filter(x=>x.arm!=='').length+' 条整臂断开。'+
      (cap&&!view.long&&matchMedia('(min-width:919px)').matches&&good.some(x=>x.end>hi)?'右箭头表示记录超过 '+hi+' ms。':'');
  choose(rows.find(x=>x.name===view.name&&x.grid===view.grid))
}
for(const b of modes)b.onclick=()=>{view.cap=Number(b.dataset.cap);render()};
$('#scale').onclick=()=>{view.long=!view.long;render()};
matchMedia('(min-width:919px)').addEventListener('change',render);
render();
