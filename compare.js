// Common kinematics and mesh evidence. Both charts use recorded solver quantities.
let forceIndex=2;
const peakGrids=Object.keys(DATA.peaks).map(Number);
let peakGrid=peakGrids.at(-1),peakDisplacement=false,seePremium=false;
function premiumScreen(){
 const grids=['粗网格','中网格','细网格'];
 const cases=[50000,100000,200000].map(k=>DATA.premium.filter(x=>x.kn_N_mm3===k));
 const rows=cases.map(c=>[c[0].kn_N_mm3.toLocaleString('en-US'),...c.map(r=>r.review?'待核':fmt(r.output_peak_MPa,2)),
     ...c.map(r=>r.review?'待核':r.output_peeq>1.e-8?'<span class="detected">'+fmt(r.output_peeq*100,4)+'%</span>':'未检出')]);
 const hit=DATA.premium.filter(r=>r.output_peeq>1.e-8).length;
 const fine=cases[1][2];
 board.innerHTML=rail('尺寸和材料都选最高档，结果稳吗？','只看 177.92 点的非参赛对照件。右偏 35 mm，单次加载到 5000 N。推杆销为调质钢，初始屈服强度 750 MPa。','<div class="meta"><button class="on" onclick="seePremium=false;peakScreen()">返回五套对照</button></div>')+
 '<div class="panel"><div class="line"><h2>推杆销 · 只压不拉，零间隙</h2><span class="badge">接触刚度减半、保持基准、加倍</span></div>'+
 '<div style="margin-top:29px">'+table(['接触刚度 N/mm³',...grids.map(g=>g+' MPa'),...grids.map(g=>g+' 塑性应变')],rows,'comparison')+
 '</div><p class="mini" style="margin-top:23px">每个单元取积分点极值。左侧比较峰值等效应力，右侧比较最大等效塑性应变。二者的峰值不一定出现在同一点。</p></div>'+
 '<div class="panel final-note grow"><h2 style="margin:8px 0 21px"><b>'+hit+' / 9 组</b>在推杆销检出局部塑性</h2>'+
 '<p>基准接触刚度下，细网格峰值应力约 '+fmt(fine.output_peak_MPa,2)+' MPa。粗、中网格在同一条件下均未检出局部塑性。<br><br>接触刚度未经实物标定，局部应变也未稳定收敛。九组是同一套数值几何的复核，不能换算成损坏概率。<br>这组计算未模拟断裂和裂纹扩展。</p></div>'
}
function peakScreen(){
 if(seePremium&&DATA.premium.length===9)return premiumScreen();
 const group=DATA.peaks[peakGrid];
 function value(v){
   if(!v)return '<span class="warn">接触待核</span>';
   if(peakDisplacement)return fmt(v.patch_mm,5);
   return v.peeq>1.e-8?'<span class="detected">'+fmt(v.peeq*100,4)+'%</span>':'未检出'
 }
 const rows=group.map(v=>[v.title,value(v.centre.ideal),value(v.centre.contact),value(v.right.ideal),value(v.right.contact)]);
 const hits=group.filter(v=>v.centre.contact&&v.centre.contact.peeq>1.e-8&&v.centre.ideal.peeq<=1.e-8);
 const changes=hits.map(v=>v.title).join('、');
 const changed=group.filter(v=>v.right.iterations>1||v.centre.iterations>1).map(v=>v.title).join('、');
 board.innerHTML=rail('踩到 5000 N，销孔如何传力有影响吗？','各自从原始状态单次加载到峰值。两处臂孔改为只压不拉，径向间隙为零。没有逐档历史，不测卸载。',DATA.premium.length===9?'<div class="meta"><button class="on" onclick="seePremium=true;peakScreen()">复核最高规格 →</button></div>':'<span class="badge">接触敏感性 · 不计名次</span>')+
 '<div class="panel"><div class="line"><h2>'+(peakDisplacement?'峰值时踏面位移 · 从零力起算':'各部件中的最大等效塑性应变')+'</h2><div class="clear-controls"><div class="seg">'+
 peakGrids.map(g=>'<button'+on(g===peakGrid)+' onclick="peakGrid='+g+';peakScreen()">'+['粗','中','细'][g-1]+'网格</button>').join('')+
 '</div><div class="seg">'+[false,true].map(v=>'<button'+on(peakDisplacement===v)+' onclick="peakDisplacement='+v+';peakScreen()">'+(v?'位移 mm':'塑性应变 %')+'</button>').join('')+'</div></div></div>'+
 '<div style="margin:18px 0">'+table(['总成','正踩 · 理想轴套','正踩 · 只压不拉','右偏 · 理想轴套','右偏 · 只压不拉'],rows,'clearance peak-table')+
 '</div><p class="mini">右偏 35 mm。末行为超预算的最大尺寸高强钢对照件。'+(peakDisplacement?'':'橙色数字表示检出局部塑性。')+'所有结果只检查峰值时刻。</p></div>'+
 '<div class="panel final-note grow"><h2 style="margin:4px 0 13px">'+(changes?'<b>'+changes+'</b> 正踩时也检出了局部塑性':'本档未出现正踩由未检出转为检出的情形')+'</h2>'+
 '<p>'+(changes?'换成只压不拉的接触后，原先没有检出塑性的正踩工况出现变化。':'局部峰值随网格密度和接触假设而变。')+
 (changed?changed+' 的受压范围经迭代调整。':'')+'<br>受压区只在加载终点核查，过程中接触的开闭顺序未验证。局部塑性无法证明已断裂。</p></div>'
}
let gapLevel=2,gapPercent=false;
function clearanceScreen(){
 const cases=DATA.clearance[gapLevel];
 const same=cases.filter(c=>c.within_2_percent&&c.within_2_percent.length===DATA.winners.length&&
   DATA.winners.every(n=>c.within_2_percent.includes(n))).length;
 const eligible=cases.filter(c=>c.within_2_percent).length;
 const rows=cases.map(c=>[fmt(c.gap_mm,2),c.kn_N_mm3.toLocaleString('en-US'),...samples.map(s=>{
   const d=c.entries[s.name];
   const val=gapPercent?fmt(d.percent_from_min,2)+'%':fmt(d.worst_mm,4);
   return c.within_2_percent?.includes(s.name)?'<span class="match">'+val+'</span>':val
 })]);
 const stress=Math.max(...cases.flatMap(c=>samples.map(s=>c.entries[s.name].max_stress_over_yield)));
 board.innerHTML=rail('销孔有间隙，并列结果会变吗？','同一行内，四家使用相同的径向间隙和接触刚度。绿色表示与该行最小值相差不超过 2%。','<span class="badge">独立弹性复核 · 不计名次</span>')+
 '<div class="panel"><div class="line"><h2>2000 N · 三个踩点的最大挠度</h2><div class="clear-controls"><div class="seg">'+
 [1,2].map(g=>'<button'+on(gapLevel===g)+' onclick="gapLevel='+g+';clearanceScreen()">'+(g===1?'粗':'中')+'网格</button>').join('')+
 '</div><div class="seg">'+[false,true].map(v=>'<button'+on(gapPercent===v)+' onclick="gapPercent='+v+';clearanceScreen()">'+(v?'距最小值 %':'挠度 mm')+'</button>').join('')+'</div></div></div>'+
 '<div style="margin-top:12px">'+table(['间隙 mm','接触刚度 N/mm³',...samples.map(s=>s.title)],rows,'clearance')+
 '</div><p class="mini" style="margin-top:15px">两处臂孔只压不拉。中心和左右偏踩分别减去各自 15 N 的位移，再取最大值。每个载荷点单独求平衡。</p></div>'+
 '<div class="panel final-note grow"><h2 style="margin:5px 0 12px"><b>'+same+' / '+cases.length+' 组</b>与原试验的并列名单一致</h2>'+
 '<p>所测各点的最高等效应力为初始屈服强度的 '+fmt(stress*100,1)+'%。'+(eligible<cases.length?'超出弹性范围的组合不作比较。':'')+
 '间隙和接触刚度都是试算值。<br>六组假设只考察结果对销孔接触条件的敏感程度，未模拟磨损、摩擦和卸载残余。</p></div>'
}
function materialScreen(){
 const rows=DATA.materials.rows,delta=rows[1].points-rows[0].points;
 const names=['全普通钢','只升级推杆销','高强钢板与调质销'];
 const reduction=(1-rows[1].zero/rows[0].zero)*100;
 const max=Math.max(...rows.map(v=>Math.abs(v.zero)),1e-8);
 const out=rows.map((v,i)=>[names[i],fmt(v.points,2),fmt(v.u,5),v.loc||'未检出',fmt(v.peak*100,4)+'%',fmt(Math.abs(v.zero),5)]);
 board.innerHTML=rail('只换一根销，多花 '+fmt(delta,2)+' 点，值不值？','三套对照件都取目录最大尺寸，几何、载荷、约束一致。三套都超预算，不参加排名。','<span class="badge">非参赛对照 · '+(DATA.materials.level===1?'粗':'中')+'网格</span>')+
 '<div class="panel"><div class="line"><h2>右偏 35 mm · 同一逐档过载时程</h2><span class="data-label">位移从原始零力位置算起，单位 mm</span></div>'+
 '<div style="margin-top:26px">'+table(['材料配置','单套点数','2000 N 位移','5000 N 塑性峰值位置','峰值应变','卸载后位移'],out,'comparison')+'</div></div>'+
 '<div class="mesh-box grow"><div class="panel"><h3>5000 N 卸载后 · 零力位移 mm</h3><div class="compare-bars">'+
 rows.map((v,i)=>strip(names[i],fmt(Math.abs(v.zero),5),Math.abs(v.zero)/max,i===0?'#d86939':'#088677')).join('')+
 '</div><p class="mini">对照件采用最大尺寸，不能用于反推某个参赛方案换销后的结果。</p></div>'+
 '<div class="panel final-note"><h2 style="margin:5px 0 15px">少了 <b>'+fmt(rows[0].zero-rows[1].zero,5)+' mm</b>，约 '+fmt(reduction,0)+'%</h2>'+
 '<p>两种销的弹性模量相同，2000 N 下的位移相同。到了右偏过载，高屈服强度的调质销改变了局部塑性的分布。<br><br>这个百分比取决于工装、网格和材料假设，不能作为实车选材依据。</p></div></div>'
}
function travelScreen(){
 const s=samples[0],pt=s.operating[forceIndex];
 const X=x=>90+8.2*x,Y=y=>408-y*.47;
 const path=s.movement.map((v,i)=>(i?'L':'M')+X(v.travel_mm)+' '+Y(v.foot_N)).join(' ');
 const grid=[0,100,200,300,400,500,600,700].map(n=>
  '<path stroke="#dce4e7" d="M90 '+Y(n)+' H870"/><text x="70" y="'+(Y(n)+7)+'" text-anchor="end">'+n+'</text>').join('');
 const ticks=[0,20,40,60,80].map(n=>
  '<path stroke="#dce4e7" d="M'+X(n)+' 64 V408"/><text x="'+X(n)+'" y="440" text-anchor="middle">'+n+'</text>').join('');
 const markers=s.operating.map((v,i)=>'<circle cx="'+X(v.travel_mm)+'" cy="'+Y(v.foot_N)+'" r="'+(i===forceIndex?12:8)+'" stroke="white" stroke-width="3" fill="'+(i===forceIndex?'#df6532':'#107768')+'"/>').join('');
 board.innerHTML=rail('脚下的行程，和金属弯曲差多少？','左边让机构自由转动，右边锁住推杆。两组计算的边界条件不同，不能直接相加。','<span class="badge">共用机构 · 虚构阻力曲线</span>')+
 '<div class="detail"><div class="panel"><div class="line"><h2>机构自由行程</h2><span class="data-label">回位机构启用 · 刚体</span></div>'+
 '<svg viewBox="0 0 920 477" class="graph fitgraph" role="img" aria-label="脚力与踏面行程曲线"><g fill="#536e7d" font-size="19"><text x="15" y="32">脚力 N</text><text x="869" y="466" text-anchor="end">踏面行程 mm</text>'+grid+ticks+'</g>'+
 '<path d="'+path+'" stroke="#078677" fill="none" stroke-width="6" stroke-linejoin="round"/>'+
 '<path d="M90 '+Y(pt.foot_N)+' H'+X(pt.travel_mm)+' V408" stroke="#d6693c" stroke-dasharray="7 5" stroke-width="2" fill="none"/>'+markers+'</svg>'+
 '<div class="level-controls">'+s.operating.map((v,i)=>'<button'+on(i===forceIndex)+' onclick="forceIndex='+i+';travelScreen()">'+fmt(v.foot_N,0)+' N</button>').join('')+'</div>'+
 '<div class="hero" style="margin:20px 0 0">'+item('踏面行程',fmt(pt.travel_mm,2),'mm','accent')+item('推杆行程',fmt(pt.rod_mm,2),'mm')+'</div></div>'+
 '<div class="side"><div class="panel grow"><h2 style="margin:4px 0 11px">推杆锁止后 · 正踩挠度</h2>'+
 '<p class="mini">中网格独立线弹性解 · 理想轴套 · 从零力起算，单位 mm</p>'+
 '<table class="interactive-table" style="margin-top:19px"><thead><tr><th>脚力</th>'+samples.map(v=>'<th>'+v.title+'</th>').join('')+'</tr></thead><tbody>'+
 s.ideal.map((p,i)=>'<tr'+(i===forceIndex?' class="selected"':'')+'><td>'+p.F+' N</td>'+samples.map(v=>'<td>'+fmt(v.ideal[i].U,4)+'</td>').join('')+'</tr>').join('')+'</tbody></table></div>'+
 '<div class="footnote">左侧采用同一条推杆力与行程曲线，四家行程一致。右侧撤去回位弹簧，比较金属总成在中行程的弹性挠度。未模拟整车减速。</div></div></div>'
}
function gridScreen(){
 const R=samples[0].mesh;
 const pct=(a,b)=>fmt(Math.abs(a-b)/b*100,2)+'%';
 const tables=[['u','正踩'],['e','右偏 35 mm']].map(([k,title])=>
  '<div class="panel"><h3>2000 N '+title+' · 踏面位移 mm</h3>'+
  table(['设计',...R.map((v,i)=>['粗','中','细'][i]+'网格'),'中细差'],samples.map(s=>{
    const r=[1,2,3].map(g=>s.mesh.find(v=>v.level===g));
    return [s.title,...r.map(v=>v?fmt(v[k],4):'—'),r[1]&&r[2]?pct(r[1][k],r[2][k]):'—']
  }),'matrix')+
  '<p class="mini">线弹性 · 从零力起算。中细相对差须低于 '+(k==='u'?'2%':'3%')+'。</p></div>').join('');
 board.innerHTML=rail('网格越细，哪些数字还在变？','用更多小单元描述同一组零件。三档模型分别有 '+R.map(v=>v.n.toLocaleString('en-US')).join('、')+' 个实体单元。','<span class="badge">位移和局部峰值分开复核</span>')+
 '<div class="mesh-box">'+tables+'</div><div class="panel grow"><div class="line"><h3>右偏过载补测 · 首次检出局部塑性的载荷档</h3><span class="data-label">单独观察，不计名次</span></div>'+
 table(['设计','粗网格','中网格','细网格','5000 N 后零力位移，细网格'],samples.map(s=>[s.title,...[1,2,3].map(g=>{
   let v=s.mesh.find(x=>x.level===g);
   return v?.onset===undefined?'—':v.onset?v.onset+' N':'未检出'
 }),s.mesh.at(-1).zero==null?'—':fmt(s.mesh.at(-1).zero,5)+' mm']),'review-table')+
 '<p class="mini" style="margin-top:9px">每档相隔 500 N，上一档卸载后继续。局部应力和塑性受网格与接触影响，表中载荷不代表精确屈服点或断裂力。</p></div>'
}
