'use strict';
// Deterministic offscreen capture of the real section viewer. No live pointer or desktop capture.
const {chromium}=require('playwright');
const path=require('node:path'),assert=require('node:assert/strict');
const {pathToFileURL}=require('node:url');
const {spawn}=require('node:child_process');
const {once}=require('node:events');
const dir=path.resolve('results/fracture/perforated');
const trials=Object.fromEntries(['R2-G1-v0.6','R2-G2-v0.6'].map(k=>[k,require(path.join(dir,k+'.json'))]));
const fps=24,total=24*fps;
function schedule(i){
 const stops=[[0,0],[1.75,0],[6,8.42],[7,8.55],[11,11.6],[15,11.6],[16,11.93],[21.2,17.22],[24,17.22]];
 const t=i/fps;
 const j=stops.findIndex(([a,b])=>a>t);
 const [x0,y0]=stops[j-1],[x1,y1]=stops[j];
 const mm=y0+(t-x0)/(x1-x0)*(y1-y0);
 const [a,b]=['R2-G1-v0.6','R2-G2-v0.6'].map(k=>trials[k]);
 const at=Math.round(mm*1000)/1000;
 const words=at<a.result.first_extension_mm[1]?'同一块带孔钢板，分别用粗、细两套网格计算。':
   at<a.result.split_extension_mm[1]?'左边的单元开始退出，斜纹显示已经失去承载的原始面积。':
   at<b.result.first_extension_mm[1]?'粗网格已经完全分离，细网格尚未出现首个单元退出。':
   at<b.result.split_extension_mm[1]?'细网格也开始出现局部破坏。注意观察右侧截面。':
   '两组都已经断开。计算出的断裂伸长相差约 48%。';
 return [mm,words];
}
async function main(){
 const poster=process.argv.includes('--poster');
 const browser=await chromium.launch({channel:'chrome',headless:true,args:['--disable-gpu']});
 const errors=[];
 let proc;
 try{
  const page=await browser.newPage({offline:true,locale:'zh-CN',viewport:{width:1920,height:1080}});
  page.on('pageerror',e=>errors.push(e.message));
  page.on('request',r=>{if(!r.url().startsWith('file:'))errors.push(r.url())});
  await page.goto(pathToFileURL(path.join(dir,'section.html')).href);
  await page.addStyleTag({content:
    'main{max-width:1696px;padding:53px 20px 10px} .tools,details{display:none} header{padding-bottom:18px} .comment{font-size:17px;line-height:1.6} .comment h2{font-size:21px} .graph .row h2, .caption b{font-size:18px} .small, .caption,.stats small,.stats .sub,.sheet .row,.event span,footer,.control label{font-size:16px} .jump{font-size:18px} .readings span{font-size:16px} .status,article h2{font-size:21px} .sheet{max-width:565px} footer{margin-top:12px;padding-top:12px;border-top:1px solid var(--rule)} #curve{height:206px} #curve text{font-size:14px} header p{color:#ffc588;font-size:22px} .charts{grid-template-columns:minmax(0,1fr) 29%}'});
  const [base,tall]=await page.evaluate(async()=>{
    document.querySelector('footer span:last-child').textContent='截面回放　/　时间变速　·　按原始网格位置着色';
    await document.fonts.ready;
    graph();
    return [document.documentElement.scrollWidth,document.body.scrollHeight];
  });
  assert(base<=1920&&tall<=1080,'size '+base+'x'+tall);
  const frame=async i=>{
   const [mm,words]=schedule(i);
   await page.evaluate(([mm,words])=>{
    move(mm);
    const [a,b]=series.map(q=>snapshot(q,+el('travel').value));
    if(+el('travel').value===11.6&&(Math.abs(a.percent-100)>1e-4||b.percent>0))throw Error('event mismatch');
    document.querySelector('header p').textContent=words;
   },[mm,words]);
   return await page.screenshot({type:'png',animations:'disabled'});
  };
  if(poster){
   const fs=require('node:fs');fs.mkdirSync('work/inspection',{recursive:true});
   fs.writeFileSync('work/inspection/section.png',await frame(216));return;
  }
  const target=path.join(dir,'section.mp4');
  proc=spawn('ffmpeg',['-nostdin','-v','error','-y','-f','image2pipe','-framerate',String(fps),'-vcodec','png','-i','pipe:0',
   '-vf','scale=out_color_matrix=bt709:out_range=tv,format=yuv420p','-c:v','libx264','-preset','medium','-crf','15','-threads','4','-g','48',
   '-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709','-movflags','+faststart','-an',target],
   {stdio:['pipe','ignore','inherit'],windowsHide:true});
  const finished=once(proc,'close');
  let prev,buf;
  for(let i=0;i<total;i++){
   const [pos]=schedule(i);
   if(pos!==prev)buf=await frame(i);
   prev=pos;
   if(!proc.stdin.write(buf))await once(proc.stdin,'drain');
  }
  proc.stdin.end();
  assert.equal((await finished)[0],0);
  assert.deepEqual(errors,[]);
  console.log('Recorded',total,'frames at',fps,'fps');
 }finally{
  if(proc&&!proc.stdin.writableEnded)proc.stdin.end();
  await browser.close();
 }
}
main().catch(e=>{console.error(e);process.exitCode=1});
