'use strict';
// All section positions are read from recorded failures. No desktop interaction.
const {chromium}=require('playwright');
const path=require('node:path'),assert=require('node:assert/strict');
const {pathToFileURL}=require('node:url');
const folder=path.resolve('results/fracture/perforated');
async function main(){
 const browser=await chromium.launch({channel:'chrome',headless:true,args:['--disable-gpu']});
 const errors=[];
 try{
  const context=await browser.newContext({offline:true,locale:'zh-CN',viewport:{width:1380,height:940}});
  const p=await context.newPage();
  p.on('pageerror',e=>errors.push(e.message));
  p.on('request',r=>{if(!r.url().startsWith('file:'))errors.push(r.url())});
  await p.goto(pathToFileURL(path.join(folder,'section.html')).href);
  await p.waitForFunction(()=>document.querySelectorAll('article').length===2);
  await p.evaluate(()=>document.fonts.ready);
  const total=await p.evaluate(()=>{
   let samples=0;
   if(Object.keys(data).length!==6)throw Error('coupon census');
   for(const q of Object.values(data)){
    const counts=q.rects.length;
    let old=0;
    for(const [i,[d,z,n]] of q.samples.entries()){
     const st=snapshot(q,d);
     if(i!==st.i||st.end||st.percent<old-1e-9||st.percent>100)throw Error('chronology');
     if((n===counts)!==(i>=q.splitIndex)||(n>0)!==(i>=q.firstIndex))throw Error('area event');
     if((z===null)!==(d<.3))throw Error('window');
     const remain=q.rects.filter(a=>a[4]>i).reduce((s,[l,r,u,v])=>s+2*(r-l)*(v-u),0);
     if(Math.abs(st.percent-100*(1-remain/60))>1e-8)throw Error('area');
     old=st.percent;samples++;
    }
    if(Math.abs(old-100)>1e-8)throw Error('missing separation');
   }
   return samples;
  });
  console.log(total,'sampling endpoints');
  for(const width of [320,360,390,620,720,880,1024,1380]){
   await p.setViewportSize({width,height:940});
   await p.evaluate(()=>new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(()=>resolve()))));
   for(const mode of ['grid','rate'])for(const r of ['2','4']){
    await p.selectOption('#mode',mode);
    await p.selectOption('#r',r);
    const txt=await p.locator('.status').allTextContents();
    if(mode==='grid')assert.deepEqual(txt,['完全断开','未见单元退出']);
    await p.evaluate(()=>{
     if(document.documentElement.scrollWidth>innerWidth)throw Error('horizontal overflow '+innerWidth);
     for(const panel of document.querySelectorAll('article')){
      const buttons=[...panel.querySelectorAll('.jump')].map(b=>b.getBoundingClientRect());
      if(buttons.some((r,i)=>r.right>panel.getBoundingClientRect().right+1||(i>0&&r.left<buttons[i-1].right-1)))throw Error('button overlap');
     }
     for(const [j,q] of series.entries()){
      const nodes=document.querySelectorAll('article')[j].querySelectorAll('svg g');
      if(nodes.length!==q.rects.length)throw Error('missing face');
      for(const [part,step] of [['first',q.firstIndex],['split',q.splitIndex]]){
       move(q.samples[step-1][0]-.001);
       let i=nearest(q.samples,+el('travel').value);
       if(i>=step)throw Error('step early');
       document.querySelectorAll('.'+part)[j].click();
       i=nearest(q.samples,+el('travel').value);
       if(step!==i)throw Error('step late');
       for(let k=0;k<nodes.length;k++)if(+nodes[k].dataset.lost!==(+(q.rects[k][4]<=step)))throw Error('wrong face');
      }
     }
     move(limit);
     if([...document.querySelectorAll('.n')].some(x=>x.textContent!=='100.0%'))throw Error('end');
    });
    await p.locator('#reset').press('Enter');
    assert.deepEqual(await p.locator('.n').allTextContents(),['0.0%','0.0%']);
    await p.locator('#travel').press('ArrowRight');
    assert.equal(await p.locator('#ext').textContent(),'0.001');
    await p.locator('#jump').press('Enter');
   }
  }
  await p.selectOption('#mode','grid');
  await p.selectOption('#r','2');
  await p.locator('#play').press('Enter');
  await p.waitForFunction(()=>+el('travel').value>11.64);
  await p.locator('#play').press('Enter');
  assert.equal(await p.evaluate(()=>timer),0);
  await p.locator('#jump').press('Enter');
  assert.deepEqual(errors,[]);
  await p.evaluate(()=>document.activeElement.blur());
  if(process.argv.includes('--poster'))await p.screenshot({path:path.join(folder,'section.png'),fullPage:true});
  console.log('Both geometries, both comparisons, event positions and eight viewport widths passed');
 }finally{await browser.close()}
}
main().catch(e=>{console.error(e);process.exitCode=1});
