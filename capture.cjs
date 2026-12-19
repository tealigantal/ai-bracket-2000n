// Record only the offline report's Chromium viewport. Use an existing Chrome.
const { chromium } = require('playwright');
const { pathToFileURL } = require('node:url');
const path = require('node:path');
const { mkdirSync, writeFileSync } = require('node:fs');

(async () => {
  const preview = process.argv.includes('--preview');
  const small = process.argv.includes('--small');
  const smoke = process.argv.includes('--check-video');
  const size = small ? {width:1280, height:720} : {width:1920,height:1080};
  const folder = path.resolve('work/capture');
  mkdirSync(folder,{recursive:true});
  const browser = await chromium.launch({channel:'chrome',headless:true});
  try {
    const context = await browser.newContext({
      viewport:size, offline:true, locale:'zh-CN',
      ...(!preview ? {recordVideo:{dir:folder,size}} : {})
    });
    const page = await context.newPage();
    const errors = [];
    page.on('pageerror', e=>errors.push(e.message));
    page.on('console',x=>{if(x.type()==='error')errors.push(x.text())});
    const file = process.argv[2] || 'results/report.html';
    await page.goto(pathToFileURL(path.resolve(file)).href);
    await page.evaluate(()=>document.fonts.ready);
    if (preview) {
      const fixture = process.argv.includes('--fixture');
      const partial = process.argv.includes('--in-progress');
      const views = fixture ? [1,2,4,5,8,9] : partial ? [0,1,2,4,5,8,9,10,11,12,16] :
        [0,1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18];
      if(!fixture&&!partial&&await page.evaluate(()=>!!DATA.clearance))views.push(19,20);
      if(!fixture&&!partial&&await page.evaluate(()=>peakGrids.length>0))views.push(21,22,23,24);
      if(!fixture&&!partial&&await page.evaluate(()=>DATA.premium.length===9))views.push(25);
      for (const v of views) {
        const result = await page.evaluate(v=>{
          current=v===17?2:0;split=(v===8||v===12);grid=v===15;plastic=v===12||v>=16;off=35;peak=5000;
          release=v===13;mag=v===11?30:0;overType=plastic?'offset':'overload';
          mode=({8:0,11:2,12:4,13:1,14:2,15:2,16:4,17:4})[v]??Math.max(0,v-2);
          partFocus=v>=16?plasticPart(samples[current]):'';
          if(v===14){off=-35;angle=86}else angle=partFocus==='output'?-144:partFocus==='arm'?-52:59;
          if(v===20){gapPercent=true;gapLevel=1}
          if(v>=21){peakGrid=peakGrids[v-21]||peakGrids.at(-1);peakDisplacement=v===24;seePremium=v===25}
          render(v===7 ? 3 : v===9 ? 4 : v===10 ? 5 : v===18 ? 6 : v>=21 ? 8 : v>=19 ? 7 : v<2 ? v : 2);
          const overflow = [...document.querySelectorAll('main,.side,.panel,.card,.stage,.rail,.tools,header')].filter(
            el=>el.scrollHeight>el.clientHeight+3||el.scrollWidth>el.clientWidth+3
          ).map(el=>[el.className,el.scrollWidth-el.clientWidth,el.scrollHeight-el.clientHeight]);
          return {overflow,view:document.querySelector('h1').textContent}
        },v);
        console.log(v,JSON.stringify(result));
        if(result.overflow.length)errors.push('overflow '+v);
        await page.screenshot({path:path.join(folder,'check'+v+'.png')});
      }
      if(!fixture&&!partial){
        const count=await page.evaluate(()=>samples.length);
        for(let i=0;i<count;i++){
          const stats=await page.evaluate(i=>{
            const issues=[];
            for(let m=0;m<=4;m++){
              current=i; mode=m; split=false;off=i%2?-35:35;peak=3000;mag=0;
              overType='offset';partFocus='';grid=false;plastic=false;render(2);
              if(mode!==m||!document.getElementById('main3d'))issues.push('missing '+m);
              if(document.querySelector('.side').scrollHeight>document.querySelector('.side').clientHeight+3)
                issues.push('overrun '+m)
            }
            for (const f of tour.filter(v=>v.s===2&&v.i===i)){
              mode=f.m;release=!!f.release;mag=f.mag||0;off=f.off??35;split=mode===0||!!f.offset;
              overType=f.offset?'offset':'overload';plastic=!!f.offset;peak=f.force||5000;
              partFocus=f.zoom?plasticPart(samples[i]):'';if(partFocus)split=false;render(2);
              const side=document.querySelector('.side');
              if(mode!==f.m||side.scrollHeight>side.clientHeight+3)issues.push('tour '+i+' '+f.m)
            }
            partFocus='';mode=2;grid=false;angle=59;render(2);
            const click=sel=>document.querySelector(sel).click();
            click('.strip button');if(partFocus!=='arm')issues.push('missing focus');
            click('.focus-part');if(partFocus!=='')issues.push('close focus');
            selectMode(4);click('.overbuttons button:last-child');click('.seg button:last-child');
            if(overType!=='offset'||peak!==5000)issues.push('offset toggle');
            click('.overbuttons button:first-child');
            if(overType!=='overload')issues.push('central toggle');
            return issues
          },i);
          errors.push(...stats);
        }
        const playback=await page.evaluate(()=>{
          // Advance the real playback controller without timers, then test the tab controls.
          const problems=[];
          window.startTour();
          for(const f of tour){
            clearTimeout(clock);
            const pageTitle=board.querySelector('h1')?.textContent;
            if(screen!==f.s||!pageTitle)problems.push('wrong screen '+f.s);
            if(f.s===2){
              if(current!==f.i||mode!==f.m)problems.push('wrong sample or mode');
              if(f.force&&displayKey()!=='offset_peak'+f.force)problems.push('wrong recorded step');
              if(f.zoom&&!partFocus)problems.push('missing focus');
            }
            if(f.s===8&&f.level!==peakGrid)problems.push('wrong contact mesh');
            for(const el of board.querySelectorAll('.rail,.panel,.side,.stage,.tools')){
              if(el.scrollHeight>el.clientHeight+3||el.scrollWidth>el.clientWidth+3)
                problems.push('playback overflow at '+pageTitle)
            }
            next();
          }
          if(!window.finished||window.shown.length!==tour.length)problems.push('incomplete playback');
          if(DATA.clearance&&peakGrids.length){
            for(const title of tabs){
              const button=Array.from(document.querySelectorAll('#nav button')).find(n=>n.textContent===title);
              if(!button){problems.push('unreachable tab '+title);continue}
              button.click();
              if(tabs[screen]!==title)problems.push('tab selection '+title);
            }
            const select=label=>Array.from(board.querySelectorAll('button')).find(b=>b.textContent===label).click();
            if(seePremium){select('返回五套对照');select('复核最高规格 →');select('返回五套对照')}
            select('粗网格');select('位移 mm');
            if(peakGrid!==1||!peakDisplacement)problems.push('peak toggles');
            manual(7);select('粗网格');select('距最小值 %');
            if(gapLevel!==1||!gapPercent)problems.push('gap toggles');
          }
          return {errors:problems,steps:window.shown.length,duration:window.tourDurationMs};
        });
        errors.push(...playback.errors);
        console.log('Tested replay and navigation',JSON.stringify(playback));
      }
    } else if (smoke) {
      await page.waitForTimeout(2000);
      await page.evaluate(()=>{current=0;mode=2;off=35;mag=30;render(2)});
      await page.waitForTimeout(2600);
      await page.evaluate(()=>{mode=4;peak=5000;overType='offset';plastic=true;mag=0;render(2);closeup('output')});
      await page.waitForTimeout(2600);
    } else {
      const duration=await page.evaluate(()=>{window.startTour();return window.tourDurationMs});
      console.log('Recorded sequence target',duration,'ms');
      await page.waitForFunction(()=>window.finished,undefined,{timeout:duration+90000});
      await page.waitForTimeout(600);
      const shots=await page.evaluate(()=>{
        if(window.shown.length!==tour.length)throw Error('incomplete run');
        return window.shown
      });
      writeFileSync(path.join(folder,'timing.json'),JSON.stringify(shots,null,2));
      console.log('Verified',shots.length,'views, last one at',shots.at(-1).at_ms,'ms');
    }
    const video=preview?null:page.video();
    console.log('Closing the offline report');
    await context.close();
    console.log('Viewport closed');
    if (video) {
      await video.saveAs(path.join(folder,smoke?'check.webm':'take.webm'));
      await video.delete();
    }
    if (errors.length) throw Error(errors.join('; '));
    console.log('OK', file);
  } catch(e){
    console.error(e);
    process.exitCode=1;
  } finally {
    await browser.close();
  }
})().catch(e=>{console.error(e);process.exitCode=1});
