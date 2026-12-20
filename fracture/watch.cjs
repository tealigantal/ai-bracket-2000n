'use strict';
// Exercise the real local file picker and frame seeks with headless Chromium.
// No network, pointer movement, sensor access or live desktop is needed.
const {chromium}=require('playwright');
const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict');
const {pathToFileURL}=require('node:url');
const lab=path.resolve('work/cinema/study'),published=path.resolve('results/fracture/film');
const preview=process.argv.includes('--preview'),sample=process.argv.includes('--sample');
const checkCuts=process.argv.includes('--cuts');
const file=preview?'monitor-preview.html':'pedal-study.html';
const route=path.join(preview||sample?lab:published,file);
const sized=[1440,1728,1280,1100,1024,768,414,390,360,320];
const tmp=path.join(lab,'qa');
fs.mkdirSync(tmp,{recursive:true});
async function main(){
 const browser=await chromium.launch({channel:'chrome',headless:true,args:['--disable-gpu']});
 const errors=[];
 try{
  const context=await browser.newContext({offline:true,locale:'zh-CN',acceptDownloads:true});
  const p=await context.newPage();
  p.setDefaultTimeout(12000);
  p.on('pageerror',e=>errors.push(e.message));
  p.on('request',r=>{if(!/^(file:|blob:|data:)/.test(r.url()))errors.push(r.url())});
  await p.goto(pathToFileURL(route).href);
  await p.waitForFunction(()=>document.querySelector('#status').textContent.includes('24 fps')&&!document.querySelector('#status').textContent.includes('正在'));
  if(!preview)await p.waitForFunction(id=>ui.clip?.id===id,sample?'compact':'preview');
  if(await p.locator('#data').isEnabled())await p.locator('#data').press('Enter');
  const unique=await p.evaluate(()=>{
   const sizes=new Map();
   for(let i=0;i<frames.length;i++){
     const v=getView(i),n=v.ch.id;
     if(v.lines.some(a=>a.length!==v.head.length||a.some(x=>typeof x!=='string'||/undefined|null|NaN/.test(x))))throw Error('frame '+i);
     sizes.set(n,(sizes.get(n)||0)+1);
   }
   if(!getView(808).note.includes('新增 8 个'))throw Error('Two openings');
   if(getView(408).number!=='15.94 kN'||getView(1800).lines[2][1]!=='54.05')throw Error('force');
   if(getView(2141).number!=='80.10 mm'||getView(2799).lines[3][1]!=='销臂已分开')throw Error('stroke');
   if(getView(3240).lines.map(r=>r[2]).join('/')!=='8/12/0')throw Error('mesh');
   return Array.from(sizes.values());
  });
  assert.deepEqual(unique,[1008,384,528,384,672,432,192]);
  for(const w of sized){
    await p.setViewportSize({width:w,height:w>1000?974:845});
    const issues=await p.evaluate(()=>{
       const issues=[];
       for(const i of [0,408,808,1007,1008,1392,1800,1919,2141,2142,2143,2304,2799,2976,3240,3599]){
         seek(i);
         if(ui.i!==i||+$('seek').value!==i||!$('frame').textContent.includes(('0000'+i).slice(-4)))issues.push('seek '+i);
         if(document.documentElement.scrollWidth>innerWidth)issues.push('root '+i);
         for(const el of document.querySelectorAll('main,aside,header,#samples,.ctrl,.line,.end,#blank,.tools,.reader-top,td,th,#chapters button,#meter,#loadCells,#sections,#ligament')){
            if(el.scrollWidth>el.clientWidth+2||el.scrollHeight>el.clientHeight+2)issues.push(el.tagName+' '+(el.className||el.id)+' '+i);
         }
       }
       return [...new Set(issues)].slice(0,10);
    });
    assert.deepEqual(issues,[],String(w)+' '+issues.join(';'));
  }
  const projected=await p.evaluate(()=>{
    const seen=new Set();
    for(let i=0;i<frames.length;i++){
      const v=getView(i);updatePanel(i,v);
      const d=$('plot').innerHTML;
      if(/undefined|null|NaN|Infinity/.test(d))throw Error('plot '+i);
      if(!$('meter').hidden!==(v.ch.id==='force'))throw Error('averages at '+i);
      seen.add(v.ch.id);
      if(!$('ligament').hidden!==(v.ch.id==='compare'))throw Error('section '+i);
      if(v.ch.id==='compare')for(let k=0;k<4;k++){
        const bits=layersAt(i,k);
        if((bits.every(Boolean))!==(frames[i][1][k][2]==='one_side_open'))throw Error('tear '+i);
        const sel=$('sections').children[k].querySelectorAll('.slots>i');
        if(sel.length!==12||[...sel].some((el,j)=>el.classList.contains('gone')!==!!bits[j]))throw Error('layers '+i);
      }
      if(i<1008)for(let k=0;k<4;k++){
        const q=cellAt(i,k),t=frames[i][3][k][4];
        if(q.end>t||(q.n<q.a.length-1&&q.a[q.n+1][0]<=t))throw Error('source frame '+i);
      }
    }
    return seen.size;
  });
  assert.equal(projected,7);
  for(const [w,values] of [['1','5.90/7.11/59.85/49.62'],['8','42.01/41.76/60.01/57.59'],['4','28.91/28.89/59.98/55.99']]){
    await p.evaluate(()=>seek(408));
    await p.locator('#windowSize').selectOption(w);
    assert.equal(await p.evaluate(()=>[...document.querySelectorAll('#loadCells b')].map(x=>x.textContent).join('/')),values);
    assert.equal(await p.evaluate(()=>ui.i),408);
  }
  const [csv]=await Promise.all([p.waitForEvent('download'),p.locator('#tsv').press('Enter')]);
  const content=fs.readFileSync(await csv.path(),'utf8');
  assert(content.includes('28.9083814')&&content.includes('85.602591916')&&content.includes('85.698574'));
  await csv.delete();
  for(const w of [1520,390]){
    await p.setViewportSize({width:w,height:w>1000?960:850});
    for(const frame of [408,808,1152,1800,2141,2142,2799,3240,3599]){
      await p.evaluate(n=>{seek(n);document.activeElement.blur();scrollTo(0,0)},frame);
      const bad=await p.evaluate(()=>[...document.querySelectorAll('#plot text')].filter(q=>{
         const t=q.getBBox();return t.x<0||t.x+t.width>720||t.y<0||t.y+t.height>405;
      }).map(q=>q.textContent));
      assert.deepEqual(bad,[],w+' '+frame+' '+bad);
      await p.screenshot({path:path.join(tmp,'data-'+frame+'-'+w+'.png'),fullPage:true});
      if(!preview&&w===1520&&frame===408&&process.argv.includes('--poster')){
        await p.screenshot({path:path.join(published,'monitor.png'),fullPage:true});
      }
    }
  }
  for(let j=0;j<3;j++){
    await p.evaluate(n=>seek(n),2141+j);
    const val=await p.evaluate(()=>[...$('sections').children[1].lastChild.children].map(e=>+e.classList.contains('gone')).join(''));
    assert.equal(val,['110110110110','110111111110','111111111111'][j]);
  }
  console.log('Compared',unique.reduce((x,y)=>x+y),'frame records at',sized.length,'widths');
  await p.locator('[data-jump="408"]').press('Enter');
  await p.keyboard.press('ArrowRight');assert.equal(await p.evaluate(()=>ui.i),409);
  await p.keyboard.press('ArrowLeft');assert.equal(await p.evaluate(()=>ui.i),408);
  await p.locator('#play').press('Enter');await p.waitForFunction(()=>ui.i>=412);await p.locator('#play').press('Enter');
  assert(!await p.evaluate(()=>ui.running));
  await p.locator('#movie').setInputFiles({name:'sample.mp4',mimeType:'video/mp4',buffer:Buffer.from('not an asset')});
  assert(await p.locator('#tip').isVisible());
  const damaged=fs.readFileSync(path.join(published,'panels.mp4'));
  damaged[damaged.length-1]^=1;
  await p.locator('#movie').setInputFiles({name:'panels.mp4',mimeType:'video/mp4',buffer:damaged});
  await p.waitForFunction(()=>!ui.clip&&$('tip').textContent.includes('摘要'));
  const playlist=[{file:path.join(published,'panels.mp4'),key:'preview',ids:[1008,1031,1392,1800,1919]}];
  if(!preview&&sample)playlist.push({file:path.join(lab,'pedal-study-1080p.mp4'),key:'compact',ids:[0,408,808,1007,1008,1392,1800,1920,2141,2304,2799,2976,3240,3408,3599]});
  if(checkCuts||sample){
    const all=await p.evaluate(()=>files.map(q=>q.id));
    for(const item of [
       {key:'force',file:path.resolve(lab,'../force/pedal-force-4k.mp4'),ids:[0,408,808,1007]},
       {key:'compare',file:path.resolve(lab,'../pedal-sync-4k.mp4'),ids:[1920,2141,2142,2143,2303]},
       {key:'transfer',file:path.resolve(lab,'../transfer/pedal-transfer-4k.mp4'),ids:[2304,2799,2975]},
       {key:'full',file:path.join(lab,'pedal-study-4k.mp4'),ids:[0,408,1800,2141,2142,2799,3240,3599]}]){
       if(all.includes(item.key))playlist.push(item);
    }
  }
  for(const item of playlist){
     await p.locator('#movie').setInputFiles(item.file);
     await p.waitForFunction(id=>ui.clip?.id===id&&video.readyState>=2&&!video.seeking,item.key,{timeout:100000});
     assert((await p.locator('#status').textContent()).includes('文件已核对'));
     const locked=await p.evaluate(()=>[lower(),upper()]);
     assert.deepEqual(locked,[item.ids.at(0),item.ids.at(-1)]);
     for(const i of item.ids){
       await p.evaluate(n=>seek(n),i);
       await p.waitForFunction(n=>ui.i===n&&!video.seeking&&video.readyState>=2&&Math.floor(video.currentTime*fps)===n-lower(),i);
       if([408,1800,2141,2142,2799].includes(i)){
         for(const width of [1520,390]){
           await p.setViewportSize({width,height:width===390?835:960});
           await p.evaluate(()=>{document.activeElement.blur();scrollTo(0,0)});
           await p.screenshot({path:path.join(tmp,item.key+'-'+i+'-'+width+'.png'),fullPage:true});
           if(checkCuts&&item.key==='compare'&&i===2142&&width===1520&&process.argv.includes('--poster')){
             await p.screenshot({path:path.join(published,'section-2142.png'),fullPage:true});
           }
         }
       }
     }
     const frame=item.ids[1];
     await p.evaluate(n=>seek(n),frame);
     await p.waitForFunction(()=>!video.seeking);
     await p.locator('#speed').selectOption('0.5');
     await p.locator('#play').press('Enter');
     await p.waitForFunction(n=>ui.i>n+2,frame);
     await p.locator('#play').press('Enter');
     const delta=await p.evaluate(()=>Math.abs(video.currentTime*fps-(ui.i-lower())));
     assert(delta<.5,'Paused out of sync '+delta);
     await p.evaluate(n=>seek(n),frame);
     const [download]=await Promise.all([p.waitForEvent('download'),p.locator('#tsv').press('Enter')]);
     const body=fs.readFileSync(await download.path(),'utf8');
     assert(body.includes('"'+frame+'"')&&body.includes('https://github.com/tealigantal/ai-bracket-2000n/'));
     await download.delete();
     console.log(item.key,item.ids.length,'seeks, playback, file hash and CSV checked');
     await p.locator('#data').press('Enter');
     await p.evaluate(n=>seek(n),frame+1);
     await p.locator('#data').press('Enter');
     await p.waitForFunction(n=>ui.clip&&ui.i===n&&video.readyState>=2&&!video.seeking,frame+1);
     await p.locator('#data').press('Enter');
  }
  assert.deepEqual(errors,[]);
 }finally{await browser.close()}
}
main().catch(e=>{console.error(e);process.exitCode=1});
