// Keyboard / DOM-only checks and a headless recording of the local 3-D viewer.
'use strict';
const {chromium}=require('playwright');
const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict');
const {pathToFileURL}=require('node:url');
const dir=path.resolve('work/inspection'),root=path.resolve('results/fracture/hull');
const film=process.argv.includes('--record'),poster=process.argv.includes('--poster');
fs.mkdirSync(dir,{recursive:true});
const size={width:1920,height:1080};
const sizes=[[1920,1080],[1366,768],[1280,720],[1024,768],[768,1000],[390,844],[360,740],[320,680]];

async function check(p){
 const key=(id,k='Enter')=>p.locator('#'+id).press(k);
 const settle=()=>p.waitForFunction(()=>!dirty&&!fresh);
 const canvas=p.locator('.panel canvas').first();
 await key('zero');await settle();
 assert(await p.evaluate(()=>$('prev').disabled&&view.h===0&&rigs.every(q=>q.visible.output>0&&!q.visible.newFaces)));
 await key('next');await settle();
 assert.equal(await p.evaluate(()=>chosen().now.exact),1);
 await key('prev');await settle();
 assert.equal(await p.evaluate(()=>chosen().now.exact),0);
 await key('head','ArrowRight');await settle();
 assert.equal(await p.evaluate(()=>view.h),.1);
 await canvas.press('ArrowLeft');await canvas.press('ArrowDown');await canvas.press('=');
 assert(await p.evaluate(()=>view.yaw===-19&&view.pitch===12&&view.zoom>1));
 await key('reset');await settle();
 assert(await p.evaluate(()=>view.yaw===-12&&view.pitch===5&&view.zoom===1));
 await key('wide');await settle();
 assert(await p.evaluate(()=>view.wide));
 await key('wide');await key('play');
 await p.waitForFunction(()=>view.h>1);
 await key('play');
 assert(await p.evaluate(()=>!anim&&view.h>1));
 await key('solo');
 await p.selectOption('#focus','kimi');await settle();
 assert(await p.evaluate(()=>chosen().key==='kimi'&&rigs.filter(d=>!d.panel.hidden).length===1));
 await key('solo');
 await p.locator('.pick button').first().press('Enter');
 await key('mesh');await key('hide');await settle();
 assert(await p.evaluate(()=>view.mesh&&view.hide&&rigs.every(d=>d.visible.output===0)&&chosen().key==='doubao'));
 const n=await p.evaluate(()=>{
   let count=0;
   for(const d of rigs){
     select(d.index);
     for(let k=0;k<d.frames.length;k++){
       const [step,h,deleted]=d.frames[k];
       setHead(h);draw();
       if(d.now.exact!==k||d.now.step!==step||d.now.gone!==deleted||
          !!deleted!==!!d.visible.newFaces||d.visible.output!==0||
          $('foot').textContent+' kN'!==d.force.textContent)throw Error(d.key+' snapshot '+k);
       if((step>=d.side.step)!==(d.status.textContent==='销孔单侧撕穿'))throw Error('side status');
       for(const field of ['foot','fork']){
         const x=Math.min(1600,h*10),i=Math.floor(x);
         const a=i===0?0:d[field][i-1],b=d[field][Math.min(i,1599)];
         if(Math.abs(+$(field).textContent-(a*(1-(x-i))+b*(x-i))/1000)>.005001)throw Error('force');
       }
       count++;
     }
     if(!$('next').disabled||!$('key').textContent.includes('160 mm'))throw Error('end of raw data');
     for(let i=0;i<3;i++){
       const [ev,button]=d.jump[i];button.click();draw();
       if(!button.classList.contains('on')||(i&&d.now.exact!==ev.sample))throw Error('event seek');
     }
   }
   select(0);chosen().jump[2][1].click();document.activeElement.blur();draw();
   return count;
 });
 assert.equal(n,176);
 console.log('Matched all',n,'snapshot states and 12 event seeks');
 for(const [width,height] of sizes){
   await p.setViewportSize({width,height});await p.waitForTimeout(130);
   const problems=await p.evaluate(()=>{
     const bad=[];
     if(document.documentElement.scrollWidth>innerWidth+2)bad.push('page width');
     if(innerWidth>950&&document.documentElement.scrollHeight>innerHeight+2)bad.push('page height');
     for(const el of document.querySelectorAll('button,.panel,.pick,.meta,.buttons,.stamp,.spec,#key,.readings,.strip')){
       if(el.scrollWidth>el.clientWidth+3)bad.push(el.tagName+' '+el.className);
     }
     if(!rigs.every(q=>q.canvas.width>0&&q.canvas.height>0))bad.push('canvas');
     return bad;
   });
   assert.deepEqual(problems,[],String(width)+' '+problems);
   if(width===1920||width===390)await p.screenshot({path:path.join(poster&&width===1920?root:dir,width===1920?'inspect.png':'mobile.png'),fullPage:true});
 }
 console.log('Verified controls and',sizes.length,'offline viewport sizes');
}

async function capture(p){
 const chapters=[],t=Date.now(),wait=ms=>p.waitForTimeout(ms);
 const step=async(label,action,ms)=>{
   await p.evaluate(action);await p.waitForFunction(()=>!dirty);
   chapters.push([label,Date.now()-t]);await wait(ms);
 };
 const to=async(h,speed)=>{
   await p.evaluate(v=>{$('speed').value=String(v);$('play').click()},speed);
   await p.waitForFunction(limit=>view.h>=limit, h);
   await p.evaluate(v=>{pause();setHead(v)},h);
 };
 await step('assembly',()=>{$('wide').click();$('zero').click()},1750);
 await to(48,8);
 await step('bore',()=>$('wide').click(),950);
 await to(63,8);
 await step('mesh',()=>{$('mesh').click();$('hide').click();select(3)},1200);
 await to(71.6,2);await wait(1600);
 await step('doubao',()=>select(0),450);
 await to(78,8);
 await step('doubao opening',()=>chosen().jump[2][1].click(),2300);
 await step('qwen opening',()=>{select(1);chosen().jump[2][1].click()},1650);
 await step('deepseek',()=>select(2),450);
 await to(93.3,2);
 await step('deepseek opening',()=>chosen().jump[2][1].click(),1950);
 await step('section',()=>$('solo').click(),1100);
 for(const angle of [12,33,14,-12]){
   await p.evaluate(async a=>{
     const start=performance.now(),yaw=view.yaw;
     await new Promise(end=>requestAnimationFrame(function move(time){
       const t=clip((time-start)/680,0,1);
       view.yaw=yaw+(a-yaw)*(.5-.5*Math.cos(t*Math.PI));draw();
       if(t===1)end();else requestAnimationFrame(move);
     }));
   },angle);
 }
 await step('pin',()=>{$('mesh').click();$('hide').click();$('solo').click()},850);
 await to(160,16);await wait(1300);
 await step('end',()=>$('wide').click(),2300);
 fs.writeFileSync(path.join(dir,'chapters.json'),JSON.stringify(chapters));
}

async function main(){
 const browser=await chromium.launch({channel:'chrome',headless:true,args:['--disable-gpu']});
 try{
   const context=await browser.newContext({offline:true,locale:'zh-CN',viewport:size,...(film?{recordVideo:{dir,size}}:{})});
   const p=await context.newPage(),video=p.video(),errors=[];
   p.on('pageerror',e=>errors.push(e.message));
   p.on('console',e=>{if(e.type()==='error')errors.push(e.text())});
   p.on('request',req=>{if(!req.url().startsWith('file:'))errors.push('Remote resource')});
   await p.goto(pathToFileURL(path.join(root,'inspect.html')).href);
   await p.waitForFunction(()=>!fresh,null,{timeout:15000});
   if(film)await capture(p);else await check(p);
   await context.close();
   if(video){await video.saveAs(path.join(dir,'record.webm'));await video.delete()}
   assert.deepEqual(errors,[]);
 }finally{await browser.close()}
}
main().catch(e=>{console.error(e);process.exitCode=1});
