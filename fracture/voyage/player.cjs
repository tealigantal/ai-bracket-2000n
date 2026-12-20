'use strict';
// In a fresh offline profile, verify the four views and the optional local films.
const {chromium}=require('playwright');
const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict');
const {pathToFileURL}=require('node:url');
const home=path.resolve('work/cinema/voyage'),release=path.resolve('results/fracture/film');
const qa=path.join(home,'qa');
const pilot=process.argv.includes('--pilot'),sample=process.argv.includes('--sample');
const page=pilot?path.join(home,'passage-preview.html'):path.join(release,'pedal-passage.html');
const sheet=fs.readFileSync(path.join(release,'passage.csv'),'utf8').trim().split(/\r?\n/);
const cols=sheet.shift().split(',');
const frames=sheet.map(row=>Object.fromEntries(row.split(',').map((v,i)=>[cols[i],v])));
const widths=[1440,1680,1280,1100,1061,1024,836,835,768,661,660,414,390,360,320];
const seekFrames=[0,812,916,1012,1013,1199,1203,1209,1213,1332,1339,1340,1724,1788,1870,1871,
                  2192,2249,2255,2292,2293,2736,2980,3180,3366,3599];
fs.mkdirSync(qa,{recursive:true});
async function check(){
 const browser=await chromium.launch({channel:'chrome',headless:true,args:['--disable-gpu']});
 const errors=[];
 try{
  const context=await browser.newContext({offline:true,locale:'zh-CN',acceptDownloads:true});
  const p=await context.newPage();
  p.setDefaultTimeout(18000);
  p.on('pageerror',e=>errors.push(e.message));
  p.on('request',r=>{if(!/^(file:|blob:|data:)/.test(r.url()))errors.push(r.url())});
  p.on('console',m=>{if(m.type()==='error')errors.push(m.text().slice(0,250))});
  await p.goto(pathToFileURL(page).href);
  await p.waitForFunction(()=>document.body.dataset.ready);
  assert.equal(await p.evaluate(()=>document.body.dataset.ready),'yes',JSON.stringify(errors));
  const result=await p.evaluate(csv=>{
    if(csv.length!==3600||n!==3600||fps!==24)throw Error('Clock');
    for(const m of boards){
      const k=m.key+'_';
      if(m.nodes!==1038||m.nfaces!==882||m.death.length!==8424)throw Error('Geometry '+k);
      if(csv[m.crossing].crossing!==m.key)throw Error('Plane crossing '+k);
      for(let f=0;f<csv.length;f++){
        const r=csv[f],s=m.series[f],proof=m.probes[s[5]];
        if(+r.frame_zero_based!==f||+r.head_mm!==head[f]||Math.abs(+r.second-f/fps)>5.1e-7||
           Math.abs(s[0]/1000-Number(r[k+'foot_N']))>.00001||Math.abs(s[1]/1000-Number(r[k+'fork_N']))>.00001||
           s[2]!==Number(r[k+'removed'])||data.states[s[3]]!==r[k+'state']||s[4]!==Number(r[k+'sample_step'])||
           (proof?proof.step:0)!==+r[k+'certificate_step'])throw Error('Reading '+k+f);
      }
    }
    return {visits:boards.map(m=>m.jumps),proofs:boards.map(m=>m.probes.length),movies:files.map(f=>f.file)};
  },frames);
  assert.deepEqual(result.visits,[[1199,1203,1332,2255],[1209,1213,1340,2249],[1724,1788,1871,2293],[812,916,1013,2192]]);
  assert.deepEqual(result.proofs,[15,15,14,18]);
  async function click(id){await p.evaluate(x=>document.getElementById(x).click(),id)}
  async function sync(f){
   await p.waitForFunction(f=>ui.f===f&&(!ui.clip||(!video.seeking&&video.readyState>=2&&
      Math.floor(video.currentTime*fps+.001)===f)),f);
  }
  async function seek(f){
   await p.evaluate(f=>{seek.value=f;seek.dispatchEvent(new Event('input'))},f);await sync(f)
  }
  async function size(width,height=900){
   await p.setViewportSize({width,height});
   await p.evaluate(()=>new Promise(end=>requestAnimationFrame(()=>requestAnimationFrame(()=>end()))))
  }
  async function capture(tag){
   await p.screenshot({path:path.join(qa,tag+'.png'),fullPage:true,animations:'disabled'})
  }
  async function layout(tag){
   const issues=[];
   for(const width of widths){
    await size(width,width<460?844:900);
    const leaks=await p.evaluate(()=>{
      const res=[];
      if(document.documentElement.scrollWidth>innerWidth+1)res.push('body');
      for(const x of document.querySelectorAll('header,.layout,.band,.read,.meter,.bar,.station,.name,.jump,.controls,.legend,.clocks,.flag,.tools,.switch,.transport,.screen,#detail,#lab,#info,main')){
       if(x.getBoundingClientRect().width<1)continue;
       if(x.scrollWidth>x.clientWidth+1)res.push([x.id||x.className,x.scrollWidth-x.clientWidth]);
      }
      for(const v of views){
       const rect=v.canvas.getBoundingClientRect();
       if(rect.width<120||rect.height<75||rect.width>v.b.getBoundingClientRect().width+1)res.push(['canvas',rect.width,rect.height]);
       for(const item of [v.flag,v.b.querySelector('.name'),v.foot,v.fork]){
          const a=item.getBoundingClientRect(),b=v.b.getBoundingClientRect();
          if(a.x<b.x||a.right>b.right+1)res.push(['clipped',item.textContent]);
       }
      }
      return res;
    });
    if(leaks.length)issues.push([width,leaks]);
    if([1440,1100,836,390,320].includes(width))await capture(tag+'-'+width);
   }
   await size(1440);
   assert.deepEqual(issues,[],JSON.stringify(issues));
  }
  async function inspect(){
    for(const f of seekFrames){
      await seek(f);
      const ok=await p.evaluate(f=>views.every((v,i)=>{
        const s=boards[i].series[f],ctx=v.canvas.getContext('2d');
        return v.foot.textContent===showForce(s[0])&&v.fork.textContent===showForce(s[1])&&
          v.flag.textContent===labels[s[3]]&&ctx.getImageData(0,0,v.canvas.width,v.canvas.height).data.some(x=>x>180)
      })&&+seek.value===f&&$('head').textContent===head[f].toFixed(2)&&
        $('back').disabled===(f===0)&&$('next').disabled===(f===3599),f);
      assert.equal(ok,true,'frame '+f);
    }
    await seek(1871);await click('back');await sync(1870);
    await p.keyboard.press('ArrowRight');await sync(1871);
    await click('play');await p.waitForFunction(()=>ui.playing&&ui.f>=1875);
    await click('play');assert(await p.evaluate(()=>!ui.playing&&video.paused));
    await p.evaluate(()=>{jump(2980);jump(3366);jump(2736)});await sync(2736);
    await p.evaluate(()=>{jump(last-2);$('play').click()});
    await p.waitForFunction(()=>!ui.playing&&ui.f===last);
    await click('play');await p.waitForFunction(()=>ui.playing&&ui.f<60);
    await click('play');
  }
  await size(1440);await sync(1871);
  await layout('data');
  await inspect();
  await seek(2293);await click('all');await click('mesh');
  assert(await p.evaluate(()=>ui.whole&&!ui.mesh));
  await capture('arms');await click('mesh');await click('all');
  for(let i=0;i<4;i++){
   await p.evaluate(i=>views[i].b.click(),i);
   assert(await p.evaluate(i=>!ui.follow&&ui.chosen===i,i));
   await p.evaluate(()=>$('milestones').children[2].click());await sync(result.visits[i][2]);
   assert(await p.evaluate(()=>$('evidence').disabled));
   await p.evaluate(()=>$('milestones').children[3].click());await sync(result.visits[i][3]);
   await click('evidence');
   assert(await p.evaluate(i=>$('proofDialog').open&&$('proofHead').textContent.includes(boards[i].probes[0].h.toFixed(3))&&
      $('proofImage').getContext('2d').getImageData(0,0,$('proofImage').width,$('proofImage').height).data.some(x=>x>200),i));
   if(i===2)await capture('certificate');
   await click('close');
  }
  await click('follow');await seek(2736);
  const [saved]=await Promise.all([p.waitForEvent('download'),click('save')]);
  assert.equal(saved.suggestedFilename(),'passage-2736.csv');
  const exportRows=fs.readFileSync(await saved.path(),'utf8').trim().split(/\r?\n/).slice(1);
  assert.equal(exportRows.length,4);
  for(const s of exportRows){
    const [f,t,h,name,foot,fork,loss,state,step,cert,position,gap]=s.split(','),ref=frames[+f];
    assert(+f===2736&&+t===114&&+h===+ref.head_mm&&+foot===+ref[name+'_foot_N']&&+fork===+ref[name+'_fork_N']&&
       +loss===+ref[name+'_removed']&&state===ref[name+'_state']&&+step===+ref[name+'_sample_step']&&
       +cert===+ref[name+'_certificate_step']&&+position>0&&+gap>0);
  }
  await p.evaluate(()=>selectMovie(new File(['badlength'],'test.mp4')));
  assert(await p.evaluate(()=>!ui.clip&&$('origin').textContent.includes('文件不匹配')));
  assert(await p.evaluate(async()=>{
    files.push({bytes:7,file:'fixture',sha256:'0'.repeat(64)});
    try{await selectMovie(new File(['0123456'],'test.mp4'));return !ui.clip&&$('origin').textContent.includes('摘要不一致')}
    finally{files.pop()}
  }));
  if(pilot||sample){
    assert(result.movies.length>0);
    for(const movie of result.movies){
      await seek(1871);
      await p.setInputFiles('#input',path.join(home,movie),{timeout:120000});
      await p.waitForFunction(()=>!!ui.clip||(!ui.busy&&$('origin').textContent.includes('未通过')),undefined,{timeout:120000});
      assert.equal(await p.evaluate(()=>ui.clip?.file),movie,await p.evaluate(()=>$('origin').textContent));
      await sync(1871);await layout(path.basename(movie,'.mp4'));await inspect();
      await click('mute');assert(await p.evaluate(()=>video.muted));
      await click('mute');await click('noVideo');
      assert(await p.evaluate(()=>!ui.clip&&!ui.source&&!video.hasAttribute('src')));
      console.log(movie,'passed');
    }
  }
  assert.deepEqual(errors,[]);console.log('3600 frames × 4 views, 62 separating planes, '+widths.length+' widths, seeks, CSV and file checks passed.');
 }finally{await browser.close()}
}
check().catch(e=>{console.error(e);process.exitCode=1});
