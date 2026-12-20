'use strict';
// Open the same standalone file as the reader. Check representative poses,
// all event counts, chart readouts and projection consistency without network access.
const fs=require('node:fs');
const path=require('node:path');
const {pathToFileURL}=require('node:url');
const assert=require('node:assert/strict');
const {chromium}=require('playwright');
const draft=process.argv.includes('--draft'),poster=process.argv.includes('--poster');
const root=path.resolve(draft?'work/portal':'results/fracture/hull/extended/comparison');
const table=fs.readFileSync(path.join(root,'values.csv'),'utf8').trim().split(/\r?\n/).slice(1)
  .map(line=>line.split(','));
const index=new Map(table.map(r=>[r[0]+'@'+Number(r[2]),r.slice(3).map(Number)]));
assert.equal(index.size,table.length);
const rounds=draft?Math.floor(table.length/(3*701)):4;
const test=path.resolve('work/inspection');
fs.mkdirSync(test,{recursive:true});
async function record(browser){
 const size={width:1920,height:1080},dir=path.join(test,'same-travel');
 fs.mkdirSync(dir,{recursive:true});
 const ctx=await browser.newContext({offline:true,viewport:size,locale:'zh-CN',recordVideo:{dir,size}});
 const p=await ctx.newPage(),video=p.video(),errors=[];
 p.on('pageerror',e=>{console.error(e.message);errors.push(e.message)});
 p.on('request',r=>{if(!r.url().startsWith('file:'))errors.push('External request')});
 await p.goto(pathToFileURL(path.join(root,'inspect.html')).href);
 await p.waitForFunction(()=>ui.ready);
 await p.evaluate(()=>document.fonts.ready);
 const cue=async(fn,pause)=>{
   await p.evaluate(fn);
   const state=await p.evaluate(()=>[ui.ready,ui.tick,ui.name,ui.mode,ui.mark,ui.only,
                         Math.ceil(document.querySelector('.group').getBoundingClientRect().bottom)]);
   assert.ok(state[0]&&state[6]<=size.height,'cropped cards '+state);
   console.log(Date.now(),state.join(' '));
   await p.waitForTimeout(pause)
 };
 await cue(()=>reset(),3450);
 await cue(()=>mode(0),2800);
 await cue(()=>mode(1),2300);
 await cue(()=>mode(3),2350);
 await cue(()=>document.querySelector('#only').click(),2200);
 await cue(()=>document.querySelector('#mark').click(),3800);
 await cue(()=>{reset();mode(1);setTick(low)},2200);
 await p.evaluate(()=>play());
 await p.waitForFunction(()=>ui.tick===high&&!ui.playing);
 await cue(()=>setTick(still),2550);
 await cue(()=>mode(2),1800);
 await cue(()=>choose(0),2400);
 await cue(()=>choose(1),2400);
 await cue(()=>choose(3),2400);
 await cue(()=>choose(2),3450);
 await ctx.close();
 await video.saveAs(path.join(dir,'inspection.webm'));
 await video.delete();
 assert.deepEqual(errors,[]);
 console.log('Captured offline playback successfully.');
}

async function main(browser){
 const ctx=await browser.newContext({viewport:{width:1560,height:980},deviceScaleFactor:1,
                                   locale:'zh-CN',offline:true});
 const p=await ctx.newPage(),issues=[];
 p.on('pageerror',e=>issues.push(e.message));
 p.on('request',r=>{if(!r.url().startsWith('file:'))issues.push('External request')});
 await p.goto(pathToFileURL(path.join(root,'inspect.html')).href);
 await p.waitForFunction(()=>ui.ready||document.querySelector('#err').textContent.includes('停止'));
 assert.equal(await p.evaluate(()=>ui.ready),true,await p.locator('#err').textContent());
 await p.evaluate(()=>document.fonts.ready);
 assert.equal(await p.evaluate(()=>ui.name),2);
 assert.equal(await p.evaluate(()=>ui.tick),2300);
 const cap=async name=>p.screenshot({path:path.join(test,name+'.png'),fullPage:true});
 if(draft)await cap('map-desk');
 if(poster){
   await p.screenshot({path:path.join(root,'comparison.png'),fullPage:true});
   await p.evaluate(()=>{document.getElementById('only').click();document.getElementById('mark').click()});
   await p.screenshot({path:path.join(root,'interior.png'),fullPage:true});
   await p.evaluate(()=>reset());
 }
 const mustEqual=(a,b)=>assert.equal(Number(a).toFixed(2),Number(b).toFixed(2));
 let checked=0;
 for(let n=0;n<rounds;n++){
   await p.evaluate(j=>choose(j),n);
   const items=await p.evaluate(()=>cards.map(c=>{
     const d=c.data;
     const out=[0,0,0,0,0,0];
     const events=d.when.map((x,i)=>i);
     const ord=Array.from(events).filter(i=>d.when[i]>0).sort((a,b)=>d.when[a]-d.when[b]);
     let j=0;
     for(let ix=0;ix<d.src.values.length;ix++){
       while(j<ord.length&&d.when[ord[j]]<=ix+low)out[d.part[ord[j++]]]++;
       if(!out.every((x,i)=>x===d.src.values[ix][4+i]))throw Error('Cumulative loss');
     }
     return d.src.key;
   }));
   for(const t of [1640,1735,1861,1862,1900,2100,2300,2340]){
     const v=await p.evaluate(t=>{
       setTick(t);
       return cards.map(c=>({labels:Array.from(c.block.querySelectorAll('dd')).map(a=>a.textContent),
          faces:c.last.faces,red:c.last.newFaces,output:c.last.output,caption:c.pick('.loss strong').textContent}))
     },t);
     for(let i=0;i<v.length;i++){
       const row=index.get(items[i]+'@'+t/10),d=v[i];
       assert.ok(row&&d.faces>1500&&d.output>0);
       const fmt=x=>Math.abs(x)<5?0:x/1000;
       mustEqual(d.labels[0],fmt(row[1]));mustEqual(d.labels[1],fmt(row[2]));
       mustEqual(d.labels[2],row[0]);checked++;
     }
   }
   const positions=await p.evaluate(()=>{
     setTick(still);
     const stats=[];
     for(let k=0;k<4;k++){
       mode(k);
       const current=cards.map(c=>[c.last.faces,c.last.newFaces,c.last.output]);
       document.getElementById('mark').click();
       const rest=cards.map(c=>[c.last.faces,c.last.newFaces,c.last.output]);
       if(cards.some(c=>c.ghostFaces<1))throw Error('Missing deleted cell surfaces');
       document.getElementById('shaft').click();
       if(cards.some(c=>c.last.output!==0))throw Error('Pin visibility');
       document.getElementById('shaft').click();document.getElementById('mark').click();
       stats.push({current,rest});
     }
     document.getElementById('only').click();
     if(!ui.only||ui.mode!==3||cards.some(c=>!c.last.faces))throw Error('Isolate');
     document.getElementById('shaft').click();
     if(ui.only||cards.some(c=>c.last.output))throw Error('Conflicting visibility');
     reset();
     return stats;
   });
   for(const s of positions)for(let i=0;i<3;i++){
      assert.ok(s.current[i][0]>1500&&s.rest[i][0]>1500);
      assert.ok(s.current[i][1]>=0&&s.rest[i][1]>=0);
   }
 }
 await p.evaluate(async()=>{await choose(2);reset()});
 if(draft){
   for(const modeId of [1,2,3]){
     await p.evaluate(i=>mode(i),modeId);await cap('map-mode'+modeId)
   }
   await p.evaluate(()=>document.getElementById('mark').click());
   await cap('map-rest');
   await p.evaluate(()=>{document.getElementById('mark').click();document.getElementById('only').click()});
   await cap('map-only');
   await p.evaluate(()=>document.getElementById('mark').click());
   await cap('map-exposed')
 }
 const changed=await p.evaluate(async()=>{
   const before=ui.name,caption=document.querySelector('nav button[aria-pressed=true]').textContent;
   const first=choose(0),second=choose(1);
   const same=ui.name===before&&document.querySelector('nav button[aria-pressed=true]').textContent===caption;
   await Promise.all([first,second]);
   return same&&ui.name===1&&cards.every(c=>c.data.src.key.startsWith('qwen-'));
 });
 assert.ok(changed,'labels and visible geometry must switch together');
 await p.evaluate(()=>choose(2));
 const start=await p.evaluate(()=>{reset();return ui.yaw});
 await p.locator('canvas').first().press('ArrowLeft');
 assert.equal(await p.evaluate(()=>ui.yaw),start-6);
 await p.locator('#head').press('ArrowLeft');
 assert.equal(await p.evaluate(()=>ui.tick),2299);
 const initial=await p.evaluate(()=>{
   const real=requestAnimationFrame;
   let callback;
   window.requestAnimationFrame=f=>{callback=f;return 0};
   try{
     setTick(low);play();
     callback(performance.now()-110);const a=ui.tick;
     callback(performance.now()-170);const b=ui.tick;
     callback(performance.now());const c=ui.tick;
     stop();return a===low&&b===low&&c>low&&c<high;
   }finally{window.requestAnimationFrame=real}
 });
 assert.ok(initial,'never step backward when the first frame timestamp precedes play');
 await p.evaluate(()=>{setTick(2336);play()});
 await p.waitForFunction(()=>!ui.playing);
 assert.equal(await p.evaluate(()=>ui.tick),2340);
 await p.evaluate(()=>reset());
 for(const width of [1920,1440,1024,800,768,412,375,320]){
   await p.setViewportSize({width,height:width>=1024?970:820});
   await p.evaluate(()=>display());
   const fits=await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth&&
           cards.every(c=>c.block.scrollWidth<=c.block.clientWidth+1));
   assert.ok(fits,'overflow '+width);
   if(draft&&width===375)await cap('map-phone');
 }
 assert.deepEqual(issues,[]);
 await ctx.close();
 console.log(checked,'matching readouts,',rounds*3*701,'counts, 8 widths, 4 focuses. No network requests.');
}
(async()=>{
  const browser=await chromium.launch({channel:'chrome',headless:true,args:['--disable-gpu']});
  try{if(process.argv.includes('--record'))await record(browser);else await main(browser)}
  finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
