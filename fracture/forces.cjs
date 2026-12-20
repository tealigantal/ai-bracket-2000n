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
     const mode=$('mode').value,variant=variants[mode];
     if(variant){
       if(series.length<2||!series.some(r=>r.profile==='main')||
          new Set(series.map(r=>r.profile)).size!==series.length)problems.add('Missing pair '+note);
       if(new Set(series.map(r=>[r.solver,r.name,r.where,r.limit].join('/'))).size!==1)problems.add('Mixed conditions');
       if(series.some(r=>variant.list[r.profile]!==r.label))problems.add('Bad label');
     }
     const marks=[...document.querySelectorAll('.linkSeek')];
     const wanted=series.filter(r=>valid(r)&&r.cut!=null);
     if(marks.length!==wanted.length)problems.add('Jump count');
     if(full&&marks.length){
       const pos=$('seek').value;
       marks[0].click();
       if(+$('seek').value!==Math.round(wanted[0].cut*10))problems.add('Cut reading');
       $('seek').value=pos;paint();
     }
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
  await page.setViewportSize({width:1520,height:970});
  await page.selectOption('#mode','mesh');
  await page.selectOption('#solver','deepseek');
  await page.selectOption('#condition','centre160');
  await page.selectOption('#profile','hull');
  await page.evaluate(()=>{$('seek').value=940;paint();document.activeElement.blur()});
  const mesh=await page.evaluate(()=>series.map(r=>[r.profile,r.part,event(r)]));
  if(!mesh.some(([p,part])=>p==='coarse'&&part==='output')||
     !mesh.some(([p,part])=>p==='main'&&part==='arm'))throw Error('Incorrect first failure');
  console.log('DeepSeek mesh comparison',mesh);
  const snapshot=process.argv.includes('--mesh')?'results/fracture/mesh.png':'work/forces/mesh.png';
  await page.screenshot({path:snapshot,fullPage:true});
  const enough=await page.evaluate(()=>['main','short','long','soft','hard'].every(k=>
      records.some(r=>r.solver==='hull'&&r.profile===k&&r.name==='deepseek'&&r.where==='centre'&&r.limit===160)));
  if(enough){
    await page.selectOption('#mode','metal');
    await page.selectOption('#solver','deepseek');
    await page.selectOption('#condition','centre160');
    await page.selectOption('#profile','hull');
    await page.evaluate(()=>{$('seek').value=940;paint();document.activeElement.blur()});
    const metal=await page.evaluate(()=>series.map(r=>[r.profile,r.loss,r.cut]));
    if(metal.length!==5||metal.filter(q=>q[1]==null&&q[2]==null).length!==2||
       !metal.find(q=>q[0]==='main'&&q[2]>93&&q[2]<94))throw Error('Material comparison');
    await page.screenshot({path:snapshot.replace('mesh.png','metal.png'),fullPage:true});
  }
  if(errors.length)throw Error(JSON.stringify(errors));
 }finally{await browser.close()}
}
main().catch(e=>{console.error(e);process.exitCode=1});
