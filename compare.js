// Common kinematics and mesh evidence. Both charts use recorded solver quantities.
let forceIndex=2;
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
