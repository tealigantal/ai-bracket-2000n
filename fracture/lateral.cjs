'use strict';
const {chromium}=require('playwright');
const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict');
const {pathToFileURL}=require('node:url');
const lab=path.resolve('work/cinema/offaxis'),published=path.resolve('results/fracture/hull/lateral');
const trial=process.argv.includes('--trial'),poster=process.argv.includes('--poster');
const movie=process.argv.includes('--capture')||process.argv.includes('--stills');
fs.mkdirSync(lab,{recursive:true});

async function capture(page,selectView){
 const {spawn}=require('node:child_process'),{once}=require('node:events');
 await page.setViewportSize({width:1920,height:1080});
 await page.addStyleTag({content:
  'main{max-width:none;padding:0 72px}header{padding:22px 0 15px}.controls{padding:12px 0}.controls nav,.player>.line:last-child,footer,main>p.info{display:none}'+
  '.rig{height:444px}.match{gap:24px}.stats{padding:10px 20px 8px}.stats b{font-size:32px}.stats small,.read small,.state{font-size:21px}'+
  '.row{padding:12px 21px}.row h2{font-size:29px}.status{font-size:24px;font-weight:600}.inclination span{font-size:16px}'+
  '.controls #head{font-size:38px}.controls #assembly{font-size:24px}#family button{font-size:22px;padding:8px 24px}#family button[aria-pressed=false]{opacity:.66}'+
  '.info,#stepTag{font-size:20px}.player{margin-top:12px}#track{margin:0}#plot{height:92px}#detail{margin-top:10px;font-size:26px;display:flex;gap:25px;align-items:baseline;font-weight:600}'+
  '#detail span{color:#81efd0}#detail small{font-size:19px;margin-left:auto;font-weight:500}#sampleClock{font:600 23px Consolas,monospace;letter-spacing:.02em;color:#aeccdb}'});
 await page.evaluate(()=>{
   const a=document.createElement('div');a.id='sampleClock';document.querySelector('.controls').append(a);
   document.querySelector('.mark').textContent='MPV　/　中网格　·　位移控制　·　黄色为加载区';
   $('detail').replaceChildren();document.activeElement.blur();
 });
 const log=[['frame','name','head_mm','yaw_deg','pitch_deg','sample_head_mm',
              'centre_deg','right_deg','centre_y_mm','right_y_mm',
              'centre_N','right_N','centre_fork_N','right_fork_N','centre_exits','right_exits']];
 const all=process.argv.includes('--capture');
 const tmp=path.join(lab,'paired-testing.mp4'),rate=24,frames=32*rate;
 let proc=null,done;
 if(all){
   proc=spawn('ffmpeg',['-nostdin','-v','error','-y','-f','image2pipe','-framerate',String(rate),'-vcodec','png',
     '-threads','3','-i','-','-filter_threads','2','-vf','scale=out_color_matrix=bt709:out_range=tv,format=yuv420p',
     '-c:v','libx264','-preset','medium','-crf','15','-threads','4','-g','48','-colorspace','bt709',
     '-color_primaries','bt709','-color_trc','bt709','-color_range','tv','-movflags','+faststart','-an',tmp],
     {stdio:['pipe','inherit','inherit'],windowsHide:true});
   done=once(proc,'close');
 }
 try{
   for(const i of all?Array.from({length:frames},(_,j)=>j):[0,84,166,299,440,695,767]){
     const index=Math.floor(i/192),f=i%192;
     const values=await page.evaluate(([index,f])=>{
       const ease=x=>{x=clip(x,0,1);return x*x*(3-2*x)};
       const h=Math.round(1600*ease((f-12)/134))/10;
       const az=90+47*ease((f-6)/175),el=11*ease((f-6)/175);
       Object.assign(view,{selected:index,h,yaw:az,pitch:el,zoom:1.05,mesh:false});
       draw();
       $('sampleClock').textContent='0'+(index+1)+' / 04　·　正踩和右偏分别从零加载';
       const [a,b]=widgets.map(w=>w.report);
       const title=b.phase!=='已触发软化'?'只改变施力位置。两套压头按同一行程推进。':
         a.phase==='加载中'?'右边先进入材料软化，踏面逐渐向侧面转动。':h<60?'两边都触发了软化，先看踏面的倾角变化。':
         a.phase!=='单侧撕穿'?'正踩时局部发生软化，右偏时加载区继续转动。':
         b.angle<75?'左边已单侧撕穿。右边还在传力，加载方向保持不变。':
         '右偏时局部倾角达到 75° 以上，加载器还在跟随踏面。';
       $('detail').replaceChildren();
       const badge=document.createElement('span');badge.textContent=names[index];
       const caution=document.createElement('small');caution.textContent='虚拟试验　·　不能推断实车断裂力';
       $('detail').append(badge,document.createTextNode(title),caution);
       if(document.documentElement.scrollHeight>1080||document.documentElement.scrollWidth>1920)throw Error('Capture overflow '+document.documentElement.scrollHeight);
       return [keys[index],h,az.toFixed(6),el.toFixed(6),a.at,a.angle,b.angle,a.shift,b.shift,a.foot,b.foot,a.rod,b.rod,a.gone,b.gone];
     },[index,f]);
     log.push([i,...values]);
     const img=await page.screenshot({type:'png',animations:'disabled'});
     if(all){
       if(!proc.stdin.write(img))await once(proc.stdin,'drain');
       if(i%96===0)console.log(i,values[0],values[1]);
     }else fs.writeFileSync(path.join(lab,'record-'+i+'.png'),img);
   }
   if(!all)return;
   proc.stdin.end();assert.equal((await done)[0],0);
   fs.renameSync(tmp,path.join(published,'paired.mp4'));
   fs.writeFileSync(path.join(published,'camera.csv'),log.map(row=>row.join(',')).join('\n')+'\n','utf8');
   console.log('Recorded',frames,'offline frames');
 }finally{if(proc&&!proc.stdin.writableEnded)proc.stdin.end()}
}

async function main(){
 const browser=await chromium.launch({channel:'chrome',headless:true,args:['--disable-gpu']});
 try{
  const errors=[];
  const context=await browser.newContext({offline:true,locale:'zh-CN',acceptDownloads:true});
  const p=await context.newPage();
  p.on('pageerror',e=>errors.push(e.message));
  p.on('request',r=>{if(!/^(file:|data:|blob:)/.test(r.url()))errors.push(r.url())});
  await p.goto(pathToFileURL(path.join(published,'paired.html')).href);
  await p.waitForFunction(()=>ready&&!scheduled,null,{timeout:20000});
  const selectView=async(i,h,y=130,pitch=9,z=1.055)=>await p.evaluate(async([i,h,y,p,z])=>{
    select(i);preset(y,p,z);jump(h);
    document.activeElement.blur();scrollTo(0,0);
    await new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve)));
    return widgets.map(w=>w.report);
  },[i,h,y,pitch,z]);
  if(trial){
   await p.setViewportSize({width:1520,height:960});
   for(const [i,y,pitch,h] of [[3,65,-14,160],[3,90,0,160],[3,45,-20,160],[3,132,12,160],[3,2,0,160],[1,65,-14,82],[2,65,-14,0]]){
     const a=await selectView(i,h,y,pitch);
     console.log(y,h,a[1].phase,a[1].angle);
     await p.screenshot({path:path.join(lab,'pair-'+y+'-'+h+'.png'),fullPage:true});
   }
   return;
  }
  const audit=await p.evaluate(()=>{
    const result=[];
    for(const [k,pair] of models.entries()){
      const [a,b]=pair;
      if(a.offset||b.offset!==35||a.samples.length!==b.samples.length)throw Error('source mismatch');
      for(let j=0;j<=1600;j++){
        const h=j/10,read=pair.map(m=>signal(m,h));
        if(read[0].at!==read[1].at||read[0].at>h)throw Error('sample timing');
        for(const [z,m] of pair.entries()){
           const expected=sample(m,h),hasCut=m.cut!==null&&h>=m.cut;
           const force=j===0?0:m.foot[j-1];
           if(force!==read[z].foot||hasCut!==(read[z].phase==='单侧撕穿'))throw Error('source');
           if((!!expected.gone)!==(m.loss!==null&&m.loss<=h))throw Error('first loss');
           if(!(expected.mix>=0&&expected.mix<=1))throw Error('interpolation');
           if(z&&expected.gone)throw Error('unexpected failure');
        }
      }
      const end=signal(b,160);result.push([keys[k],end.angle,end.shift]);
    }
    return result;
  });
  console.log('Checked 1601 strokes on each centre / offset pair',audit);
  assert.deepEqual(audit.map(x=>Number(x[1].toFixed(2))),[81.93,82.35,87.67,89.43]);
  for(const w of [1680,1520,1280,1100,1024,770,390,360,320]){
    await p.setViewportSize({width:w,height:w>1000?960:843});
    for(const [i,h] of [[3,160],[0,77],[2,0],[1,80.1]]){
      const samples=await selectView(i,h);
      const issues=await p.evaluate(()=>{
        const out=[];
        if(document.documentElement.scrollWidth>innerWidth)out.push('page');
        for(const el of document.querySelectorAll('main,article,button,header,.actions,.row,.display,.stats,.stats div,.controls,.info,.line')){
           if(el.scrollWidth>el.clientWidth+2||el.scrollHeight>el.clientHeight+2)out.push(el.id||el.className||el.tagName);
        }
        for(const w of widgets){
          const rect=w.canvas.getBoundingClientRect();
          const g=w.canvas.getContext('2d'),pixels=g.getImageData(0,0,w.canvas.width,w.canvas.height).data;
          let n=0;
          for(let k=3;k<pixels.length;k+=4)if(pixels[k])n++;
          if(!w.report.shown||n<rect.width*rect.height*.01)out.push('geometry');
        }
        return out;
      });
      assert.deepEqual(issues,[],w+' '+h+' '+issues);
      assert(samples[0].at<=h&&samples[1].at<=h);
      if(i===3&&[1520,390].includes(w)){
        const file=path.join(lab,'test-'+w+'.png');
        await p.screenshot({path:file,fullPage:true});
        if(poster&&w===1520)fs.copyFileSync(file,path.join(published,'paired.png'));
      }
    }
  }
  await p.setViewportSize({width:1520,height:960});
  const go=async id=>{
    await p.locator('#'+id).press('Enter');await p.waitForFunction(()=>!scheduled);
  };
  await go('start');await go('play');await p.waitForFunction(()=>view.h>2);
  await go('play');assert(!await p.evaluate(()=>playing));
  await go('damage');assert.equal(await p.evaluate(()=>widgets[1].report.phase),'已触发软化');
  await go('tear');assert.equal(await p.evaluate(()=>widgets[0].report.phase),'单侧撕穿');
  for(const button of ['mesh','front','angle','side','reset'])await go(button);
  await p.locator('.rig').first().press('ArrowRight');
  assert.equal(await p.evaluate(()=>view.yaw),135);
  const [download]=await Promise.all([p.waitForEvent('download'),go('save')]);
  const content=fs.readFileSync(await download.path(),'utf8');
  assert(content.includes('右偏 35 mm')&&content.includes('正踩')&&content.trim().split('\n').length>601);
  await download.delete();
  console.log('Nine widths, navigation, playback and CSV checked');
  if(movie)await capture(p,selectView);
  assert.deepEqual(errors,[]);
 }finally{await browser.close()}
}
main().catch(e=>{console.error(e);process.exitCode=1});
