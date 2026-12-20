'use strict';
const fs=require('node:fs');
const path=require('node:path');
const {pathToFileURL}=require('node:url');
const assert=require('node:assert/strict');
const {chromium}=require('playwright');
const draft=process.argv.includes('--draft'),poster=process.argv.includes('--poster');
const root=path.resolve(draft?'work/portal':'results/fracture/reach/grids');
const tmp=path.resolve('work/inspection/grid-frames');
fs.mkdirSync(tmp,{recursive:true});
const rows=fs.readFileSync(path.join(root,'frames.csv'),'utf8').trim().split(/\r?\n/).slice(1).map(r=>r.split(','));
assert.ok(rows.every(r=>r.length===18));
const actual=rows.filter(r=>r[3]!=='');
const byKey=new Map(actual.map(r=>[r[0]+'@'+r[3],r]));
assert.equal(actual.length,byKey.size);
const file=pathToFileURL(path.join(root,'bench.html')).href;
async function check(browser){
 const ctx=await browser.newContext({offline:true,locale:'zh-CN',viewport:{width:1600,height:1024}});
 const page=await ctx.newPage(),error=[];
 page.on('pageerror',e=>error.push(e.message));
 page.on('request',r=>{if(!r.url().startsWith('file:'))error.push('External resource')});
 await page.goto(file);
 await page.waitForFunction(()=>ui.ready||document.querySelector('#issue').textContent.includes('无法'));
 assert.equal(await page.evaluate(()=>ui.ready),true,await page.locator('#issue').textContent());
 await page.evaluate(()=>document.fonts.ready);
 const shot=async name=>page.screenshot({path:path.join(poster?root:tmp,name+'.png'),fullPage:true});
 const size=await page.evaluate(()=>[db.names.length,db.levels.length]);
 if(!draft)assert.equal(size[0],4);
 if(poster||draft){
    await shot('bench');
    await page.evaluate(()=>{document.querySelector('#all').click();chooseView(1)});
    await shot('all');
    await page.evaluate(()=>reset())
 }
 const seen=new Set();
 for(let j=0;j<size[0];j++){
   await page.evaluate(j=>select(j),j);
   const reports=await page.evaluate(()=>{
     const out=[];
     if(ui.cards.length!==db.levels.length*2)throw Error('slot count');
     // Check every timestamp in each station and every pairwise gap.
     for(const c of ui.cards){
       const data=c.d,F=data.run.frames;
       if(!data.run.usable)continue;
       if(data.src.grid===4&&data.fac.every(v=>v<32768))throw Error('owner label width');
       for(const t of ui.stamps){
         const i=atOrBefore(F,t);
         if(i>=0&&F[i].clock>t||i+1<F.length&&F[i+1].clock<=t)throw Error('ahead of evidence')
       }
       for(const f of F){
         ui.t=f.clock;card(c,true);
         if(c.now.step!==f.step||!c.stats.faces)throw Error('temporal synchronization');
         if(!!c.line!==!!f.plane)throw Error('wrong separating plane');
         if(f.plane){
           const {p0,p1,x,y,scale,nx,nz}=c.line;
           for(const [u,v] of [p0,p1,[x,y]]){
             const px=f.focus[0]+(v-c.canvas.height/2)/scale;
             const pz=f.focus[2]+(u-c.canvas.width/2)/scale;
             if(Math.abs(px*nx+pz*nz-f.plane.plane_mm)>.00001)throw Error('misplaced plane')
           }
         }
         const counters=[0,0,0,0,0,0];
         for(let i=0;i<data.when.length;i++){
           if(data.when[i]>0&&data.when[i]<=f.step)counters[data.part[i]]++;
         }
         if(counters.some((x,k)=>x!==f.lost[k]))throw Error('deletion clock');
         out.push({id:data.run.case+'@'+f.step,t:f.clock,display:[...c.block.querySelectorAll('dd')].map(d=>d.textContent),
                  counts:f.lost,tear:f.torn,split:f.split,lower:f.plane?.lower_mm})
       }
     }
     const end=ui.stamps.at(-1);
     for(const c of ui.cards){
       if(c.d.release){
          c.get('button').click();
          if(ui.t!==c.d.release.clock)throw Error('deadline');
          next(-1);
          if(ui.t<c.d.release.clock&&c.now?.plane)throw Error('early release');
       }else if(!c.get('button').disabled)throw Error('unconfirmed');
     }
     scrub(end);
     for(const c of ui.cards)if(c.d.run.usable&&c.now!==c.d.run.frames.at(-1))throw Error('beyond stop');
     for(const k of [0,1,2]){
       chooseView(k);
       if(ui.cards.some(c=>c.now&&c.stats.output<=0))throw Error('missing shaft');
       document.querySelector('#hide').click();
       if(ui.cards.some(c=>c.now&&c.stats.output>0))throw Error('visibility');
       document.querySelector('#hide').click();
     }
     reset();
     return out
   });
   for(const r of reports){
     const x=byKey.get(r.id);
     assert.ok(x&&!seen.has(r.id));seen.add(r.id);
     assert.equal(Math.round(Number(x[4])*1e6),r.t);
     assert.deepEqual(r.counts,x.slice(8,14).map(Number));
     assert.equal(Number(r.tear),+x[14]);assert.equal(Number(r.split),+x[15]);
     assert.equal(r.lower??'',x[16]===''?'':Number(x[16]));
     const fmt=s=>Math.abs(+s)<5?'0.00':(+s/1000).toFixed(2);
     assert.deepEqual(r.display,[fmt(x[6]),fmt(x[7]),Number(x[5]).toFixed(2)])
   }
 }
 assert.equal(seen.size,actual.length);
 await page.evaluate(async()=>{await select(Math.min(db.names.length-1,2));reset()});
 const y=await page.evaluate(()=>ui.yaw);
 await page.locator('canvas').first().press('ArrowRight');
 assert.equal(await page.evaluate(()=>ui.yaw),y+7);
 await page.evaluate(()=>{reset();scrub(ui.stamps.at(-1)-50000);play()});
 await page.waitForFunction(()=>!ui.run);
 assert.ok(await page.evaluate(()=>ui.t===ui.stamps.at(-1)));
 for(const width of [1920,1600,1350,1280,1024,900,770,600,390,320]){
    await page.setViewportSize({width,height:width>=1200?990:800});
    const fits=await page.evaluate(()=>{
      reset();
      return document.documentElement.scrollWidth<=innerWidth&&
            ui.cards.every(c=>c.block.scrollWidth<=c.block.clientWidth+1&&
                             c.get('.results').scrollWidth<=c.get('.results').clientWidth+1)
    });
    assert.ok(fits,'page overflow '+width);
    if(draft&&width===390)await shot('mobile')
 }
 assert.deepEqual(error,[]);
 await ctx.close();
 console.log(size.join(' designs by '),'meshes,',seen.size,'stored poses, plane projection, step selection, 10 widths verified')
}
async function record(browser){
 const dir=path.resolve('work/inspection/grid-clock'),size={width:1920,height:1080};
 fs.mkdirSync(dir,{recursive:true});
 const ctx=await browser.newContext({offline:true,viewport:size,locale:'zh-CN',recordVideo:{dir,size}});
 const p=await ctx.newPage(),video=p.video(),errors=[];
 p.on('pageerror',e=>errors.push(e.message));
 p.on('request',r=>{if(!r.url().startsWith('file:'))errors.push('External resource')});
 await p.goto(file);
 await p.waitForFunction(()=>ui.ready);
 await p.evaluate(()=>document.fonts.ready);
 const cue=async(fn,pause,arg)=>{
    await p.evaluate(fn,arg);
    const state=await p.evaluate(()=>({
       name:db.names[ui.name],view:ui.mode,clock:ui.t,ready:ui.ready,
       total:ui.cards.length,visible:ui.cards.filter(c=>!!c.now).length,
       separated:ui.cards.filter(c=>c.now?.plane).length,
       bottom:Math.ceil(document.querySelector('footer').getBoundingClientRect().bottom),
       overflow:document.documentElement.scrollWidth>innerWidth
    }));
    assert.ok(state.ready&&!state.overflow&&state.bottom<=size.height,JSON.stringify(state));
    assert.equal(state.visible,state.total);
    console.log(Date.now(),state.name,state.view,state.clock,state.separated,state.total);
    await p.waitForTimeout(pause)
 };
 await cue(()=>reset(),3950);
 await cue(()=>{chooseView(1);document.querySelector('#mesh').click()},2500);
 await cue(()=>{reset();scrub(Math.max(...ui.cards.map(c=>c.d.run.frames[0].clock)))},1950);
 await p.evaluate(()=>play());
 await p.waitForFunction(()=>!ui.run&&ui.t===ui.stamps.at(-1),null,{timeout:60000});
 await cue(()=>chooseView(2),3100);
 await cue(()=>{document.querySelector('#mesh').click();chooseView(1)},2500);
 for(const n of [0,1,3]){
    await cue(async i=>{await select(i);scrub(ui.stamps.at(-1))},3200,n);
    assert.equal(await p.evaluate(()=>ui.name),n);
 }
 await cue(async()=>{await select(2);reset()},4200);
 await ctx.close();
 await video.saveAs(path.join(dir,'clock.webm'));
 await video.delete();
 assert.deepEqual(errors,[]);
 console.log('Recorded the four designs and both loading programs offline.')
}
(async()=>{
 const browser=await chromium.launch({channel:'chrome',headless:true,args:['--disable-gpu']});
 try{if(process.argv.includes('--record'))await record(browser);else await check(browser)}
 finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
