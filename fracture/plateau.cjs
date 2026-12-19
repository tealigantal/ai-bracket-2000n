'use strict';
// Offline Chrome verifies every source sample, event marker, timeline and viewport.
const {chromium}=require('playwright');
const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict');
const {pathToFileURL}=require('node:url');
const folder=path.resolve('results/fracture/ramp'),work=path.resolve('work/inspection/force');
const poster=process.argv.includes('--poster');
async function main(){
 fs.mkdirSync(work,{recursive:true});
 const browser=await chromium.launch({channel:'chrome',headless:true,args:['--disable-gpu']});
 const errors=[];
 try{
   const context=await browser.newContext({offline:true,locale:'zh-CN'});
   const p=await context.newPage();
   p.on('pageerror',e=>errors.push(e.message));
   p.on('request',r=>{if(!r.url().startsWith('file:'))errors.push('External resource')});
   await p.goto(pathToFileURL(path.join(folder,'hold.html')).href);
   const key=(id,k='Enter')=>p.locator('#'+id).press(k);
   await p.waitForFunction(()=>!!document.querySelector('path[data-n]')&&!queued);
   const totals=await p.evaluate(()=>{
      let sample=0,area=0;
      for(const n of levels)for(const k of names){
         const row=records.levels[n][k];
         if(!valid(row))continue;
         area++;
         for(const [t,z] of row.samples){
            if(Math.abs(measure(row,t).z-z)>1.e-7)throw Error('Mismatch '+row.key);
            sample++;
         }
         for(const [ev,st] of [['loss','局部破坏'],['tear','孔边单侧撕穿']]){
           if(row[ev]==null||row[ev]<0||row[ev]>row.stop)continue;
           const t=row[ev];
           if(ev==='loss'&&row.tear===t)continue;
           if(measure(row,t).state!==st||measure(row,t-.000001).state===st)throw Error('Event '+row.key);
         }
         if(!measure(row,60).done||measure(row,60).elapsed!==row.stop)throw Error('End '+row.key);
      }
      return {sample,area,values:levels};
   });
   console.log('Checked plateau samples and events',totals);
   await key('zero');await key('clock','ArrowRight');
   assert.equal(await p.evaluate(()=>ui.t),.1);
   await key('go');await p.waitForFunction(()=>ui.t>.32);await key('go');
   assert(await p.evaluate(()=>!animation));
   for(const n of totals.values){
      await p.selectOption('#load',String(n));
      for(const id of ['short','all']){
        await key(id);await key('clock','End');
        assert(await p.evaluate(([id,n])=>ui.t===(id==='all'?60:12)&&ui.n===n&&names.every(k=>{
           const row=records.levels[n][k];
           if(!valid(row))return true;
           const c=chart[k],m=measure(row,ui.t);
           return c.val.textContent===mm(m.z)&&Math.abs(c.point.cx.baseVal.value-c.x(m.elapsed))<.001&&
                c.root.querySelectorAll('[data-event]').length===['loss','tear'].filter(ev=>row[ev]!=null&&row[ev]>=0&&row[ev]<=ui.t).length;
        }),[id,n]));
      }
   }
   await key('short');await p.selectOption('#load','15000');
   for(let i=0;i<4;i++){
      const buttons=p.locator('article').nth(i).locator('.summary button');
      assert.equal(await buttons.count(),2);
      for(let j=0;j<2;j++){
        await buttons.nth(j).press('Enter');
        assert(await p.evaluate(([idx,ev])=>{
           const r=records.levels[15000][names[idx]],q=measure(r,ui.t);
           return r[ev]===ui.t&&q.warm&&chart[names[idx]].state.textContent===q.state;
        },[i,j?'tear':'loss']));
      }
   }
   await p.evaluate(()=>{setTime(5.5);document.activeElement.blur()});
   for(const [width,height] of [[1600,960],[1920,1080],[1366,768],[1024,768],[810,1050],[390,844],[360,740],[320,680]]){
      await p.setViewportSize({width,height});await p.waitForTimeout(120);
      const bad=await p.evaluate(()=>{
        const a=[];
        if(document.documentElement.scrollWidth>innerWidth)a.push('document width');
        for(const el of document.querySelectorAll('header,#tools,.time,article,.row,.summary,.key,.message')){
           if(el.scrollWidth>el.clientWidth+2)a.push(el.className||el.tagName);
        }
        return a;
      });
      assert.deepEqual(bad,[],String(width)+' '+bad);
      if([1600,390].includes(width))await p.screenshot({path:path.join(width===1600&&poster?folder:work,width===1600?'hold.png':'hold-mobile.png'),fullPage:true});
   }
   assert.deepEqual(errors,[]);
   console.log('Plateau playback passed at eight widths');
 }finally{await browser.close()}
}
main().catch(e=>{console.error(e);process.exitCode=1});
