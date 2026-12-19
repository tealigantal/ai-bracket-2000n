// Headless offline regression. Keyboard and programmatic value changes only.
const {chromium}=require('playwright');
const fs=require('node:fs'),path=require('node:path');
const {pathToFileURL}=require('node:url');
const preview=process.argv.includes('--preview');
const root=path.resolve('work/forces');
fs.mkdirSync(root,{recursive:true});
async function main(){
 const browser=await chromium.launch({channel:'chrome',headless:true,args:['--disable-gpu']});
 try{
  const page=await browser.newPage({viewport:{width:1520,height:960},offline:true});
  const errors=[];
  page.on('pageerror',e=>errors.push(e.message));
  await page.goto(pathToFileURL(path.resolve(preview?'work/forces.html':'results/fracture/forces.html')).href);
  await page.waitForFunction(()=>document.querySelectorAll('#sheet .read').length>0);
  for(const [width,height] of [[1520,960],[1024,768],[768,1000],[390,844],[360,800]]){
   await page.setViewportSize({width,height});
   await page.waitForTimeout(140);
   await page.locator('#sheet button').first().press('Enter');
   if(await page.locator('#sheet .row.fade').count()!==3)throw Error('Highlight');
   await page.locator('#sheet button').first().press('Enter');
   if(await page.locator('#sheet .row.fade').count())throw Error('Reset');
   await page.locator('#seek').press('ArrowRight');
   if(await page.locator('#pos').textContent()!=='75.1 mm')throw Error('Stroke control');
   await page.locator('#seek').press('ArrowLeft');
   await page.locator('#fork').press('Enter');
   if(!(await page.locator('#title').textContent()).includes('推杆'))throw Error('Channel');
   await page.locator('#foot').press('Enter');
   const result=await page.evaluate((full)=>{
    let visited=new Set(),problems=new Set();
    function check(){
     const note=series.map(r=>r.label).join(',');
     if(document.documentElement.scrollWidth>innerWidth+2)problems.add('Viewport '+note);
     for(let node of document.querySelectorAll('.row,.cell,.state,.flex,.controls,.name,.graph,.table')){
      if(node.scrollWidth>node.clientWidth+2)problems.add('Overflow '+node.className);
     }
     if($('sheet').children.length!==series.length+1)problems.add('Count');
     for(let r of series){
      visited.add(r.source);
      if(pretty(r[channel][+$('seek').value])!==r.read.textContent)problems.add('Reading '+r.source);
     }
    }
    function values(id){return Array.from($(id).options,o=>o.value)}
    function set(id,x){$(id).value=x;$(id).dispatchEvent(new Event('change'))}
    for(const mode of values('mode')){
     set('mode',mode);
     for(const a of values('solver')){
      set('solver',a);
      for(const b of values('condition')){
       set('condition',b);
       for(const c of values('profile')){
        set('profile',c);
        $('seek').value=1200;paint();check();
        if(full){
         channel='fork';render();check();
         $('seek').value=span*10;paint();check();
         channel='foot';render();
        }
       }
      }
     }
    }
    set('mode','design');set('solver','ring');set('condition','centre160');set('profile','main');
    $('seek').value=750;paint();
    if(visited.size!==records.length)problems.add('Unreachable records');
    return [visited.size,...problems];
   },width===1520);
   console.log(width,result);
   if(result.length!==1)errors.push(result);
   if([1520,390].includes(width))await page.screenshot({path:path.join(root,width+'.png'),fullPage:true});
  }
  if(errors.length)throw Error(JSON.stringify(errors));
 }finally{await browser.close()}
}
main().catch(e=>{console.error(e);process.exitCode=1});
