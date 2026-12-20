'use strict';
// Check the real offline page in an empty, network-disabled browser profile.
const {chromium}=require('playwright');
const path=require('node:path'),fs=require('node:fs'),assert=require('node:assert/strict');
const {pathToFileURL}=require('node:url');
const root=path.resolve('results/fracture/reach');
const work=path.resolve('work/inspection/after15');
const raw=fs.readFileSync(path.join(root,'pair.csv'),'utf8').trim().split(/\r?\n/).map(s=>s.split(','));
const columns=raw.shift();
function values(row){
 return row.map((v,i)=>!i||v===''?v:Number(v))
}
async function record(browser){
 const size={width:1920,height:1080};
 const ctx=await browser.newContext({viewport:size,recordVideo:{dir:work,size},locale:'zh-CN',offline:true});
 const p=await ctx.newPage(),video=p.video(),errs=[];
 p.on('pageerror',e=>errs.push(e.message));
 p.on('request',r=>{if(!r.url().startsWith('file:'))errs.push('External resource')});
 await p.goto(pathToFileURL(path.join(root,'pair.html')).href);
 await p.waitForFunction(()=>ui.ready);
 const pose=async(index,hold)=>{
   await p.evaluate(i=>{set(i)},index);
   await p.waitForFunction(i=>ui.index===i,index);
   await p.waitForTimeout(hold)
 };
 await pose(0,3600);await pose(1,3900);await pose(2,600);await pose(3,600);
 await pose(4,3500);await pose(5,3400);
 for(let i=6;i<=16;i++)await pose(i,i===16?3200:[7,10].includes(i)?1600:520);
 await p.evaluate(()=>$('wide').click());await p.waitForTimeout(2500);
 await p.evaluate(()=>$('wide').click());await p.waitForTimeout(2400);
 await ctx.close();await video.saveAs(path.join(work,'pair.webm'));await video.delete();
 assert.deepEqual(errs,[]);
 console.log('Captured live offline comparison at 1920 by 1080');
}
async function run(){
 fs.mkdirSync(work,{recursive:true});
 const browser=await chromium.launch({channel:'chrome',headless:true,args:['--disable-gpu']});
 const errors=[];
 try{
   if(process.argv.includes('--record'))return await record(browser);
   const ctx=await browser.newContext({offline:true,viewport:{width:1440,height:960},locale:'zh-CN'});
   const p=await ctx.newPage();
   p.on('pageerror',e=>errors.push(String(e)));
   p.on('request',r=>{if(!r.url().startsWith('file:'))errors.push('Unexpected network request')});
   await p.goto(pathToFileURL(path.join(root,'pair.html')).href);
   await p.waitForFunction(()=>ui.ready);
   const csv=raw.map(values);
   const result=await p.evaluate((rows)=>{
     const timesOK=timeline.length===22&&timeline[5]===allThrough;
     if(!timesOK||runs.length!==8||rows.length!==8*timeline.length)throw Error('missing data');
     for(const [i,t] of timeline.entries()){
       set(i);
       if(+$('step').value!==i||$('elapsed').textContent!==digits(times[i],3))throw Error('wrong clock');
       for(const [j,v] of runs.entries()){
          const tile=tiles[j],r=rows[j*timeline.length+i],shown=valueAt(v,i);
          const {obs:x}=shown;
          if(r[0]!==v.key||r[1]!==t||r[2]!==times[i]||r[3]!==+shown.stopped||
             r[4]!==x.step||r[5]!==x.after_ms||r[6]!==x.foot_N||r[7]!==x.fork_N||
             r[8]!==x.shoe_mm||r[9]!==x.removed||r[10]!==+!!x.plane||
             r[11]!== (x.plane?.lower_mm??''))throw Error('mismatch '+v.key);
          if((x.step<t)!==shown.stopped||x.step>t||x.step>=v.release!==!!x.plane)throw Error('time ordering');
          if(tile.flag.textContent!==states[r[10]]||tile.vals[0].textContent!==digits(r[8])||
             tile.vals[1].textContent!==fmt(r[7])||tile.tile.classList.contains('ended')!==shown.stopped||
             tile.tile.classList.contains('done')!==!!r[10])throw Error('display does not match data');
          if(shown.stopped&&!tile.hint.textContent.includes(digits(r[5],3)))throw Error('stale readout');
          const c=tile.c;
          const visible=c.getContext('2d').getImageData(0,0,c.width,c.height).data;
          let orange=0,metal=0;
          for(let k=0;k<visible.length;k+=4){
             const red=visible[k],blue=visible[k+2];
             if(red>170&&red-blue>80)orange++;
             if(red>70&&blue>red+5)metal++;
          }
          if(orange<12||metal<120)throw Error('missing section '+v.key+' '+i)
       }
     }
     set(1);
     return {count:timeline.length,marks:runs.map(r=>r.release),delays:runs.map(r=>r.tear_ms)};
   },csv);
   const key=async(id,k='Enter')=>p.locator('#'+id).press(k);
   const select=async(n)=>p.locator('#jump button').nth(n).press('Enter');
   await select(0);await key('next');assert.equal(await p.evaluate(()=>ui.index),1);
   await key('prev');await key('step','End');assert.equal(await p.evaluate(()=>ui.index),result.count-1);
   await key('run');await p.waitForFunction(()=>ui.index>=1&&ui.job!==null);await key('run');
   assert(await p.evaluate(()=>ui.job===null));
   await select(2);assert.equal(await p.evaluate(()=>ui.index),5);
   await select(3);assert.equal(await p.evaluate(()=>ui.index),16);
   await key('wide');assert(await p.evaluate(()=>ui.wide&&$('mesh').disabled));
   await key('wide');await key('mesh');assert(await p.evaluate(()=>!ui.mesh&&!ui.wide));
   await key('mesh');await p.locator('summary').press('Enter');
   const [file]=await Promise.all([p.waitForEvent('download'),key('save')]);
   assert(file.suggestedFilename()==='paired-1887232.csv');
   const saved=fs.readFileSync(await file.path(),'utf8').trim().split(/\r?\n/).map(s=>s.split(','));
   assert.deepEqual(saved.shift(),columns);
   assert.deepEqual(saved.map(values),csv.filter(r=>r[1]===1887232));
   await p.locator('summary').press('Enter');await select(1);
   const widths=[320,351,360,390,412,540,640,768,960,961,1024,1240,1280,1440,1660,1920];
   for(const width of widths){
      await p.setViewportSize({width,height:width<700?844:960});
      await p.evaluate(()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r))));
      for(const idx of [0,1,5,16,21]){
        const check=await p.evaluate(i=>{
          paint(i);
          let top=tiles.map(t=>t.tile.getBoundingClientRect().height);
          const horizontal=document.documentElement.scrollWidth-innerWidth;
          const crop=Math.max(...[...document.querySelectorAll('.read,.top,.tile,.cap,.value,.row,.ctl,main')].map(x=>x.scrollWidth-x.clientWidth));
          const visible=tiles.every(t=>t.c.width>=110&&t.c.height>=110);
          return [horizontal,crop,visible,Math.round(Math.max(...top)-Math.min(...top))];
        },idx);
        assert(check[0]<=1&&check[1]<=1&&check[2],JSON.stringify({width,idx,check}));
      }
   }
   if(process.argv.includes('--poster')){
     await p.setViewportSize({width:1560,height:1000});
     for(const i of [1,4,5,16]){
       await p.evaluate(i=>paint(i),i);
       await p.evaluate(()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r))));
       await p.screenshot({path:path.join(work,'clock-'+i+'.png'),fullPage:true});
     }
     fs.copyFileSync(path.join(work,'clock-1.png'),path.join(root,'compare.png'));
   }
   assert.deepEqual(errors,[]);
   console.log('Verified',csv.length,'readouts,',widths.length,'widths, play, end states and export');
 }finally{await browser.close()}
}
run().catch(e=>{console.error(e);process.exitCode=1});
