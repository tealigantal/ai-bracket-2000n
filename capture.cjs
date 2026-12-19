// Record only the offline report's Chromium viewport. Use an existing Chrome.
const { chromium } = require('playwright');
const { pathToFileURL } = require('node:url');
const path = require('node:path');
const { mkdirSync } = require('node:fs');

(async () => {
  const preview = process.argv.includes('--preview');
  const size = preview ? {width:1280, height:720} : {width:1920,height:1080};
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
    const file = process.argv[2] || 'results/report.html';
    await page.goto(pathToFileURL(path.resolve(file)).href);
    await page.evaluate(()=>document.fonts.ready);
    if (preview) {
      for (const mode of [-1,0,1,2,3,4]) {
        await page.evaluate(m=>{
          if (m===-1) show(-1);
          else if (m===4) show(window.SAMPLES.length);
          else show(window.SAMPLES.findIndex(s=>!s.missing),m,6);
        },mode);
        await page.waitForTimeout(350);
        await page.screenshot({path:path.join(folder,'check'+mode+'.png')});
      }
    } else {
      const duration=await page.evaluate(()=>{window.startTour();return window.tourDurationMs});
      await page.waitForFunction(()=>window.finished,undefined,{timeout:duration+20000});
      await page.waitForTimeout(600);
    }
    const video=page.video();
    await context.close();
    if (video) await video.saveAs(path.join(folder,'take.webm'));
    if (errors.length) throw Error(errors.join('; '));
    console.log('OK', file);
  } finally {
    await browser.close();
  }
})().catch(e=>{console.error(e);process.exitCode=1});
