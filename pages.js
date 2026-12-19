let current=0,screen=0,mode=0,off=35,peak=5000,angle=59,grid=false,split=false,plastic=false;
let overType='overload',release=false,mag=0,partFocus='';
function closeup(name){
 partFocus=partFocus===name?'':name;
 angle=partFocus==='output'||partFocus==='pivot'?-144:partFocus==='arm'?-52:59;
 split=false;mag=0;drawDetail()
}
function plasticPart(s){
 const r=s.frames[displayKey()]?.state?.fields;
 if(!r||mode!==4)return '';
 const first=Object.keys(r).sort((a,b)=>r[b].peeq-r[a].peeq)[0];
 return r[first].peeq>1.e-8?first:''
}
const fmt=(x,n=3)=>Number(x).toFixed(n);
const num=x=>x==null?'—':fmt(x);
const on=x=>x?' class="on"':'';
const partname={arm:'踏板臂',left:'左支架',right:'右支架',pivot:'枢轴销',output:'推杆销',pad:'踏面板'};
const grade={S:'普通钢',H:'高强钢',A:'铝合金',Q:'调质钢'};
const tabs=['设计总览','试验依据','查看总成','成绩对照','脚力与行程','网格复核','材料对照','间隙对照','过载复核'];
const modes=['零件','强度','加严','间隙','过载'];
const board=$('#main');
function rail(title,sub,end=''){
 return '<div class="rail"><div><h1>'+title+'</h1><p class="sub">'+sub+'</p></div>'+end+'</div>'
}
function item(tag,value,unit,style=''){
 return '<div><div class="sub">'+tag+'</div><strong class="'+style+'">'+value+'<small>'+unit+'</small></strong></div>'
}
function table(header,rows,cls=''){
 return '<table class="'+cls+'"><thead><tr>'+header.map(h=>'<th>'+h+'</th>').join('')+'</tr></thead><tbody>'+rows.map(row=>'<tr>'+row.map(v=>'<td>'+v+'</td>').join('')+'</tr>').join('')+'</tbody></table>'
}
function selectModel(i){
 current=i;angle=59;grid=false;split=false;mag=0;partFocus='';render(2)
}
function selectMode(i){
 mode=i;grid=false;plastic=false;split=false;mag=0;release=false;partFocus='';angle=59;render(2)
}
function status(s){
 if(!s.verdict)return '<span class="rank">对照样件</span>';
 if(DATA.winners.includes(s.name))return '<span class="badge">'+(DATA.winners.length>1?'并列最优':'刚度最优')+'</span>';
 if(s.verdict.status==='eligible')return '<span class="badge">入围</span>';
 return '<span class="badge warn">'+(s.verdict.status==='review'?'待核':'未入围')+'</span>'
}
function overview(){
 let title=samples.length===4?'100 点预算，四家 AI 会把钱花在哪？':'六件承力总成 · 校验工装';
 board.innerHTML=rail(title,'同一套安装空间、推杆接口和踏面位置。成本按单套计，剩余点数不加分。','<div class="meta"><button class="on" onclick="manual(2)">查看三维总成　↗</button></div>')+
  '<div class="grid4">'+samples.map((s,i)=>{
    const d=s.design,b=s.bill;
    return '<article class="card"><div class="mhead"><button style="width:auto" onclick="selectModel('+i+')">'+s.title+'</button><span class="ord">0'+(i+1)+'</span></div>'+
     '<button class="stage small3d" aria-label="查看'+s.title+'的总成" onclick="selectModel('+i+')"><canvas width="832" height="680" id="obj'+i+'"></canvas><span class="cap">六件总成</span><span class="tick">'+fmt(b.metal_g/1000,3)+' kg</span></button>'+
     '<div class="card-body"><div class="money line">成本点<b>'+fmt(b.points,2)+' <small>/ 100</small></b></div><div class="meter"><div style="width:'+Math.min(100,b.points)+'%"></div></div>'+
     '<div class="stats"><div class="line">双支架<b>'+d.cheeks[1]+' mm / 片</b></div><div class="line">枢轴销<b>'+grade[d.pivot[0]]+'　Ø '+d.pivot[1]+'</b></div><div class="line">推杆销<b>'+grade[d.output[0]]+'　Ø '+d.output[1]+'</b></div></div>'+
     '<div class="metric"><div class="line"><span>踏板臂厚度</span><button onclick="selectModel('+i+')">查看试验 →</button></div><strong>'+d.arm[1]+'<small>mm</small></strong></div></div></article>'
  }).join('')+'</div>';
 samples.forEach((s,i)=>solid($('#obj'+i),s,{angle:53,pitch:23,roll:38,fit:.91}))
}
function controls(){
 const C=DATA.controls;
 board.innerHTML=rail('先检查试验台能否识别变形','1500 N 正踩五次，每次峰值保持 5 s。卸载后测踏面中心相对预载零点的位置。','<span class="badge">非参赛校验件</span>')+
 '<div class="detail"><div class="panel"><div class="line"><h2>三件对照 · 卸载后的读数</h2><span class="data-label">mm / 中网格</span></div>'+
 '<svg class="graph" viewBox="0 0 920 474" role="img" aria-label="三个对照件与5毫米线的差异">'+
 [0,1,2,3,4,5,6,7].map((x,i)=>'<line x1="'+(158+x*95)+'" x2="'+(158+x*95)+'" y1="54" y2="421" stroke="'+(x===5?'#ca4322':'#d5dfe2')+'" stroke-width="'+(x===5?3:1)+'" stroke-dasharray="'+(x===5?'7 7':'0')+'"/><text x="'+(158+x*95)+'" y="451" font-size="22" fill="#607888" text-anchor="middle">'+x+'</text>').join('')+
 '<text x="633" y="40" fill="#b33f1d" font-size="22" font-weight="600" text-anchor="middle">5 mm 参考线</text>'+
 ['reference','pliant','weak'].map((k,i)=>{
 const v=C[k][1].from_preload_mm,y=96+127*i;
 return '<text x="16" y="'+(y+30)+'" font-size="24" font-weight="600" fill="#18313c">'+['弹性参考','局部塑性','变形超限'][i]+'</text><rect x="158" y="'+y+'" width="'+Math.max(3,Math.abs(v)*95)+'" height="49" rx="5" fill="'+(i===2?'#da6135':'#098977')+'"/><text x="'+(174+Math.abs(v)*95)+'" y="'+(y+32)+'" fill="#18313c" font-size="25" font-weight="bold">'+fmt(v)+'</text>'
 }).join('')+'</svg><div class="footnote">参考件的微小负值来自卸去预载。重新加回 15 N，参考件的同力残余为 0 mm。塑性对照的具体读数会随网格变化。</div></div>'+
 '<div class="side"><div class="panel"><div class="overline">01　/　整车性能</div><h2 style="margin:9px 0">GB 21670—2025</h2><p class="note">表 3 的 65–500 N 用于规定条件下的整车制动性能试验。这里只模拟踏板，未计算刹车距离。</p></div>'+
 '<div class="panel"><div class="overline">02　/　机械踏板</div><h2 style="margin:9px 0">QC/T 788—2018</h2><p class="note">按公开条文模拟预载测零、加载和卸载。1500 ± 20 N 数值经公开报道交叉核对，未直接取得正式表 2。实物裂纹与损坏检查仍缺失。</p></div>'+
 '<div class="panel grow"><div class="overline">03　/　自设加严赛</div><h2 style="margin:9px 0">2000 N × 三个落脚位置</h2><p class="note">三次独立试验。正踩一次，再分别向左、右偏 35 mm。按最差踩点的加载挠度比较，2% 内并列。</p></div></div></div>'
}
function strip(label,value,ratio,accent){
 return '<div class="strip"><span>'+label+'</span><div><i style="width:'+Math.min(100,Math.max(0,100*ratio))+'%;background:'+(accent||'#157b70')+'"></i></div><strong>'+value+'</strong></div>'
}
function overloaded(s,l){
 return Math.abs(l.peak_mm)>15||l.peeq>.1||s.frames[overType+'_peak'+l.N].state.edges_mm.some(x=>Math.abs(x)>15)
}
function finals(){
 const rows=samples.filter(s=>s.verdict?.worst_mm!=null).sort((a,b)=>a.verdict.worst_mm-b.verdict.worst_mm);
 const winners=rows.filter(s=>DATA.winners.includes(s.name)).map(s=>s.title);
 const subtitle=winners.length?(winners.join('、')+(winners.length>1?' 并列刚度最优':' 刚度最优')):'无最终名次';
 const allElastic=rows.length===4&&rows.every(s=>s.scores.overload.levels.every(r=>r.peeq<=1e-8));
 board.innerHTML=rail('2000 N 偏踩，谁的挠度最小？','中网格 · 相对 15 N 预载的加载位移，单位 mm。越小越硬。与最佳值相差 2% 以内并列。','<h2 class="accent">'+subtitle+'</h2>')+
 '<div class="final-layout"><div class="panel"><h3>所有落脚位置使用独立初始状态</h3>'+
 table(['设计','正踩','左偏','右偏','最差值','结果'],rows.map(s=>{
   const r=s.verdict,U=r.loaded_mm;return [s.title,fmt(U.centre),fmt(U.left),fmt(U.right),'<strong>'+fmt(r.worst_mm)+'</strong>',status(s)]
 }),'bigtable')+'<p class="mini" style="margin-top:13px">先看装配、预算、变形门槛与数值复核。未通过者不进入刚度比较。</p></div>'+
 '<div class="panel"><h3>右偏补测 · 5000 N 卸载后</h3>'+
 table(['设计','峰值塑性位置','零力位移 mm'],rows.map(s=>{
    const fields=s.frames.offset_peak5000.state.fields;
    const hot=Object.keys(fields).sort((a,b)=>fields[b].peeq-fields[a].peeq)[0];
    return [s.title,fields[hot].peeq>1e-8?partname[hot]:'未检出',fmt(s.scores.offset.levels.at(-1).at_zero_mm,5)]
 }),'bigtable')+'<p class="mini" style="margin-top:13px">中网格，零力位移相对初始位置。逐档过载继承塑性历史，结果不计名次。</p></div></div>'+
 '<div class="panel final-note grow"><h2 style="margin-bottom:11px">踏板到底断没断？</h2><p>'+(allElastic?'中网格、理想轴套下逐档正踩至 5000 N，四家均未检出塑性。右偏 35 mm 后，四家均出现局部塑性。<br>':'')+'改动销孔接触条件可能改变正踩判断。<b>断裂未验证。</b> 还需要标定损伤模型并检查真实样件。刚度名次不能评价实车安全。</p></div>'
}
function displayKey(){
 if(mode===1)return release?'proof_release5':'proof_hold5';
 if(mode===2)return (off===0?'centre':off===35?'right':'left')+'_hold1';
 if(mode===4)return overType+'_peak'+peak;
 return ''
}
function stage(s){
 let frame=s.frames[displayKey()];
 const use=!!frame;
 const focusable=plasticPart(s);
 const label=mode===0?(split?'六件分解':'承力总成'):mode===3?'轴孔配合试算':mode===1?(release?'第五次卸载':'第五次保载'):mode===4?(overType==='offset'?'右偏 35 mm · 补测':'正踩 · 过载'):(off===0?'中心踩踏':off===35?'右偏 35 mm':'左偏 35 mm');
 const f=mode===4?peak:mode===1?1500:2000;
 const warp=mode===2&&s.displacements[displayKey().split('_')[0]];
 const desc=partFocus?'单件放大 · '+partname[partFocus]:warp&&mag?'弹性位移 × '+mag+(mag>1?' · 白线为原形':' · 从零力起算'):split?'分解查看 · 原形':'显示原形 · 8,424 单元';
 return '<div class="stage"><canvas id="main3d" width="1632" height="1250"></canvas>'+
 '<div class="hud"><b>'+label+'</b><span>'+(use?desc:'六件实体 · 中行程')+'</span></div>'+
 (use?'<div class="legend">'+(plastic?'等效塑性应变':'等效应力 / 初始屈服')+'<div class="range"></div><div class="line"><span>0</span><span>'+(plastic?'0.1%':'50%')+'</span><span>'+(plastic?'≥0.2%':'≥100%')+'</span></div></div>':'')+
 ((partFocus||focusable)?'<button class="focus-part'+(partFocus?' on':'')+'" onclick="closeup(\''+(partFocus||focusable)+'\')">'+(partFocus?'返回总成':'放大查看'+partname[focusable])+'</button>':'')+
 '<div class="aside"><b>'+(use?(mode===1&&release?'0 N':f+' N'):fmt(s.bill.metal_g/1000,3)+' kg')+'</b>'+(use?(mode===1&&release?'卸载状态':'踏面输入'):'净金属质量')+'</div>'+
 '<div class="tools"><button onclick="orient(4)">正面</button><button onclick="orient(85)">侧面</button><label for="view">视角</label><input type="range" id="view" min="-180" max="180" value="'+angle+'" oninput="orient(+this.value)">'+
 '<button'+on(grid)+' onclick="grid=!grid;drawDetail()">网格</button>'+
 (use?'<button'+on(!plastic)+' onclick="plastic=false;drawDetail()">应力比</button><button'+on(plastic)+' onclick="plastic=true;drawDetail()">塑性应变</button>':'')+
 (mode!==3&&!partFocus?'<button'+on(split)+' onclick="split=!split;mag=0;drawDetail()">'+(split?'装配':'分解')+'</button>':'')+
 (warp&&!partFocus?'<button'+on(mag>0)+' onclick="mag=mag===0?1:mag===1?30:0;split=false;drawDetail()">'+(mag===0?'原形 → 1×':mag===1?'1× → 30×':'30× → 原形')+'</button>':'')+
 (mode===1?'<button onclick="release=!release;drawDetail()">'+(release?'查看受载':'查看卸载')+'</button>':'')+
 '</div></div>'
}
function keyParts(s){
 const d=s.design,b=s.bill.items;
 const notes={
   doubao:'用普通钢加大臂和踏面截面，担心偏踩时踏板臂扭转、踏面边缘变形和输出销弯曲相互影响。',
   qwen:'把预算留给钢臂和支架。预估偏踩挠度约 1.0 至 1.1 mm，担心普通钢推杆销先屈服。',
   deepseek:'用两根调质钢销承受放大的载荷。预计过载时推杆销的弯曲应力最先接近屈服。',
   kimi:'升级推杆销，仍担心偏踩下的踏面与臂端连接处，以及推杆销与孔壁的接触区。'
 };
 const data=[['arm','踏板臂',d.arm[1]+' mm'],['cheeks','双支架',d.cheeks[1]+' mm × 2'],['pad','踏面板',d.pad[1]+' mm'],['pivot','枢轴销','Ø '+d.pivot[1]+' mm'],['output','推杆销','Ø '+d.output[1]+' mm']];
 return '<div class="panel hero">'+item('单套用量 / 100',fmt(s.bill.points,2),'点','accent')+item('剩余预算',fmt(s.bill.margin,2),'点')+'</div>'+
 '<div class="panel grow"><div class="line subhead"><h3>材料与分项核价</h3><span class="data-label">装配及通用件 +6.00</span></div>'+
 table(['部件','材质','厚度或直径','成本点'],data.map(([k,n,m])=>[n,grade[d[k][0]],m,fmt(b[k].points,2)]))+
 '<div class="keyline"></div><p class="note">臂各站全高　<b>'+d.arm.slice(2).join(' / ')+' mm</b></p><p class="note">支架各站全高　<b>'+d.cheeks.slice(2).join(' / ')+' mm</b></p></div>'+
 '<div class="footnote">'+(notes[s.name]?'<b>原稿要点　</b>'+notes[s.name]:'相同安装位、输出叉和踏面位置。费用按毛坯和工序计点，净金属质量另算。')+'</div>'
}
function residual(s){
 const a=s.scores.proof;
 if(!a)return '<div>试验尚未完成</div>';
 return '<div class="panel hero">'+item('第五次受载 / 1500 N',fmt(a.loaded_mm),'mm')+item('卸载相对预载',fmt(a.from_preload_mm,4),'mm','accent')+'</div>'+
 '<div class="panel grow"><h3>从踏面测量，保载 5 s 后卸力</h3>'+historyPlot(s.history.proof)+
 table(['测量项','计算值','参考线'],[['纵向换向',fmt(s.scores.basic.longitudinal_mm)+' mm','≤ 2 mm'],['侧向换向',fmt(s.scores.basic.lateral_mm)+' mm','≤ 4 mm'],['500 N 题设刚度档',fmt(s.scores.stiffness.loaded_mm)+' mm','≤ 5 mm'],['1500 N 同力残余',fmt(Math.abs(a.same_force_mm),5)+' mm','附加读数']])+'</div>'+
 '<div class="footnote">5 mm 强度参考线对应卸载后相对预载零点的绝对读数。负值可能来自撤去预载。重新加回 15 N 后可比较同力残余。</div>'
}
function historyPlot(records){
 const x=t=>78+t/records.at(-1)[0]*610;
 const path='M78 132 '+records.map(([t,f])=>'L'+x(t)+' '+(132-f*91/1500)).join(' ');
 const labels=records.filter((v,i)=>v[1]===1500&&records[i-1][1]===1500).map(([t],i)=>'<text x="'+x(t-2.5)+'" y="162">'+(i+1)+'</text>').join('');
 return '<svg viewBox="0 0 710 169" class="graph" style="max-height:167px"><path d="M78 41H690 M78 132H690" stroke="#d3dfe3" stroke-width="2"/><path d="'+path+'" stroke="#108376" stroke-width="4" fill="none"/><g fill="#56717d" font-size="18"><text x="5" y="46">1500 N</text><text x="31" y="136">0 N</text>'+labels+'</g></svg>'
}
function pressure(s){
 const f=s.frames[displayKey()],r=f.state;
 const a=s.scores[off===0?'centre':off>0?'right':'left'];
 const rows=Object.keys(r.fields).map(k=>{
  let v=r.fields[k].mises_MPa,y=s.geom.parts.find(p=>p.name===k).sy;
  const color='rgb('+ramp(v/y).map(Math.round).join(',')+')';
  const link='<button'+on(k===partFocus)+' onclick="closeup(\''+k+'\')">'+partname[k]+'</button>';
  return strip(link,fmt(v/y*100,1)+' %',v/y,color)
 }).join('');
 return '<div class="seg full">'+[-35,0,35].map(x=>'<button'+on(x===off)+' onclick="off='+x+';drawDetail()">'+(x===0?'正踩':x>0?'右偏 35 mm':'左偏 35 mm')+'</button>').join('')+'</div>'+
 '<div class="panel hero">'+item('加载挠度 · 扣除预载',fmt(a.loaded_mm),'mm','accent')+item('推杆反力幅值',fmt(a.output_N,0),'N')+'</div>'+
 '<div class="panel grow"><div class="line"><h3>各部件峰值应力比</h3><span class="data-label">点部件名可放大</span></div><div class="stress-plot">'+rows+'</div><div class="keyline"></div><p class="note">支架反力　左 <b>'+fmt(r.RF_N.left[2],1)+' N</b>　右 <b>'+fmt(r.RF_N.right[2],1)+' N</b></p></div>'+
 '<div class="footnote">色图按外层单元的积分点最大值显示。位移放大只改变画面。孔边局部峰值对网格敏感，不能单凭颜色判断断裂。</div>'
}
function gaps(s){
 const a=s.gaps[0],b=s.gaps[2],delta=b.center-a.center;
 return '<div class="panel hero">'+item('间隙增至 0.05 mm · 多移',fmt(delta),'mm')+item('扣除 15 N 预载后 · 多移',fmt(delta-b.preload+a.preload),'mm','accent')+'</div>'+
 '<div class="panel grow"><h3>正踩 2000 N · 销孔只压不拉</h3><p class="mini">独立弹性解 · 与零间隙比较 · 单位 mm</p><div style="margin-top:17px">'+table(['径向间隙','±20 N 换向差','总位移','扣除预载后'],s.gaps.map(r=>[fmt(r.gap,2),fmt(r.play),fmt(r.center),fmt(r.center-r.preload)]))+'</div><div class="keyline"></div><p class="note">刚开始踩时，销孔先贴合。预载到 15 N 再置零，大部分间隙运动已被扣除。</p></div>'+
 '<div class="footnote">两处臂孔设置相同的径向间隙，未标定真实车辆。该组未计算塑性历史，不能据此推断卸载残余。</div>'
}
function overload(s){
 const l=s.scores[overType].levels,cur=l.find(x=>x.N===peak);
 const f=s.frames[displayKey()].state.fields;
 const hot=Object.keys(f).sort((a,b)=>f[b].peeq-f[a].peeq)[0];
 return '<div><div class="overbuttons">'+['overload','offset'].map(k=>'<button'+on(overType===k)+' onclick="overType=\''+k+'\';partFocus=\'\';angle=59;drawDetail()">'+(k==='overload'?'原题 · 正踩':'补测 · 右偏 35 mm')+'</button>').join('')+'</div><div class="seg full">'+l.map(x=>'<button'+on(x.N===peak)+' onclick="peak='+x.N+';drawDetail()">'+x.N+'</button>').join('')+'</div></div>'+
 '<div class="panel hero">'+item('卸载相对初始位置',fmt(Math.abs(cur.at_zero_mm)<5.e-7?0:cur.at_zero_mm,5),'mm')+item('峰值等效塑性应变',fmt(cur.peeq*100,4),'%','accent')+'</div>'+
 '<div class="panel grow tight"><div class="line"><h3>逐档加载后的塑性历史</h3><span class="data-label">脚力 N　/　应变 % · 满格 0.2%</span></div><div class="stress-plot" style="gap:6px">'+l.map(x=>strip(x.N+' N',fmt(x.peeq*100,4),x.peeq/.002,x.N===peak?'#da632d':'#508996')).join('')+'</div><div class="keyline"></div><p class="note">'+(overloaded(s,cur)?'<b>超出模型适用范围，停止解读</b>':cur.peeq>1e-8?'最大塑性应变所在部件　<b>'+partname[hot]+'</b>':'该档尚未检出局部塑性。')+'</p></div>'+
 '<div class="footnote">逐档加载再卸载，继承材料历史。色图为峰值时刻。局部塑性随网格变化，首次检出档位不代表断裂力。</div>'
}
function drawDetail(){
 const s=samples[current];if(!s)return;
 if(!s.frames[displayKey()]&&(mode===1||mode===2||mode===4))mode=0;
 const title=['总成与成本','1500 N 强度对照','2000 N 加严试验','装配间隙影响','逐档过载'][mode];
 const sub=['同一虚拟 MPV 工装 · 枢轴、推杆、踏面三处接口固定','五个加载周期 · 检查永久变形','三处独立加载 · 同一受力面积 20 × 30 mm'+(off?' · 偏踩额外产生 70 N·m 扭矩':''),'改变轴孔接触假设，检查位移读数的变化','从 2000 N 到 5000 N · 观察局部塑性，不计入排名'][mode];
 board.innerHTML=rail(s.title+'　/　'+title,sub,'<div class="meta">'+samples.map((t,i)=>'<button'+on(current===i)+' onclick="selectModel('+i+')">'+t.title+'</button>').join('')+'</div>')+
 '<div class="detail">'+stage(s)+'<div class="side"><div class="controls">'+modes.map((m,i)=>'<button'+on(mode===i)+' onclick="selectMode('+i+')">'+m+'</button>').join('')+'</div>'+[keyParts,residual,pressure,gaps,overload][mode](s)+'</div></div>';
 paint()
}
function orient(a){angle=a;$('#view').value=a;paint()}
function armInset(canvas,C,s,proj){
 const p=s.geom.parts.find(g=>g.name==='arm');
 const values=s.frames[displayKey()].plastic;
 let index=p.start;
 for(let j=p.start+1;j<p.start+p.count;j++)if(values[j]>values[index])index=j;
 if(!values[index])return;
 const face=s.geom.faces[index].map(i=>s.geom.xyz[i]);
 const mid=[0,1,2].map(d=>face.reduce((v,q)=>v+q[d]/4,0));
 const [x,y]=proj(mid,'arm');
 const cx=365,cy=772,r=212,scale=4;
 // An enlarged crop of the same rendered surface. No interpolation of the field.
 const crop=document.createElement('canvas');
 crop.width=crop.height=2*r/scale;
 crop.getContext('2d').drawImage(canvas,Math.round(x-r/scale),Math.round(y-r/scale),
    crop.width,crop.height,0,0,crop.width,crop.height);
 C.save();C.strokeStyle='#78deca';C.lineWidth=2.4;
 C.beginPath();C.moveTo(cx,cy);C.lineTo(x-27,y);C.stroke();
 C.beginPath();C.arc(x,y,26,0,Math.PI*2);C.stroke();
 C.beginPath();C.arc(cx,cy,r,0,Math.PI*2);C.fillStyle='#152c39';C.fill();C.stroke();C.clip();
 C.imageSmoothingEnabled=false;
 C.drawImage(crop,cx-r,cy-r,2*r,2*r);
 C.restore();
 C.font='600 31px "Microsoft YaHei"';C.fillStyle='#ddecf3';C.textAlign='center';
 C.fillText('局部图像放大 4 倍',cx,cy+r+54)
}
function paint(){
 const s=samples[current],c=$('#main3d');
 if(!c)return;
 const translations=mode===2?s.displacements[displayKey().split('_')[0]]:null;
 const proj=solid(c,s,{angle,grid,field:s.frames[displayKey()],explode:split,plastic,roll:partFocus==='output'?12:37,fit:partFocus ? .69 : .79,translations,mag,focus:partFocus});
 const C=c.getContext('2d');
 if(mode===4&&partFocus==='arm'&&plastic&&angle===-52)armInset(c,C,s,proj);
 if((mode===2||mode===4)&&(!partFocus||partFocus==='pad')){
   const force=s.frames[displayKey()].state;
   const p=proj([300,force.offset,-30],'pad',force.patch_mm);
   C.strokeStyle='#ffb57f';C.fillStyle='#fff';C.lineWidth=6;C.beginPath();C.arc(p[0],p[1],22,0,Math.PI*2);C.stroke();
   C.beginPath();C.arc(p[0],p[1],5,0,Math.PI*2);C.fill()
 }else if(mode===0||mode===3){
   C.font='600 33px "Microsoft YaHei"';C.textBaseline='middle';
   const labels=[['支架',[-56,-16,0],'left',-1],['枢轴销',[0,-19,0],'pivot',split?-1:1],['推杆销',[75,-9,0],'output',1],['踏板臂',[169,0,0],'arm',-1],['踏面板',[300,0,-30],'pad',-1]];
   for(const [label,xyz,key,sign] of labels){
     const [x,y]=proj(xyz,key);
     let ty=y,tx=x+sign*230;
     tx=Math.max(180,Math.min(1450,tx));
     if(split)ty+=key==='pivot'?-25:key==='output'?30:0;
     C.beginPath();C.strokeStyle='#9bcec4';C.lineWidth=2;C.moveTo(x,y);C.lineTo(tx,ty);C.stroke();
     C.beginPath();C.arc(x,y,6,0,7);C.fillStyle='#64e5c0';C.fill();
     C.textAlign=sign>0?'left':'right';C.fillStyle='#f1fffe';C.fillText(label,tx+sign*17,ty)
   }
 }
}
let clock=0,tourStep=-1;
function render(s){
 screen=s;
 $('#nav').innerHTML=[0,1,4,2,7,6,5,8,3].filter(i=>(i!==7||DATA.clearance)&&(i!==8||peakGrids.length)).map(i=>'<button'+on(i===screen)+' onclick="manual('+i+')">'+tabs[i]+'</button>').join('');
 [overview,controls,drawDetail,finals,travelScreen,gridScreen,materialScreen,clearanceScreen,peakScreen][s]();
}
function manual(s){stopTour();render(s)}
const tour=[{s:0,t:6800},{s:1,t:8000},{s:4,forceIndex:0,t:3200},{s:4,forceIndex:1,t:2700},
 {s:4,forceIndex:2,t:4300},{s:2,i:0,m:1,t:4200},{s:2,i:0,m:1,release:true,t:4200}];
samples.forEach((s,i)=>tour.push({s:2,i,m:0,t:5500},{s:2,i,m:2,off:0,t:3400},{s:2,i,m:2,off:35,t:4100}));
tour.push({s:2,i:0,m:2,off:35,mag:30,t:4600},{s:2,i:0,m:3,t:6100});
if(DATA.clearance)tour.push({s:7,t:7200});
tour.push({s:2,i:0,m:4,t:5500});
// Visit computed load steps. Do not interpolate stresses or infer a failure event.
for(const force of [2000,2500,3000,3500,4000,4500]){
 tour.push({s:2,i:0,m:4,offset:true,force,t:force===3500?2500:1250})
}
samples.forEach((s,i)=>tour.push({s:2,i,m:4,offset:true,t:3200},{s:2,i,m:4,offset:true,zoom:true,t:3700}));
tour.push({s:6,t:8600},{s:5,t:8900});
if(peakGrids.length>1)tour.push({s:8,level:1,t:4700});
if(peakGrids.length)tour.push({s:8,level:peakGrids.at(-1),t:9900});
if(DATA.premium.length===9)tour.push({s:8,level:3,premium:true,t:9500});
tour.push({s:3,t:10500});
window.tourDurationMs=tour.reduce((a,b)=>a+b.t,0);
window.finished=false;
window.shown=[];
let tourStart=0;
function stopTour(){
 clearTimeout(clock);tourStep=-1;
 $('#tour').innerHTML='<span>▶</span>依次回放';
 $('#timer').style.transition='none';$('#timer').style.width='0'
}
function next(){
 tourStep++;
 if(tourStep===tour.length){stopTour();window.finished=true;return}
 const f=tour[tourStep];
 if(f.s===2){
  current=f.i;mode=f.m;angle=59;grid=false;off=f.off??35;release=!!f.release;
  plastic=!!f.offset;peak=f.force||5000;split=mode===0||!!f.offset;
  overType=f.offset?'offset':'overload';mag=f.mag||0;partFocus='';
  if(f.zoom){
    partFocus=plasticPart(samples[current]);angle=partFocus==='output'?-144:-52;
    split=false
  }
 }
 if(f.s===7){gapLevel=2;gapPercent=false}
 if(f.s===8){peakGrid=f.level;peakDisplacement=false;seePremium=!!f.premium}
 if(f.s===4)forceIndex=f.forceIndex;
 render(f.s);$('#tour').innerHTML='<span>Ⅱ</span>停止回放';
 window.shown.push({index:tourStep,at_ms:Math.round(performance.now()-tourStart),
   title:board.querySelector('h1').textContent,field:f.s===2?displayKey():'',...f});
 const bar=$('#timer');bar.style.transition='none';bar.style.width='0';void bar.offsetWidth;
 bar.style.transition='width '+f.t+'ms linear';bar.style.width='100%';
 clock=setTimeout(next,f.t);
}
window.startTour=function(){stopTour();window.finished=false;window.shown=[];tourStart=performance.now();next()};
function toggleTour(){if(tourStep===-1)window.startTour();else stopTour()}
document.addEventListener('keydown',event=>{
 if(event.key==='Escape')stopTour();
 if(event.target.matches('input,button'))return;
 if(event.key==='ArrowRight'||event.key==='ArrowLeft'){
  stopTour();partFocus='';angle=59;current=(current+(event.key==='ArrowRight'?1:samples.length-1))%samples.length;render(2)
 }
});
document.addEventListener('pointerdown',e=>{if(tourStep>=0&&!e.target.closest('#tour'))stopTour()});
render(0);
