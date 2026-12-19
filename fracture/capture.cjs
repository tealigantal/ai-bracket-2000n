// Offscreen, offline screen capture of the actual replay. No system mouse or desktop capture.
const {chromium}=require("playwright");
const path=require("node:path");
const {pathToFileURL}=require("node:url");
const fs=require("node:fs");
const preview=process.argv.includes("--check");
const folder=path.resolve("work/fracture-film");
const root=path.resolve("results/fracture");
const size={width:1920,height:1080};
fs.mkdirSync(folder,{recursive:true});
const labels=["豆包","Qwen","DeepSeek","Kimi"];

async function main(){
 const browser=await chromium.launch({channel:"chrome",headless:true,args:["--disable-gpu"]});
 const context=await browser.newContext({offline:true,locale:"zh-CN",viewport:size,
   ...(preview?{}:{recordVideo:{dir:folder,size}})});
 const page=await context.newPage(),err=[];
 const video=page.video();
 page.on("pageerror",e=>err.push(String(e)));
 page.on("console",e=>{if(e.type()==="error")err.push(e.text())});
 await page.goto(pathToFileURL(path.join(root,"replay.html")).href);
 await page.waitForFunction(()=>window.ready===true,null,{timeout:20000});
 const start=Date.now();
 const chapters=[];
 async function section(i,o){
   const label=labels[i]+(o?" 右偏 35 mm":" 正踩");
   console.log(label,Date.now()-start);
   chapters.push({label,ms:Date.now()-start});
   await page.evaluate(([i,o])=>{select(i,o);jump(0)},[i,o]);
 }
 async function key(id,duration){
    await page.evaluate(id=>jump(state()[id]),id);
    await page.waitForTimeout(duration);
 }
 async function sweep(a,b,delay){
    const [n,m]=await page.evaluate(([a,b])=>[state()[a],state()[b]],[a,b]);
    for(let i=n+1;i<=m;i++){
       await page.evaluate(i=>jump(i),i);
       await page.waitForTimeout(delay);
    }
 }
 try{
  if(preview){
    await page.screenshot({path:path.join(root,"centre.png")});
    for(let [width,height] of [[1920,1080],[1280,720],[390,844],[360,780]]){
      await page.setViewportSize({width,height});
      await page.waitForTimeout(180);
      const issues=await page.evaluate(all=>{
        const failures=[];
        for(let j=0;j<=1;j++)for(let i=0;i<4;i++){
           select(i,j);
           const r=run();
           for(let k of (all?Array.from({length:r.frames.length+1},(_,k)=>k):[...new Set(Object.values(state()))])){
             jump(k);
             const f=frame();
             if(nf(f[3])!==$("current").textContent||+$("seek").value!==k)failures.push("values");
             if(document.documentElement.scrollWidth>innerWidth+2)failures.push("page width");
             if(innerWidth>=1100&&document.documentElement.scrollHeight>innerHeight+2)failures.push("page height");
             for(let el of document.querySelectorAll(".side,.grid,.controls,.readout,.chart,.numbers,.metric")){
                if(el.scrollWidth>el.clientWidth+3)failures.push("overflow "+el.className);
             }
             const a=document.querySelector(".legend").getBoundingClientRect();
             const b=document.querySelector(".sceneNote").getBoundingClientRect();
             if(a.top<b.bottom)failures.push("legend");
             if(k>0&&r.dead.filter(v=>v>0&&v<=k).length!==f[5])failures.push("dead");
           }
        }
        return [...new Set(failures)];
      },width===1280);
      console.log(width,issues);
      if(issues.length)err.push([width,issues]);
      if(width===1920){
         await page.evaluate(()=>select(0,1));
         await page.screenshot({path:path.join(root,"offset.png")});
      }
      if(width===390)await page.screenshot({path:path.join(folder,"small.png"),fullPage:true});
    }
    await page.evaluate(()=>{select(0,0);jump(0);playback()});
    await page.waitForFunction(()=>at>=2);
    await page.evaluate(()=>stop());
  }else{
    for(let i of [0,1,2,3]){
      await section(i,0);
      await page.waitForTimeout(i===0?1650:680);
      await sweep("zero","begin",i===0?160:90);
      await page.waitForTimeout(i===0?940:410);
      await sweep("begin","crest",110);
      await page.waitForTimeout(1280);
      await sweep("crest","cut",190);
      await page.waitForTimeout(940);
      await sweep("cut","through",360);
      await page.waitForTimeout(1950);
      await sweep("through","end",85);
      await page.waitForTimeout(810);
    }
    for(let i=0;i<4;i++){
      await section(i,1);
      await page.waitForTimeout(550);
      await sweep("zero","end",89);
      await page.waitForTimeout(1950);
    }
    chapters.push({label:"正踩 · 单侧撕穿剖面",ms:Date.now()-start});
    await page.evaluate(()=>select(0,0));
    await page.waitForTimeout(2550);
    fs.writeFileSync(path.join(folder,"chapters.json"),JSON.stringify(chapters));
  }
  if(err.length)throw Error(JSON.stringify(err));
 }finally{
   await context.close();
   if(video)await video.saveAs(path.join(folder,"record.webm"));
   await browser.close();
 }
}
main().catch(e=>{console.error(e);process.exitCode=1});
