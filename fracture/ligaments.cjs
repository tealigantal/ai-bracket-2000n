// Two native camera frames and two original mesh projections, without desktop capture.
const {chromium}=require('playwright'),fs=require('node:fs'),path=require('node:path');
const {pathToFileURL}=require('node:url'),assert=require('node:assert/strict');
const frames=path.resolve('work/cinema/force/master'),dst=path.resolve('results/fracture/film');
const data=JSON.parse(fs.readFileSync(path.join(dst,'ligaments.json'),'utf8'));
const src=q=>String(q.frame).padStart(4,'0')+'.png';
async function main(){
 const browser=await chromium.launch({channel:'chrome',headless:true,args:['--disable-gpu']});
 try{
  const p=await browser.newPage({offline:true,viewport:{width:1920,height:1080},deviceScaleFactor:2});
  const temp=path.resolve('work/cinema/force/ligaments.html');
  const layout=`<!doctype html><meta charset="utf-8">
  <style>
    *{box-sizing:border-box}body{background:#08121b;color:#f2f6f9;margin:0;padding:38px 72px;font:23px/1.45 "Segoe UI","Microsoft YaHei",sans-serif;font-variant-numeric:tabular-nums}
    header,footer,.row,main,.details{display:flex;justify-content:space-between;align-items:center}
    header{margin-bottom:22px}h1{margin:10px 0 0;font-size:44px;line-height:1.2}header strong{font:700 20px/1.4 Consolas;color:#73ebcb;letter-spacing:2px}
    .title{color:#b5cedd;text-align:right;font-size:22px}.title b{color:#f7b359;font-size:26px}
    section{width:870px}.row{border-top:2px solid #456073;padding:12px 0;color:#bed3df}
    .row b{color:#f8bc64;font-size:28px}.row em{display:inline-block;width:11px;height:11px;background:#66ddc6;margin-right:13px}
    img{width:870px;height:489.375px;display:block}
    .details{justify-content:flex-start;gap:30px;margin-top:22px}
    svg{width:230px;height:230px;flex-shrink:0;background:#10222e}
    h2{font-size:28px;margin:0 0 14px}p{margin:9px 0;color:#c3d7e1;font-size:22px}
    .counts{color:#75e4d3;font-size:21px;font-weight:600;margin-bottom:7px}
    footer{font-size:19px;color:#acc4d1;border-top:1px solid #365061;margin-top:26px;padding-top:17px}
    footer b{color:#ff8370}
  </style>
  <header><div><strong>PEDAL TEST　 /　 01　 DOUBAO　 /　 G2</strong><h1>两边都有缺口，为什么只算一侧撕穿？</h1></div>
   <div class="title"><b>豆包　·　正踩持续加力</b><br>同一工位　/　中网格　/　模拟时间相隔 2.09 ms</div></header>
  <main>`+data.frames.map((q,i)=>`<section><div class="row"><span><em></em>第 ${q.frame} 帧　 ·　 ${q.simulation_ms.toFixed(2)} ms</span><span>踏面位移　${q.shoe_mm.toFixed(2)} mm</span><b>${(q.force_N/1000).toFixed(3)} kN</b></div>
   <img src="master/${src(q)}"><div class="details"><svg viewBox="0 0 52 52"></svg>
   <div><div class="counts">左侧 ${q.deleted_by_side.negative_z.length} 个单元退出　 /　 右侧 ${q.deleted_by_side.positive_z.length} 个单元退出</div>
   <h2>${i?'右侧也缺了一块，外缘仍然相连':'左侧裂口从销孔一直通到外缘'}</h2>
   <p>${i?'右侧新增的缺口只到孔壁附近。':'橙色圆柱是推杆销。看它左侧的开口。'}</p>
   <p>${i?'按共节点、共面两种算法，踏板臂都仍连成一件。':'踏板臂厚度方向共四层，这条带上的四层都已退出。'}</p></div></div></section>`).join('')+`</main>
   <footer><span><b>红色</b>标出退出单元在原始网格的位置。三维画面显示变形后的几何，缺口形状受单元尺寸影响。</span><span>虚拟过载试验　 /　 不代表实车断口</span></footer>`;
  fs.writeFileSync(temp,layout,'utf8');
  await p.goto(pathToFileURL(temp).href);
  const info=await p.evaluate(async d=>{
    const svgs=document.querySelectorAll('svg');
    for(const [i,q] of d.frames.entries()){
     for(const [j,[part,xy]] of d.columns_xz_mm.entries()){
       const el=document.createElementNS('http://www.w3.org/2000/svg','polygon');
       el.setAttribute('points',xy.map(([x,z])=>(26+z)+','+(x-49)).join(' '));
       const cut=q.column_indices.includes(j);
       el.setAttribute('fill',cut?'#ff7866':(part===5?'#bf702f':'#698899'));
       el.setAttribute('stroke',cut?'#ffab92':'#08121b');
       el.setAttribute('stroke-width','.105');
       svgs[i].append(el);
     }
    }
    await Promise.all(Array.from(document.images,q=>q.decode()));
    await document.fonts.ready;
    return {w:document.documentElement.scrollWidth,h:document.documentElement.scrollHeight,
      bottom:document.querySelector('footer').getBoundingClientRect().bottom,
      frames:Array.from(document.images,q=>[q.naturalWidth,q.naturalHeight])};
  },data);
  assert.deepEqual(info.frames,[[3840,2160],[3840,2160]]);
  assert(info.w===1920&&info.h===1080&&info.bottom<=1060,JSON.stringify(info));
  await p.screenshot({path:path.join(dst,'ligaments.png'),animations:'disabled'});
  console.log('Paired the camera and original mesh at both event times',info);
 }finally{await browser.close()}
}
main().catch(e=>{console.error(e);process.exitCode=1});
