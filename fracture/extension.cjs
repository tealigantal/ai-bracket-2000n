// Capture only the offline solver display. No OS or browser pointer interaction.
const {chromium}=require("playwright");
const path=require("node:path");
const fs=require("node:fs");
const {pathToFileURL}=require("node:url");
const check=process.argv.includes("--check"),trial=process.argv.includes("--trial");
const dir=path.resolve("work/extended-film");
const root=path.resolve("results/fracture/extended");
const src=trial?path.resolve("work/extended-prev.html"):path.join(root,"extension.html");
fs.mkdirSync(dir,{recursive:true});
const size={width:1920,height:1080};
async function main(){
 const browser=await chromium.launch({channel:"chrome",headless:true,args:["--disable-gpu"]});
 const context=await browser.newContext({
   offline:true,locale:"zh-CN",viewport:size,...(check?{}:{recordVideo:{dir,size}})});
 const page=await context.newPage(),err=[];
 const video=page.video();
 page.on("pageerror",e=>err.push(String(e)));
 page.on("console",e=>{if(e.type()==="error")err.push(e.text())});
 try{
   await page.goto(pathToFileURL(src).href);
   await page.waitForFunction(()=>window.ready===true,null,{timeout:15000});
   const n=await page.evaluate(()=>names.length);
   if(!trial&&n!==4)throw Error("case count");
   if(check){
     for(let [width,height] of [[1920,1080],[1280,720],[390,844],[360,780]]){
       await page.setViewportSize({width,height});
       await page.waitForTimeout(200);
       let issues=await page.evaluate(all=>{
        const errors=[];
        for(let i=0;i<names.length;i++){
          choose(i);const d=dataset();
          for(let k of (all?d.frames.map((f,j)=>j):[...new Set(Object.values(d.marks))])){
            if(k<0)continue;
            setFrame(k);
            const f=frame();
            if($("foot").textContent!==force(f[2])||$("fork").textContent!==force(f[3])||
                +$("seek").value!==k)errors.push("values");
            if(d.cut.filter(v=>v>0&&v<=f[0]).length!==f[4])errors.push("deleted count");
            if(document.documentElement.scrollWidth>innerWidth+2)errors.push("width");
            if(innerWidth>=1100&&document.documentElement.scrollHeight>innerHeight+3)errors.push("height");
            if(Math.abs(f[2])>16000||f[3]>64000||f[3]<-8000)errors.push("chart bounds");
            for(let el of document.querySelectorAll(".dark,.rhs,.story,.stat,.controls,.compare,.plot,.legend,article")){
              if(el.scrollWidth>el.clientWidth+3||el.scrollHeight>el.clientHeight+3)errors.push("overflow "+el.className);
            }
          }
        }
        return [...new Set(errors)];
       },width===1280);
       console.log(width,issues);
       if(issues.length)err.push([width,issues]);
       await page.evaluate(()=>{choose(0);setFrame(dataset().marks.end)});
       if(width===1920){
         await page.screenshot({path:path.join(trial?dir:root,"extended.png")});
         await page.evaluate(()=>setFrame(dataset().marks.cut));
         await page.screenshot({path:path.join(dir,"tear.png")});
       }
       if(width===390)await page.screenshot({path:path.join(dir,"mobile.png"),fullPage:true});
     }
     await page.evaluate(()=>{setFrame(0);play()});
     await page.waitForFunction(()=>at>=2);
     await page.evaluate(()=>pause());
   }else{
     let start=Date.now(),chapters=[];
     for(let i=0;i<n;i++){
       const info=await page.evaluate(i=>{choose(i);return [label[names[i]],dataset().marks]},i);
       const [text,m]=info;
       chapters.push({label:text,ms:Date.now()-start});
       await page.waitForTimeout(i===0?1600:700);
       for(let k=1;k<=m.end;k++){
         await page.evaluate(k=>setFrame(k),k);
         const special=k===m.peak||k===m.cut||k===m.limit||k===m.gap;
         await page.waitForTimeout(special?(i===0?1600:970):(i===0?135:82));
       }
       await page.waitForTimeout(i===0?2800:1900);
     }
     fs.writeFileSync(path.join(dir,"chapters.json"),JSON.stringify(chapters));
   }
   if(err.length)throw Error(JSON.stringify(err));
 }finally{
   await context.close();
   if(video)await video.saveAs(path.join(dir,"record.webm"));
   await browser.close();
 }
}
main().catch(e=>{console.error(e);process.exitCode=1});
