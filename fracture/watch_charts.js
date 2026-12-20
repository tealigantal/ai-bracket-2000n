'use strict';
// Data-only view. Each panel is driven by the stopped time of each station.
// A graph ends at its last actual observation. The cursor can go on without it.
const ink=['#73efcf','#86c4ff','#ffc06c','#d4a9ff'];
const paper='#f0f7fa',muted='#b0c4cd',gridLine='#29414d';
function cellAt(frame,k){
  const {series,indices,windows}=source.channels;
  const a=series[k],n=indices[frame][k],w=+$('windowSize').value,col=windows.indexOf(w)+1;
  const reading=a[n][col],start=n>=w?a[n-w][0]:null,end=n?a[n][0]:null;
  return {a,n,w,col,reading,start,end};
}
function instrumentCSV(frame){
  const cols=[['设计','工位时刻 ms','平均批次','取样起点 ms','取样终点 ms','推杆反力 kN']];
  names.forEach((key,k)=>{
    const {w,reading,start,end}=cellAt(frame,k);
    cols.push([key,fixed(frames[frame][3][k][4],8),
      w,start??'',start==null?'':end,reading??'']);
  });
  cols.push(['最近完整批次按时长加权，不足时留空。正值表示压缩。']);
  return cols;
}
function meter(frame){
  const wrap=$('loadCells');
  if(!wrap.children.length){
    names.forEach((key,k)=>{
      const cell=node('span',key);cell.style.color=ink[k];
      cell.append(node('b',''));wrap.append(cell);
    });
  }
  const times=new Set();
  names.forEach((key,k)=>{
    const {w,start,end,reading}=cellAt(frame,k);
    const v=reading==null?'—':fixed(reading);
    const cell=wrap.children[k];
    if(cell.lastChild.textContent!==v)cell.lastChild.textContent=v;
    const interval=start==null?'未满 '+w+' 批':fixed(start,3)+' – '+fixed(end,3)+' ms';
    times.add(interval);cell.title=interval;
  });
  text('interval',times.size===1?[...times][0]+'　/　'+$('windowSize').value+' 批平均':
       '各工位按停止时刻取样，导出可查看各自时间。');
}
function layersAt(i,k){
  const bits=frames[i][1][k][3];
  return Array.from({length:12},(_,b)=>(bits>>b)&1);
}
function sectionCSV(frame){
  const out=[['销孔一侧，0 表示保留，1 表示退出'],['设计','厚度原始坐标 mm','孔内侧列','中间列','外缘列']];
  names.forEach((key,k)=>{
    const bits=layersAt(frame,k);
    for(let layer=0;layer<4;layer++){
       out.push([key,(-6+3*layer)+' 至 '+(-3+3*layer),...bits.slice(3*layer,3*layer+3)]);
    }
  });
  out.push(['这里只观察 12 个单元，撕穿状态另按整个三维模型判断。']);
  return out;
}
function stripDiagram(i){
  const wrap=$('sections');
  if(!wrap.children.length){
    names.forEach((key,k)=>{
      const cell=node('div'),tag=node('span',key);
      tag.style.color=ink[k];cell.append(tag);
      const group=node('div');group.className='slots';group.setAttribute('role','img');
      for(let j=0;j<12;j++)group.append(node('i'));
      cell.append(group);wrap.append(cell);
    });
  }
  names.forEach((key,k)=>{
    const bits=layersAt(i,k),group=wrap.children[k].lastChild;
    if(group.dataset.bits===bits.join(''))return;
    group.dataset.bits=bits.join('');
    let detail=[key+'　从孔边到外缘'];
    bits.forEach((lost,j)=>{
      const el=group.children[j];
      el.classList.toggle('gone',!!lost);
      const layer=Math.floor(j/3)+1,col=j%3+1;
      const status=lost?'退出':'保留';
      el.title='第 '+layer+' 层，第 '+col+' 列，'+status;
      detail.push(el.title);
    });
    group.setAttribute('aria-label',detail.join('。'));
  });
}
function updatePanel(i,v){
  const isForce=v.ch.id==='force';
  $('meter').hidden=!isForce;
  if(isForce)meter(i);
  $('ligament').hidden=v.ch.id!=='compare';
  if(!$('ligament').hidden)stripDiagram(i);
  if(ui.clip)return;
  drawPlot(i,v);
}
function drawPlot(i,v){
  const c=v.ch.id,d=frames[i],out=[];
  const label=(x,y,s,size=20,color=paper,anchor='start',bold=500,mono=false)=>{
    const esc=String(s).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;');
    out.push('<text x="'+x+'" y="'+y+'" font-size="'+size+'" font-weight="'+bold+'" text-anchor="'+anchor+
      '" fill="'+color+'"'+(mono?' font-family="Consolas,monospace"':'')+'>'+esc+'</text>');
  };
  const line=(x1,y1,x2,y2,stroke=gridLine,width=1)=>out.push(
    '<path d="M'+x1+' '+y1+'L'+x2+' '+y2+'" stroke="'+stroke+'" stroke-width="'+width+'"/>');
  const dot=(x,y,color,r=5)=>out.push('<circle cx="'+x+'" cy="'+y+'" r="'+r+'" fill="'+color+'"/>');
  const heading=(title,right=v.number)=>{
    label(25,43,title,25,paper,'start',650);label(695,43,right,25,ink[0],'end',650);
    line(25,62,695,62);
  };
  const note=s=>label(25,385,s,18,muted);
  const x0=151,x1=568;
  // Small multiples use one domain per metric and show only observed records.
  function strips(rows,left,right,values){
    const pos=x=>x0+(x-left)/(right-left)*(x1-x0);
    const height=262/rows.length,top=79;
    for(let j=0;j<=4;j++){
      const x=left+(right-left)*j/4,px=pos(x);
      line(px,top,px,340);label(px,362,values(x),18,muted,'middle',500,true);
    }
    rows.forEach(({name,points,range,color,focus},k)=>{
      const base=top+height*(k+1)-6;
      const posY=a=>base-(height-11)*(a-range[0])/(range[1]-range[0]);
      const y=base-height/2+15;
      label(25,y,name,21,color,'start',focus?800:600);
      if(focus)line(13,y-18,13,y+3,color,4);
      line(x0,posY(0),x1,posY(0),gridLine,1.4);
      const valid=points.filter(p=>p[0]>=left&&p[0]<=right&&p[1]!=null);
      if(!valid.length){label(695,y,'—',22,muted,'end');return}
      const at=valid.at(-1),sx=pos(at[0]),sy=posY(at[1]);
      // Keep batch means as steps. No extrapolation at the last sample.
      let path='M'+pos(valid[0][0])+' '+posY(valid[0][1]);
      for(const [x,val] of valid.slice(1))path+='H'+pos(x).toFixed(2)+'V'+posY(val).toFixed(2);
      out.push('<path d="'+path+'" fill="none" stroke="'+color+'" stroke-width="2.7" stroke-linejoin="round"/>');
      dot(sx,sy,color,4.2);
      label(695,y,fixed(at[1]),26,color,'end',650,true);
    });
  }
  if(c==='force'){
    const t=d[0],start=Math.max(0,t-12),stop=start+12;
    const rows=names.map((name,k)=>{
      const {a,n,col}=cellAt(i,k);
      return {name,points:a.slice(Math.max(1,n-55),n+1).map(q=>[q[0],q[col]]),range:[0,66],color:ink[k],focus:keys[k]===d[2]};
    });
    heading('推杆反力　kN',d[1]?'同力定格　'+v.number:v.number);
    strips(rows,start,stop,x=>fixed(x,1));
    note('模拟时间 ms　/　各行 0 至 66 kN　/　横轴窗口 12 ms');
  }else if(c==='hold'||c==='compare'||c==='transfer'){
    const hold=c==='hold',dual=c==='transfer';
    let history=frames.slice(v.ch.first,i+1);
    if(hold)history=history.filter(q=>q[0]===d[0]);
    const rows=(dual?['脚下阻力','推杆反力']:names).map((name,k)=>{
      const points=history.map(q=>hold?[q[2][k][4],q[2][k][0]]:dual?[q[0],q[k+1]]:[q[0],q[1][k][0]]);
      // At time zero a previously completed batch can precede the force hold.
      const filtered=points.filter((q,j)=>!j||q[0]!==points[j-1][0]);
      return {name,points:filtered,color:dual?ink[2*k]:ink[k],range:hold?[0,66]:dual?[-3,k?66:16]:[0,16]};
    });
    heading(hold?'保持 '+d[0]+' kN　/　推杆反力 kN':dual?'DeepSeek　/　两路读数 kN':'脚下阻力　kN');
    let stop=dual?300:hold?(d[0]===14?60:10):160;
    if(hold)for(const row of rows){
      row.points=row.points.map(q=>[Math.max(0,q[0]),q[1]]);
    }
    strips(rows,0,stop,x=>fixed(x,Number.isInteger(x)?0:1));
    note(hold?'保持时间 ms　/　各行 0 至 66 kN　/　反力取最近四批':
         dual?'行程 mm　/　上行 −3 至 16 kN　/　下行 −3 至 66 kN':'压头行程 mm　/　各行 0 至 16 kN　/　回看 1 mm 的均值');
  }else if(c==='design'){
    heading('四套总成　/　100 点预算','S 级钢臂　12 mm');
    ['设计','吊耳厚度','主轴','推杆销'].forEach((s,k)=>label([25,310,495,690][k],107,s,20,muted,k?'end':'start'));
    d.forEach((row,k)=>{
      const y=158+57*k;
      line(25,y-34,695,y-34);
      label(25,y,names[k],22,ink[k],'start',650);
      label(310,y,row[5]+' mm',23,paper,'end',600,true);
      [row[3],row[4]].forEach(([grade,mm],j)=>label(495+195*j,y,grade+'  Ø'+mm+' mm',23,grade==='Q'?ink[2]:paper,'end',600,true));
    });
    note('S、Q 为题设钢材等级　/　Ø 表示直径');
  }else if(c==='mesh'){
    heading('DeepSeek　/　最先坏在哪里',v.number);
    d[1].forEach(([number,state],k)=>{
      const y=120+92*k,col=[ink[2],ink[0],ink[1]][k],layers=2*(k+1);
      if(k)line(25,y-47,695,y-47);
      label(25,y+6,['粗网格','中网格','细网格'][k],22,col,'start',650);
      for(let j=0;j<layers;j++)line(160,y-26+(j+.5)*52/layers,290,y-26+(j+.5)*52/layers,col,52/layers-2);
      label(320,y+6,layers+' 层',22,paper);
      label(688,y+6,phases[state],24,number?'#ff9d87':muted,'end',650);
    });
    note('短线示意 12 mm 臂厚怎样分层。右侧为三维计算的状态。');
  }else{
    heading('单侧撕穿后，另一侧仍连接','中网格正踩');
    ['设计','首次局部破坏','孔边单侧撕穿'].forEach((s,k)=>label([25,383,688][k],108,s,20,muted,k?'end':'start'));
    d.forEach((tear,k)=>{
      const y=158+57*k;
      line(25,y-34,695,y-34);label(25,y,names[k],22,ink[k],'start',650);
      label(383,y,fixed(source.channels.first[k])+' kN',24,paper,'end',600,true);
      label(692,y,fixed(tear)+' kN',24,ink[k],'end',600,true);
    });
    note('给定动态载荷下的计算结果。实车断裂力未知。');
  }
  const plot=$('plot');plot.innerHTML=out.join('');
  plot.setAttribute('aria-label',v.ch.title+'　'+v.number);
}
