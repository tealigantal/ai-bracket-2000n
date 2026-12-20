// No network, pointer or desktop interaction. Check the actual released HTML.
'use strict';
const {chromium}=require('playwright');
const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict');
const {pathToFileURL}=require('node:url');
const dir=path.resolve('work/inspection/force'),preview=process.argv.includes('--preview');
const root=path.resolve(preview?'work/inspect-rise':'results/fracture/ramp');
const anchor=preview?root:path.resolve('results/fracture/reach');
const poster=process.argv.includes('--poster'),record=process.argv.includes('--record');
fs.mkdirSync(dir,{recursive:true});
const size={width:1920,height:1080};
const sizes=[[1920,1080],[1366,768],[1280,720],[1024,768],[768,1000],[390,844],[360,740],[320,680]];

async function verify(p){
 const key=(id,k='Enter')=>p.locator('#'+id).press(k);
 const settle=()=>p.waitForFunction(()=>!dirty&&!fresh);
 const where=await p.evaluate(()=>[view.t,view.selected]);
 const states=await p.evaluate(()=>{
   let n=0;
   for(const d of rigs){
     const elapsed=d.batch*d.dt;
     for(let j=0;j<=d.b;j++){
       const t=j*elapsed;
       const a=sample(d,t);
       const active=d.drop.filter(k=>k*d.dt<=a.live+1.e-9).length;
       if(t<=d.end&&Math.abs(a.h-d.z[j])>.0001)throw Error('Position '+d.key+' '+j);
       if(a.gone!==active)throw Error('Loss count');
       if((t>d.end+1.e-6)&&!a.finished)throw Error('Extrapolation');
       n++;
     }
     if(d.damage){
       if(Math.abs(command(d.damage.t)-d.damage.n)>=.002)throw Error('Damage onset');
       if(d.loss&&d.damage.t>d.loss.t)throw Error('Late damage');
     }
     for(const e of [d.loss,d.side,d.span,d.free]){
       if(!e)continue;
       const q=sample(d,e.t);
       if(Math.abs(command(e.t)-e.n)>.002||!q.gone)throw Error('Event command');
       if(!(sample(d,e.t-.5*d.dt).gone<q.gone))throw Error('Deletion step');
     }
   }
   return n;
 });
 console.log(states,'surface states and time/force mapping checked');
 await key('zero');await settle();
 assert(await p.evaluate(()=>view.t===0&&$('prev').disabled&&rigs.every(r=>!r.now.gone&&!r.visible.output)));
 await key('next');await settle();
 assert(await p.evaluate(()=>Math.abs(view.t-chosen().batch*chosen().dt)<.000001));
 await key('prev');await settle();
 await key('head','ArrowRight');await settle();
 assert(await p.evaluate(()=>view.t===.1));
 await key('hide');await key('mesh');await settle();
 assert(await p.evaluate(()=>!view.mesh&&!view.hide&&rigs.every(r=>r.visible.output>0)));
 await key('wide');await settle();
 await p.locator('.panel canvas').first().press('ArrowLeft');await settle();
 assert(await p.evaluate(()=>view.wide&&view.yaw===-41));
 await key('reset');await key('wide');await key('solo');
 await p.selectOption('#focus','deepseek');await settle();
 assert(await p.evaluate(()=>chosen().key==='deepseek'&&rigs.filter(r=>!r.panel.hidden).length===1));
 for(const b of await p.locator('#onset button:enabled').all()){
   const x=+(await b.getAttribute('data-n'));
   await b.press('Enter');await settle();
   assert(Math.abs(await p.evaluate(()=>command(view.t))-x)<.0001);
 }
 await key('solo');await key('hide');await key('mesh');await key('zero');
 for(const mode of [0.6,5,12]){
   await key('zero');await settle();
   const value=await p.evaluate(v=>Array.from($('speed').options).find(o=>Number(o.value)===v)?.value,mode);
   assert(value);
   await p.selectOption('#speed',value);
   await key('play');await p.waitForFunction(()=>view.t>.2);await key('play');
   assert(await p.evaluate(()=>view.t>.2&&!anim));
 }
 await p.selectOption('#speed','5');
 for(const k of ['doubao','qwen','deepseek','kimi']){
   await p.selectOption('#focus',k);await settle();
   for(const row of await p.locator('#events button:enabled').all()){
     await row.press('Enter');await settle();
     assert(await p.evaluate(()=>chosen().now.gone>0&&chosen().visible.newFaces>0&&!!document.querySelector('#events button.on')));
   }
 }
 for(const [width,height] of sizes){
   await p.setViewportSize({width,height});await p.waitForTimeout(130);
   const errors=await p.evaluate(([t,k])=>{
     const issues=new Set();
     for(const time of [0,t,data.duration]){
       select(k);seek(time);draw();
       if(document.documentElement.scrollWidth>innerWidth+2)issues.add('page width');
       if(innerWidth>950&&document.documentElement.scrollHeight>innerHeight+2)issues.add('page height');
       if(time===data.duration&&!rigs.every(d=>d.now.finished&&d.mode.textContent.includes('kN')))issues.add('stop');
       for(const el of document.querySelectorAll('button,.panel,.pick,.meta,.buttons,.stamp,.spec,#key,.readings,.strip')){
         if(el.scrollWidth>el.clientWidth+3)issues.add(el.tagName+' '+el.className);
       }
     }
     seek(t);document.activeElement.blur();draw();
     return [...issues];
   },where);
   assert.deepEqual(errors,[],String(width)+' '+errors);
   if([1920,390].includes(width))await p.screenshot({path:path.join(poster&&width===1920?root:dir,width===1920?'inspect.png':'mobile.png'),fullPage:true});
 }
 if(await p.evaluate(()=>data.extended)){
   const proof=JSON.parse(fs.readFileSync(path.join(anchor,'summary.json'),'utf8'));
   const earliest=proof.filter(v=>v.law==='beyondRise');
   assert.equal(earliest.length,4);
   const total=await p.evaluate(trials=>{
     let checked=0;
     for(const item of trials){
       const d=rigs.find(q=>q.key===item.name),f=item.first_sustained;
       if(!f||!d.release||d.side.t>=d.release.t||d.release.t>=d.end||d.span||d.free)throw Error('release metadata');
       if(Math.abs(d.release.n-f.force_N)>.0001||Math.abs(d.release.t-f.time_ms)>.000001||
          Math.abs(d.release.lower-f.plane.lower_mm)>.0001||Math.abs(d.end-item.events.accepted_until_ms)>.000001)throw Error('unmatched source');
       for(const frame of item.frames){
         const at=frame.step*d.dt;
         const pt=sample(d,at);
         if(Math.abs(pt.h-frame.shoe_mm)>.00002||Math.abs(command(at)-frame.force_N)>.001)throw Error('geometry or force');
         const actual=d.release.t<=at+1.e-8;
         if(actual&&!(frame.plane?.lower_mm>0))throw Error('missed reversal');
         if(Math.abs(d.release.t-at)<1.e-8&&Math.abs(pt.h-d.release.shoe)>.00002)throw Error('bad travel');
         checked++;
       }
       if(Math.abs(sample(d,d.end).h-300)>1)throw Error('bad limit');
     }
     return checked;
   },earliest);
   console.log('Matched',total,'complete batches in the overtravel record');
   await p.setViewportSize(size);
   await p.evaluate(()=>{
     if(!view.hide)$('hide').click();
     select(0);$('events').children[2].click()
   });await settle();
   assert(await p.evaluate(()=>!view.hide&&rigs.every(d=>d.visible.output>0)&&
     rigs[0].status.textContent==='推杆销已脱出'&&rigs[1].status.textContent==='推杆销已脱出'&&
     rigs[2].status.textContent==='孔边单侧撕穿'&&rigs[3].status.textContent==='孔边单侧撕穿'));
   await p.screenshot({path:path.join(dir,'two-certified.png'),fullPage:true});
   await p.evaluate(()=>{select(2);$('events').children[2].click();document.activeElement.blur()});await settle();
   assert(await p.evaluate(()=>rigs.every(d=>d.status.textContent==='推杆销已脱出')&&$('key').textContent.includes('1.84 mm')));
   await p.screenshot({path:path.join(poster?root:dir,'released.png'),fullPage:true});
   await key('wide');await settle();
   await p.screenshot({path:path.join(dir,'extended-wide.png'),fullPage:true});
   await key('wide');await settle();
   await p.setViewportSize({width:390,height:844});await settle();
   await p.screenshot({path:path.join(dir,'extended-mobile.png'),fullPage:true});
 }
 console.log('Matched 8 screen widths and offline playback controls');
}

async function film(p){
 const wait=ms=>p.waitForTimeout(ms);
 const command=async(fn,hold)=>{await p.evaluate(fn);await p.waitForFunction(()=>!dirty);await wait(hold)};
 const advance=async(limit,speed)=>{
   await p.evaluate(x=>{
     const menu=$('speed');
     menu.selectedIndex=Array.from(menu.options).findIndex(o=>Number(o.value)===x);
     if(menu.selectedIndex<0||!(Number(menu.value)>0))throw Error('Unknown playback speed');
     $('play').click();
   },speed);
   await p.waitForFunction(x=>view.t>=x,limit,{timeout:60000});
   await p.evaluate(x=>seek(x),limit);
 };
 const [duration,start,loss]=await p.evaluate(()=>[data.duration,data.start,
    Math.min(...rigs.map(d=>d.loss?d.loss.t:d.end))]);
 await command(()=>{$('hide').click();$('mesh').click();$('wide').click();select(0);seek(0)},1900);
 await advance(16,5);await wait(1700);
 await advance(Math.min(56,loss-7),12);
 await command(()=>$('wide').click(),900);
 await advance(Math.max(56,loss-1.5),5);
 await command(()=>{$('hide').click();$('mesh').click()},1250);
 await advance(start,.6);await wait(2100);
 if(await p.evaluate(()=>data.extended)){
   const sequence=await p.evaluate(()=>({
     cracks:rigs.map(d=>[d.index,d.side.t]).sort((a,b)=>a[1]-b[1]),
     detached:rigs.map(d=>[d.index,d.release.t]).sort((a,b)=>a[1]-b[1])
   }));
   for(const [i,t] of sequence.cracks){
     await p.evaluate(([index,x])=>{select(index);seek(x)},[i,t]);
     await wait(1580);
   }
   await command(()=>{$('hide').click();select(0)},1200);
   let last=0;
   for(const [i,t] of sequence.detached){
     if(t!==last)await advance(t,.6);
     await p.evaluate(index=>{select(index);$('events').children[2].click()},i);
     await wait(2080);
     last=t;
   }
   await advance(duration,.6);await wait(1580);
   await command(()=>{$('mesh').click();$('wide').click()},3100);
 }else{
   await advance(duration,.6);await wait(1900);
   await command(()=>{$('hide').click();$('mesh').click();$('wide').click()},2600);
 }
}

async function main(){
 const browser=await chromium.launch({channel:'chrome',headless:true,args:['--disable-gpu']});
 try{
   const context=await browser.newContext({offline:true,locale:'zh-CN',viewport:size,...(record?{recordVideo:{dir,size}}:{})});
   const p=await context.newPage(),video=p.video(),errors=[];
   p.on('pageerror',e=>errors.push(e.message));
   p.on('console',e=>{if(e.type()==='error')errors.push(e.text())});
   p.on('request',req=>{if(!req.url().startsWith('file:'))errors.push('Remote resource')});
   await p.goto(pathToFileURL(path.join(root,'inspect.html')).href);
   await p.waitForFunction(()=>!fresh,null,{timeout:30000});
   if(record)await film(p);else await verify(p);
   await context.close();
   if(video){await video.saveAs(path.join(dir,'overtravel.webm'));await video.delete()}
   assert.deepEqual(errors,[]);
 }finally{await browser.close()}
}
main().catch(e=>{console.error(e);process.exitCode=1});
