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
      for(const id of ['short','middle','all']){
        await key(id);await key('clock','End');
        assert(await p.evaluate(([id,n])=>ui.t===(id==='all'?60:id==='middle'?18:12)&&ui.n===n&&names.every(k=>{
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
   await p.selectOption('#metric','fork');
   const batches=await p.evaluate(()=>{
    let count=0;
    for(const n of levels)for(const k of names){
      const r=records.levels[n][k];
      if(!valid(r))continue;
      if(!(r.fork[0][0]<=0&&r.fork[1][0]>0))throw Error('alignment');
      for(let i=1;i<r.fork.length;i++){
        const [t,v]=r.fork[i];
        if(measure(r,t).value!==v||measure(r,t-1.e-7).value!==r.fork[i-1][1])throw Error('future data');
        count++;
      }
      if(measure(r,60).force!==r.fork[r.fork.length-1][1])throw Error('full duration');
    }
    setTime(7.1);
    document.activeElement.blur();
    return count;
   });
   for(const width of [320,360,390,810,1024,1366,1920,1600]){
      await p.setViewportSize({width,height:960});await p.waitForTimeout(110);
      assert(await p.evaluate(()=>{
        if(document.documentElement.scrollWidth>innerWidth)return false;
        for(const el of document.querySelectorAll('header,#tools,.time,article,.row,.summary,.key,.message')){
           if(el.scrollWidth>el.clientWidth+2)return false;
        }
        return names.every(k=>{
          const c=chart[k],r=records.levels[15000][k],v=measure(r,ui.t);
          return c.val.textContent===number(v.force)+' kN'&&c.legend.textContent==='推杆反力'&&
             Math.abs(c.point.cy.baseVal.value-c.y(v.force))<.001;
        });
      }),String(width)+' force layout');
   }
   if(poster)await p.screenshot({path:path.join(folder,'fork.png'),fullPage:true});
   await p.selectOption('#metric','shoe');
   assert(await p.evaluate(()=>!ui.fork&&ui.t===7.1));
   for(const w of [320,360,390,810,1024,1366,1920,1600]){
     await p.setViewportSize({width:w,height:960});await p.waitForTimeout(75);
     for(const metric of ['fork','shoe']){
       await p.selectOption('#metric',metric);
       const result=await p.evaluate(()=>{
         for(const b of document.querySelectorAll('[data-at]')){
           b.click();
           const t=+b.dataset.at;
           if(ui.t!==t||t>ui.limit||by('moment').textContent!==number(t)+' ms')return 'alignment';
           const cells=[...document.querySelectorAll('#matrix td')];
           if(cells.length!==levels.length*names.length)return 'rows';
           for(const [n,row] of matrixRows){
             for(const [i,k] of names.entries()){
               const q=records.levels[n][k],v=measure(q,t),c=row.cells[i];
               if(!v){if(c.td.dataset.mark!=='-1')return 'incomplete';continue}
               const label={'尚未触发损伤':'未触发','已触发软化':'软化','局部破坏':'局部破坏','孔边单侧撕穿':'单侧撕穿','材料路径中断':'路径中断'}[v.state];
               if(c.tag.textContent!==label+(q.stop+1.e-7<t?'*':''))return 'state '+n+' '+k;
               if(c.read.textContent!==number(v.value)+(ui.fork?' kN':' mm'))return 'reading '+n+' '+k;
             }
             if(innerWidth===1600){
               row.button.click();if(ui.n!==n||+by('load').value!==n||ui.t!==t)return 'toggle';
             }
           }
           if(document.documentElement.scrollWidth>innerWidth+1)return 'viewport';
           for(const v of document.querySelectorAll('.matrix,.matrix td,.matrix th,.matrix button,.matrix table')){
             if(v.scrollWidth>v.clientWidth+2)return 'overflow '+v.tagName+' '+v.textContent.slice(0,30);
           }
         }
         return '';
       });
       assert.equal(result,'',w+' '+metric+' '+result);
     }
     if(w===320||w===390)await p.screenshot({path:path.join(work,'map-'+w+'.png'),fullPage:true});
   }
   const [header,...lines]=fs.readFileSync(path.join(folder,'hold_windows.csv'),'ascii').trim().split(/\r?\n/);
   const fields=header.split(',');
   const csv=lines.map(line=>Object.fromEntries(line.split(',').map((v,i)=>[fields[i],v])));
   const pairs=await p.evaluate(rows=>{
     if(rows.length!==document.querySelectorAll('[data-at]').length*names.length*levels.length)throw Error('Windows');
     for(const row of rows){
       const q=records.levels[row.cap_N][row.name],t=Number(row.window_ms),m=measure(q,t);
       if(!m){
         if(row.tear_by_time!=='unknown'||row.state_at_last!=='')throw Error('Missing '+row.case);
         continue;
       }
       const state={'尚未触发损伤':'no_onset','已触发软化':'damage','局部破坏':'loss','孔边单侧撕穿':'tear','材料路径中断':'split'}[m.state];
       if(state!==row.state_at_last||Math.abs(m.z-Number(row.shoe_mm))>1.e-6||
           Number(row.reaction_at_ms)!==m.asof||Number(row.fork_kN)!==m.force||
           Number(row.elapsed_ms)!==m.elapsed||Number(row.earlier_stop)!==Number(t>m.elapsed))
         throw Error('Disagreement '+row.case+' '+t);
       for(const k of ['tear','split']){
         const observed=q[k]!=null&&q[k]<=m.elapsed?'yes':t>m.elapsed?'unknown':'no';
         if(observed!==row[k+'_by_time'])throw Error('Status '+row.case);
       }
     }
     return rows.length;
   },csv);
   console.log('Compared',pairs,'CSV windows with the viewer');
   console.log('Confirmed',batches,'force windows and eight force layouts');
   assert.deepEqual(errors,[]);
   const paired=await p.evaluate(()=>names.every(k=>valid(records.levels[14500]?.[k])));
   if(paired){
     await p.setViewportSize({width:1600,height:1050});
     await p.selectOption('#metric','fork');await p.selectOption('#load','14500');
     await key('short');await p.locator('[data-at="16"]').press('Enter');
     await p.waitForFunction(()=>!queued&&ui.n===14500&&ui.limit===18&&ui.t===16);
     const observed=await p.evaluate(()=>{
       document.activeElement.blur();scrollTo(0,0);
       return names.map(k=>{
         const r=records.levels[14500][k],s=measure(r,ui.t);
         return [number(s.value),s.done,ui.t>=r.tear&&r.tear!==null];
       });
     });
     assert.deepEqual(observed,[['7.46',false,true],['6.87',false,true],['57.54',false,false],['57.93',false,false]]);
     await p.screenshot({path:path.join(poster?folder:work,'hold-14500.png'),fullPage:true});
   }
   console.log('Plateau playback passed at eight widths');
 }finally{await browser.close()}
}
main().catch(e=>{console.error(e);process.exitCode=1});
