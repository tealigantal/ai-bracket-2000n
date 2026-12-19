'use strict';
// Exercise the real local file picker and frame seeks with headless Chromium.
// No network, pointer movement, sensor access or live desktop is needed.
const {chromium}=require('playwright');
const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict');
const {pathToFileURL}=require('node:url');
const lab=path.resolve('work/cinema/study'),published=path.resolve('results/fracture/film');
const preview=process.argv.includes('--preview'),sample=process.argv.includes('--sample');
const checkCuts=process.argv.includes('--cuts');
const file=preview?'monitor-preview.html':'pedal-study.html';
const route=path.join(preview||sample?lab:published,file);
const sized=[1440,1728,1280,1100,1024,768,414,390,360,320];
const tmp=path.join(lab,'qa');
fs.mkdirSync(tmp,{recursive:true});
async function main(){
 const browser=await chromium.launch({channel:'chrome',headless:true,args:['--disable-gpu']});
 const errors=[];
 try{
  const context=await browser.newContext({offline:true,locale:'zh-CN',acceptDownloads:true});
  const p=await context.newPage();
  p.setDefaultTimeout(12000);
  p.on('pageerror',e=>errors.push(e.message));
  p.on('request',r=>{if(!/^(file:|blob:|data:)/.test(r.url()))errors.push(r.url())});
  await p.goto(pathToFileURL(route).href);
  await p.waitForFunction(()=>document.querySelector('#status').textContent.includes('24 fps')&&!document.querySelector('#status').textContent.includes('正在'));
  if(!preview)await p.waitForFunction(id=>ui.clip?.id===id,sample?'compact':'preview');
  await p.locator('#data').press('Enter');
  const unique=await p.evaluate(()=>{
   const sizes=new Map();
   for(let i=0;i<frames.length;i++){
     const v=getView(i),n=v.ch.id;
     if(v.lines.some(a=>a.length!==v.head.length||a.some(x=>typeof x!=='string'||/undefined|null|NaN/.test(x))))throw Error('frame '+i);
     sizes.set(n,(sizes.get(n)||0)+1);
   }
   if(getView(408).number!=='15.94 kN'||getView(1800).lines[2][1]!=='54.05')throw Error('force');
   if(getView(2141).number!=='80.10 mm'||getView(2799).lines[3][1]!=='销臂已分开')throw Error('stroke');
   if(getView(3240).lines.map(r=>r[2]).join('/')!=='8/12/0')throw Error('mesh');
   return Array.from(sizes.values());
  });
  assert.deepEqual(unique,[1008,384,528,384,672,432,192]);
  for(const w of sized){
    await p.setViewportSize({width:w,height:w>1000?974:845});
    const issues=await p.evaluate(()=>{
       const issues=[];
       for(const i of [0,408,1007,1008,1392,1800,1919,2141,2304,2799,2976,3240,3599]){
         seek(i);
         if(ui.i!==i||+$('seek').value!==i||!$('frame').textContent.includes(('0000'+i).slice(-4)))issues.push('seek '+i);
         if(document.documentElement.scrollWidth>innerWidth)issues.push('root '+i);
         for(const el of document.querySelectorAll('main,aside,header,#samples,.ctrl,.line,.end,#blank,.tools,.reader-top,td,th,#chapters button')){
            if(el.scrollWidth>el.clientWidth+2||el.scrollHeight>el.clientHeight+2)issues.push(el.tagName+' '+(el.className||el.id)+' '+i);
         }
       }
       return [...new Set(issues)].slice(0,10);
    });
    assert.deepEqual(issues,[],String(w)+' '+issues.join(';'));
  }
  console.log('Compared',unique.reduce((x,y)=>x+y),'frame records at',sized.length,'widths');
  await p.locator('[data-jump="408"]').press('Enter');
  await p.keyboard.press('ArrowRight');assert.equal(await p.evaluate(()=>ui.i),409);
  await p.keyboard.press('ArrowLeft');assert.equal(await p.evaluate(()=>ui.i),408);
  await p.locator('#play').press('Enter');await p.waitForFunction(()=>ui.i>=412);await p.locator('#play').press('Enter');
  assert(!await p.evaluate(()=>ui.running));
  await p.locator('#movie').setInputFiles({name:'sample.mp4',mimeType:'video/mp4',buffer:Buffer.from('not an asset')});
  assert(await p.locator('#tip').isVisible());
  const playlist=[{file:path.join(published,'panels.mp4'),key:'preview',ids:[1008,1031,1392,1800,1919]}];
  if(!preview&&sample)playlist.push({file:path.join(lab,'pedal-study-1080p.mp4'),key:'compact',ids:[0,408,1007,1008,1392,1800,1920,2141,2304,2799,2976,3240,3408,3599]});
  if(checkCuts||sample){
    const all=await p.evaluate(()=>files.map(q=>q.id));
    for(const item of [
       {key:'force',file:path.resolve(lab,'../force/pedal-force-4k.mp4'),ids:[0,408,1007]},
       {key:'compare',file:path.resolve(lab,'../pedal-sync-4k.mp4'),ids:[1920,2141,2303]},
       {key:'transfer',file:path.resolve(lab,'../transfer/pedal-transfer-4k.mp4'),ids:[2304,2799,2975]},
       {key:'full',file:path.join(lab,'pedal-study-4k.mp4'),ids:[0,408,1800,2141,2799,3240,3599]}]){
       if(all.includes(item.key))playlist.push(item);
    }
  }
  for(const item of playlist){
     await p.locator('#movie').setInputFiles(item.file);
     await p.waitForFunction(id=>ui.clip?.id===id&&video.readyState>=2&&!video.seeking,item.key,{timeout:100000});
     assert((await p.locator('#status').textContent()).includes('文件已核对'));
     const locked=await p.evaluate(()=>[lower(),upper()]);
     assert.deepEqual(locked,[item.ids.at(0),item.ids.at(-1)]);
     for(const i of item.ids){
       await p.evaluate(n=>seek(n),i);
       await p.waitForFunction(n=>ui.i===n&&!video.seeking&&video.readyState>=2&&Math.floor(video.currentTime*fps)===n-lower(),i);
       if([408,1800,2141,2799].includes(i)){
         for(const width of [1520,390]){
           await p.setViewportSize({width,height:width===390?835:960});
           await p.evaluate(()=>{document.activeElement.blur();scrollTo(0,0)});
           await p.screenshot({path:path.join(tmp,item.key+'-'+i+'-'+width+'.png'),fullPage:true});
         }
       }
     }
     const frame=item.ids[1];
     await p.evaluate(n=>seek(n),frame);
     await p.waitForFunction(()=>!video.seeking);
     await p.locator('#speed').selectOption('0.5');
     await p.locator('#play').press('Enter');
     await p.waitForFunction(n=>ui.i>n+2,frame);
     await p.locator('#play').press('Enter');
     const delta=await p.evaluate(()=>Math.abs(video.currentTime*fps-(ui.i-lower())));
     assert(delta<.5,'Paused out of sync '+delta);
     await p.evaluate(n=>seek(n),frame);
     const [download]=await Promise.all([p.waitForEvent('download'),p.locator('#tsv').press('Enter')]);
     const body=fs.readFileSync(await download.path(),'utf8');
     assert(body.includes('"'+frame+'"')&&body.includes('https://github.com/tealigantal/ai-bracket-2000n/'));
     await download.delete();
     console.log(item.key,item.ids.length,'seeks, playback, file hash and CSV checked');
     await p.locator('#data').press('Enter');
  }
  assert.deepEqual(errors,[]);
 }finally{await browser.close()}
}
main().catch(e=>{console.error(e);process.exitCode=1});
