'use strict';
const {chromium}=require('playwright');
const path=require('node:path');
const fs=require('node:fs');
const assert=require('node:assert/strict');
const {pathToFileURL}=require('node:url');
const draft=process.argv.includes('--draft'),poster=process.argv.includes('--poster');
const dir=path.resolve(draft?'work/portal/limits':'results/fracture/reach/limits');
const temp=path.resolve('work/inspection/event-chart');
fs.mkdirSync(temp,{recursive:true});
const csv=fs.readFileSync(path.join(dir,'events.csv'),'utf8').trim().split(/\r?\n/);
const header=csv.shift().split(',');
const rows=csv.map(line=>{
  const data=line.split(',');
  assert.equal(data.length,header.length);
  return Object.fromEntries(header.map((k,i)=>[k,data[i]]))
});
const seen=new Set();
async function verify(browser){
 const ctx=await browser.newContext({locale:'zh-CN',offline:true,viewport:{width:1600,height:1024}});
 const p=await ctx.newPage(),errors=[];
 p.on('pageerror',e=>errors.push(e.message));
 p.on('request',r=>{if(!r.url().startsWith('file:'))errors.push('External request')});
 await p.goto(pathToFileURL(path.join(dir,'chart.html')).href);
 await p.evaluate(()=>document.fonts.ready);
 const shot=async(name,save=false)=>p.locator('main').screenshot({path:path.join(save&&poster?dir:temp,name+'.png')});
 const audit=async()=>{
   const visible=await p.evaluate(()=>{
     const list=[];
     for(const b of document.querySelectorAll('#rows button')){
        b.click();
        if(b.getAttribute('aria-pressed')!=='true'||document.querySelectorAll('#rows [aria-pressed=true]').length!==1)throw Error('selected');
        const markers=Array.from(b.querySelectorAll('.track .symbol')).map(v=>[v.classList[1],parseFloat(v.style.left)]);
        const data=Array.from(b.querySelectorAll('.value')).map(v=>v.lastChild.textContent);
        const t=Array.from(document.querySelectorAll('.axis span')).map(k=>+k.textContent);
        list.push([b.dataset.case,data,markers,document.querySelector('.detail').innerText,t[0],t.at(-1),b.querySelector('.ending').textContent])
     }
     return list;
   });
   for(const [id,display,markers,details,lo,hi,end] of visible){
     const row=rows.find(r=>r.case===id);seen.add(id);
     assert.ok(row);
     const fmt=x=>Number(x).toFixed(2);
     assert.deepEqual(display,['loss','tear','release','arm'].map(k=>!+row.used?'—':row[k]===''?(k==='release'?'未确认':'未见'):fmt(row[k])));
     assert.equal(end,+row.used?fmt(row.end):'停算');
     assert.ok(details.includes('G'+row.grid));
     if(!+row.used){assert.equal(markers.length,0);continue}
     if(row.release!==''){
        assert.ok(details.includes(fmt(row.first_gap_mm))&&details.includes(fmt(row.next_gap_mm)));
        assert.ok(+row.confirm_step>+row.release_step&&+row.next_gap_mm>0)
     }
     for(const k of ['loss','tear','release','arm']){
       if(row[k]!=='')assert.ok(+row[k]<=hi&&+row[k]>=lo,id+' '+k+' outside scale')
     }
     const expected=['end','loss','tear','release'].filter(k=>row[k]!==''&&+row[k]>=lo&&+row[k]<=hi);
     assert.equal(expected.length,markers.length);
     for(const name of expected){
       const coord=markers.find(m=>m[0]===(name==='end'?'stop':name));
       assert.ok(coord&&Math.abs(coord[1]-100*(Number(row[name])-lo)/(hi-lo))<=.00011,name+' '+id)
     }
   }
 };
 const options=Array.from(new Set(rows.map(r=>Number(r.cap_N))));
 assert.deepEqual(await p.locator('nav button').evaluateAll(items=>items.map(b=>Number(b.dataset.cap))),options);
 for(const value of options){
    await p.locator('nav button[data-cap="'+value+'"]').press('Enter');
    await p.evaluate(()=>{document.activeElement.blur();document.querySelectorAll('#rows .group')[2].click()});
    if(value===0||value===14500||value===14250)await shot(value===0?'chart':value===14250?'lower':'hold',true);
    await audit();
    if(value!==0&&await p.locator('#scale').isVisible()){
       await p.locator('#scale').press('Enter');await audit();
       await p.locator('#scale').press('Enter')
    }
 }
 assert.equal(seen.size,rows.length);
 for(const width of [1920,1600,1350,1150,1024,920,890,760,690,660,520,428,390,350,320]){
   await p.setViewportSize({width,height:width<800?790:1000});
   const checks=await p.evaluate(()=>{
     const failed=[];
     for(const b of document.querySelectorAll('nav button')){
       b.click();
       if(document.documentElement.scrollWidth>innerWidth)failed.push('page');
       for(const cell of document.querySelectorAll('.line>span:not(.track),.detail div,.head>span')){
         if(cell.scrollWidth>cell.clientWidth+1)failed.push(cell.textContent)
       }
     }
     return [...new Set(failed)]
   });
   assert.deepEqual(checks,[],String(width)+' '+checks.join(','));
   if(width===390||width===920)await shot('compact'+width)
 }
 assert.deepEqual(errors,[]);
 await ctx.close();
 console.log(seen.size,'source rows with event placement,',options.length,'programs, two scales and 15 widths verified');
}
(async()=>{
 const b=await chromium.launch({channel:'chrome',headless:true,args:['--disable-gpu']});
 try{await verify(b)}finally{await b.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
