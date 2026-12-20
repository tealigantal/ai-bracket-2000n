// Local browser capture of the CSV comparison. Each frame selects a force, not a solver step.
'use strict';
const {chromium}=require('playwright'),path=require('node:path'),fs=require('node:fs');
const {pathToFileURL}=require('node:url'),assert=require('node:assert/strict');
const {spawn}=require('node:child_process'),{once}=require('node:events');
const opt=s=>process.argv.includes('--'+s);
const folder=path.resolve('work/rebound');
fs.mkdirSync(folder,{recursive:true});
const root=opt('preview')?folder:path.resolve('results/fracture/ramp');
const fps=24,total=22*fps;
function schedule(i){
 const t=i/fps;
 const mark=[[0,2000],[2.5,2000],[6.5,14000],[9,14000],[13,2000],[15,2000],[17.5,0],[22,0]];
 const k=mark.findIndex(p=>p[0]>t);
 const [a,x]=mark[k-1],[b,y]=mark[k];
 return Math.round((x+.5*(y-x)*(1-Math.cos(Math.PI*(t-a)/(b-a))))/10)*10;
}
async function check(page){
 const text=fs.readFileSync(path.join(root,'rebound.csv'),'utf8').trim().split(/\r?\n/);
 const head=text.shift(),rows=text.map(x=>x.split(','));
 assert.equal(rows.length,28);
 for(const f of [...new Set(rows.map(r=>+r[1]))]){
  await page.locator('[data-force="'+f+'"]').press('Enter');
  const values=await page.evaluate(()=>csv());
  const lines=values.trim().split('\n');
  assert.equal(lines.shift(),head);
  const refs=rows.filter(x=>+x[1]===f);
  assert.equal(refs.length,4);
  for(let i=0;i<4;i++){
   const line=lines[i].split(',');
   assert.equal(line.length,refs[i].length);
   line.forEach((v,j)=>{
    if(j>1&&j<10)assert.ok(Math.abs(+v-(+refs[i][j]))<.00000011);
    else assert.equal(v,refs[i][j]);
   });
  }
 }
 await page.locator('#force').press('ArrowLeft');
 assert.equal(await page.locator('#read').textContent(),'13.99 kN');
 await page.locator('#force').press('Home');
 assert.equal(await page.locator('#read').textContent(),'0.00 kN');
 await page.locator('[data-force="2000"]').press('Enter');
 await page.locator('#rows button').nth(1).press('Enter');
 assert.equal(await page.locator('#rows button[aria-pressed=true]').count(),1);
 await page.locator('#reset').press('Enter');
 assert.equal(await page.locator('#rows button[aria-pressed=true]').count(),0);
 const pending=page.waitForEvent('download');
 await page.locator('#csv').press('Enter');
 const download=await pending;
 assert.equal(download.suggestedFilename(),'pedal-2000N.csv');
 assert.equal(fs.readFileSync(await download.path(),'utf8'),await page.evaluate(()=>csv()));
 await download.delete();
 await page.evaluate(()=>{
  document.activeElement.blur();
  for(let f=0;f<=14000;f+=10){
   const [a,b]=moments(f);
   if(Math.abs(command(a)-f)>1.e-6||Math.abs(command(b)-f)>1.e-6)throw Error('force inversion');
   for(const s of series)if(!Number.isFinite(displacement(s,a)+displacement(s,b)))throw Error('nonfinite');
  }
 });
 for(const w of [360,390,480,720,768,1024,1440]){
  await page.setViewportSize({width:w,height:940});
  await page.evaluate(()=>{draw();show(14000)});
  const overflow=await page.evaluate(()=>{
   const nodes=['html','body','main','nav','tbody','td','tr','.strip','.pair'];
   return [...document.querySelectorAll(nodes.join(','))].filter(n=>n.scrollWidth>n.clientWidth+2)
      .map(n=>[n.tagName,n.className,n.clientWidth,n.scrollWidth]);
  });
  assert.deepEqual(overflow,[]);
  await page.evaluate(()=>{show(2000);scrollTo(0,0)});
  if(w===390||w===1440){
   const dest=w===1440&&opt('poster')?path.join(root,'rebound.png'):path.join(folder,'preview-'+w+'.png');
   await page.screenshot({path:dest,fullPage:true});
  }
 }
 console.log('Verified 28 CSV pairs, 1401 commands, download and seven screen widths');
}
async function capture(page){
 await page.setViewportSize({width:1920,height:1080});
 await page.addStyleTag({content:'main{max-width:1820px;padding:30px 30px 10px}body{font-size:20px}h1{font-size:41px}.sub:not(#note),#csv,#reset,#summary{display:none}svg{height:360px;font-size:18px}footer div{max-width:100%}footer{margin-top:9px}td,th{padding:7px 18px}nav{padding-block:8px}.pair{margin-block:10px}header{margin-bottom:10px}'});
 await page.evaluate(()=>{draw();scrollTo(0,0)});
 const snapshot=async i=>{
   await page.evaluate(f=>{
     show(f);
     if(document.documentElement.scrollHeight>1080||document.documentElement.scrollWidth>1920)throw Error('capture overflows '+document.documentElement.scrollHeight);
   },schedule(i));
   return page.screenshot({type:'png',animations:'disabled'});
 };
 for(const i of [0,179,506])fs.writeFileSync(path.join(folder,'capture-'+i+'.png'),await snapshot(i));
 if(!opt('capture'))return;
 assert(!opt('preview'));
 const tmp=path.join(folder,'rebound.tmp.mp4'),end=path.join(root,'rebound.mp4');
 const filter='scale=out_color_matrix=bt709:out_range=tv,format=yuv420p,setparams=range=limited:colorspace=bt709:color_primaries=bt709:color_trc=bt709';
 const p=spawn('ffmpeg',['-v','error','-nostdin','-y','-f','image2pipe','-framerate',String(fps),'-vcodec','png',
    '-threads','2','-i','pipe:0','-filter_threads','2','-vf',filter,'-an','-c:v','libx264','-crf','15',
    '-preset','medium','-threads','3','-g','48','-movflags','+faststart',tmp],
    {stdio:['pipe','ignore','inherit'],windowsHide:true});
 const done=once(p,'close');
 try{
   let prev,buf;
   for(let i=0;i<total;i++){
     if(prev!==schedule(i))buf=await snapshot(i);
     prev=schedule(i);
     if(!p.stdin.write(buf))await once(p.stdin,'drain');
   }
 }finally{p.stdin.end()}
 assert.equal((await done)[0],0);
 fs.renameSync(tmp,end);
 console.log('Recorded',total,'frames of the local comparison');
}
async function main(){
 const browser=await chromium.launch({channel:'chrome',headless:true,args:['--disable-gpu']});
 try{
   const page=await browser.newPage({offline:true,acceptDownloads:true});
   const errors=[];
   page.on('pageerror',e=>errors.push(e.message));
   await page.goto(pathToFileURL(path.join(root,'rebound.html')).href);
   await page.waitForFunction(()=>document.querySelector('#read').textContent==='2.00 kN');
   await check(page);
   if(opt('stills')||opt('capture'))await capture(page);
   assert.deepEqual(errors,[]);
 }finally{await browser.close()}
}
main().catch(e=>{console.error(e);process.exitCode=1});
