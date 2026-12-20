// Offline verification of the projection and every event. No desktop controls.
const {chromium}=require('playwright');
const fs=require('node:fs'),path=require('node:path');
const {pathToFileURL}=require('node:url');
const preview=process.argv.includes('--preview'),poster=process.argv.includes('--poster');
const local=path.resolve('work/projected');
const root=preview?local:path.resolve('results/fracture');
fs.mkdirSync(local,{recursive:true});
async function test(){
 const chrome=await chromium.launch({channel:'chrome',headless:true,args:['--disable-gpu']});
 try{
   const errors=[];
   const p=await chrome.newPage({viewport:{width:1520,height:1040},offline:true});
   p.on('pageerror',e=>errors.push(e.message));
   await p.goto(pathToFileURL(path.join(root,'hull/columns.html')).href);
   await p.waitForFunction(()=>document.querySelector('#explain').textContent.length>3);
   for(const [w,h] of [[1520,1040],[1024,768],[768,850],[390,844],[360,800]]){
     await p.setViewportSize({width:w,height:h});
     await p.locator('#tabs button').first().press('Enter');
     await p.locator('[data-key="deepseek"]').press('Enter');
     await p.locator('#seek').press('Home');
     if(await p.locator('#cards .rn').allTextContents().then(x=>x.some(t=>t!=='0 个退出')))throw Error('Zero state');
     await p.locator('#replay').press('Enter');
     await p.waitForTimeout(120);
     await p.locator('#replay').press('Enter');
     await p.locator('.jump').first().press('Enter');
     if(!(await p.locator('#cards .rn').first().textContent()).match(/^[1-9]/))throw Error('Event link');
     await p.locator('article svg').nth(1).press('ArrowRight');
     if(!await p.evaluate(()=>choose.i===1&&choose.cell.rect.classList.contains('active')))throw Error('Keyboard');
     await p.locator('#layers button').last().press('Enter');
     if(await p.locator('#layers [aria-pressed=true]').count()!==1)throw Error('Depth selection');
     const checks=await p.evaluate(full=>{
       const checked=[];
       if(frame)throw Error('Still playing');
       for(const id of Object.keys(data.runs)){
         mode=id;$('test').value=id;
         for(const name of Object.keys(data.labels)){
           design=name;load();
           if(scene.length!==3)throw Error('Missing resolution');
           if(document.documentElement.scrollWidth>innerWidth+1)throw Error('Horizontal overflow');
           for(const n of document.querySelectorAll('article,.space,.toolbar,.scrub,.tabs,.nums,.pad'))
             if(n.scrollWidth>n.clientWidth+2)throw Error('Overflow '+n.className);
           for(const s of scene){
             const r=s.record;
             const g=s.i+(id.endsWith('4')?2:1);
             if(!s.cells.every(c=>c.ids.length===g*(c.p===0?2:8)))throw Error('Wrong mesh for '+r.source);
             if(r.stopped){
               if(r.events.length||r.cut!=null||r.first!=null||s.root.querySelector('.jump'))throw Error('Censored event');
               go(r.end);select(s.i);
               if(s.num.textContent!=='不判读'||s.status.textContent!=='数值中止'||
                  !$('detail').textContent.includes('数值中止'))throw Error('Censored result shown');
               checked.push(r.source);
               continue;
             }
             const list=full?[low,...new Set(r.events.map(d=>d[1])),r.end]:[low,r.end];
             for(const v of list){
               go(v);
               const n=r.events.filter(q=>q[1]<=v).length;
               if(s.num.textContent!==n+' 个退出')throw Error('Mismatch in '+r.source);
               if((r.cut!=null&&v>=r.cut)&&!(s.status.textContent.includes('撕穿')||s.status.textContent.includes('中断')))throw Error('Tear');
               let shown=0;
               for(const c of s.mutable){
                  const a=c.ids.filter(([eid])=>s.events.get(eid)?.x<=v).length;
                  const colour=c.rect.getAttribute('fill');
                  if(a===0?colour!==c.fill:a===c.ids.length?colour!=='#ff7365':!colour.startsWith('url(#stripe'))throw Error('Colour');
                  shown+=a;
               }
               const outside=r.events.filter(([e,x])=>x<=v&&r.outside.includes(e)).length;
               if(shown+outside!==n)throw Error('Missing deletion');
             }
             checked.push(r.source);
           }
         }
       }
       mode='stroke';design='deepseek';$('test').value=mode;load();document.activeElement.blur();
       if(choose.cell.p!==5||scene[1].record.cut>at||scene[2].record.first!==null)throw Error('Default state');
       return checked.length;
     },w===1520);
     console.log(w,checks,'histories');
     if(w===1520||w===390){
       const target=w===1520&&poster&&!preview?path.join(root,'hull/columns.png'):path.join(local,'columns-'+w+'.png');
       await p.screenshot({path:target,fullPage:true});
       if(w===1520&&poster&&!preview&&await p.locator('#test option[value="rise"]').count()){
         await p.locator('#test').selectOption('rise');
         await p.evaluate(()=>{
           go(16.2);select(1);document.activeElement.blur();
           if(design!=='deepseek'||scene[0].record.first!==null||
              !(scene[1].record.cut<=at)||scene[2].record.first!==null||
              scene.some(s=>s.record.stopped||s.record.end<at))throw Error('Force comparison');
         });
         await p.screenshot({path:path.join(root,'hull/columns-rise.png'),fullPage:true});
         if(await p.locator('#test option[value="keep"]').count()){
           await p.locator('#test').selectOption('keep');
           await p.evaluate(()=>{
             go(10);select(1);document.activeElement.blur();
             if(design!=='deepseek'||scene.some(s=>s.record.stopped||s.record.end<at)||
               scene[0].record.first!==null||scene[2].record.first!==null||
               !(scene[1].record.cut>7.1&&scene[1].record.cut<=at))throw Error('Plateau comparison');
           });
           await p.screenshot({path:path.join(root,'hull/columns-keep.png'),fullPage:true});
         }
         if(await p.locator('#test option[value="rise4"]').count()){
           await p.locator('#test').selectOption('rise4');
           await p.locator('[data-key="doubao"]').press('Enter');
           await p.evaluate(()=>{
             go(16.08);select(2);document.activeElement.blur();
             if(design!=='doubao'||scene.some(s=>s.record.stopped||s.record.end<at)||
                !scene.slice(0,2).every(s=>s.record.cut!==null&&s.record.cut<=at)||
                !(scene[2].record.first<=at&&scene[2].record.cut>at))throw Error('G4 rise states');
           });
           await p.screenshot({path:path.join(root,'hull/columns-rise4.png'),fullPage:true});
           await p.locator('[data-key="deepseek"]').press('Enter');
         }
         if(await p.locator('#test option[value="keep4"]').count()){
           await p.locator('#test').selectOption('keep4');
           await p.locator('[data-key="deepseek"]').press('Enter');
           await p.evaluate(()=>{
             go(9);select(0);document.activeElement.blur();
             if(design!=='deepseek'||scene.some(s=>s.record.stopped||s.record.end<at)||
                !(scene[0].record.cut>7.1&&scene[0].record.cut<=at)||
                scene.slice(1).some(s=>s.record.first!==null))throw Error('G4 hold states');
           });
           await p.screenshot({path:path.join(root,'hull/columns-keep4.png'),fullPage:true});
         }
         await p.locator('#test').selectOption('stroke');
       }
     }
   }
   if(errors.length)throw Error(errors.join('\n'));
 }finally{await chrome.close()}
}
test().catch(e=>{console.error(e);process.exitCode=1});
