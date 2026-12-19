'use strict';
// A reproducible viewport of the actual grid explorer. Runs offline without a pointer.
const {chromium}=require('playwright');
const path=require('node:path'),fs=require('node:fs'),assert=require('node:assert/strict');
const {pathToFileURL}=require('node:url');
const {spawn}=require('node:child_process');
const {once}=require('node:events');
const out=path.resolve('work/cinema/study'),dir=path.resolve('results/fracture/hull');
const rate=24,total=rate*18;
const poster=process.argv.includes('--poster'),preview=process.argv.includes('--preview');
const source=path.join(preview?path.resolve('work/projected/hull'):dir,'columns.html');
const css=
'main{max-width:1752px;padding:34px 20px 0} .tabs,.details,footer,#replay,.toolbar label,.range{display:none} '+
'header{align-items:center} h1{font-size:42px}.stamp{font-size:16px} #sub{font-size:24px;height:40px;margin-top:6px;color:#c0d6dd} '+
'.toolbar{display:block;margin:12px 0 0;padding:8px 0}.scrub{grid-template-columns:1fr 145px 205px;align-items:center;gap:23px} '+
'#read{grid-area:1/3;font-size:36px} #unit{grid-area:1/2;font-size:22px;color:white}.legend,.hint{font-size:20px;margin:11px 0} '+
'#cards{gap:22px}.top{padding:16px 21px 13px}h2{font-size:25px}.small{font-size:19px}.count{font-size:27px}svg{max-height:389px}'+
'.stat{font-size:24px}.rn{font-size:21px}.nums{margin:9px 0 1px}.jump,.inactive{font-size:21px;line-height:1.2;border:none;padding:0;color:white} '+
'.pad:not(.top){padding:14px 22px 17px}.active{stroke:#0c1920!important;stroke-width:.105!important}'+
'#readout{display:flex;justify-content:space-between;margin:14px 0 0;border-top:1px solid var(--edge);padding-top:11px;font-size:20px;color:#a9c7d3}'+
'#marker{color:#78f0d2;font-weight:700;font-size:29px}';
function schedule(i){
 const t=i/rate, keys=[[0,0],[1,0],[4.85,74.79],[7.35,82],[8.69,88.9],[10.55,94],[13.44,94],[16.05,160],[18,160]];
 const k=keys.findIndex(([x])=>t<x),[a,p]=keys[k-1],[b,q]=keys[k];
 return +(p+(q-p)*(t-a)/(b-a)).toFixed(3);
}
function compareFrames(){
 const ledger=path.resolve('results/fracture/film/study.csv');
 const body=fs.readFileSync(ledger,'utf8').trim().split(/\r?\n/);
 const head=body.shift().split(',');
 const entries=body.map(r=>r.split(',')).filter(v=>v[head.indexOf('section')]==='mesh');
 assert.equal(entries.length,total);
 entries.forEach((v,i)=>{
   assert.equal(+v[head.indexOf('section_frame')],i);
   assert.equal(+v[head.indexOf('head_mm')],schedule(i));
 });
 console.log('Matched',total,'grid positions to the film ledger');
}
async function main(){
 if(!preview)compareFrames();
 if(process.argv.includes('--check'))return;
 fs.mkdirSync(out,{recursive:true});
 const browser=await chromium.launch({channel:'chrome',headless:true,args:['--disable-gpu']});
 const errors=[];
 let proc;
 try{
   const page=await browser.newPage({offline:true,locale:'zh-CN',viewport:{width:1920,height:1080},deviceScaleFactor:poster?1:2});
   page.on('pageerror',e=>errors.push(e.message));
   page.on('request',r=>{if(!r.url().startsWith('file:'))errors.push(r.url())});
   await page.goto(pathToFileURL(source).href);
   await page.addStyleTag({content:css});
   await page.evaluate(()=>{
      const main=document.querySelector('main'),header=document.querySelector('header');
      document.querySelector('.stamp').textContent='DEEPSEEK     /     03     ·     正踩     /     压头行程控制';
      document.querySelector('h1').textContent='只换网格，最先坏的零件就变了';
      const label=element('div','','原始网格');label.id='marker';header.append(label);
      const note=element('div');note.id='readout';
      note.append(element('span','','同一套设计　/　沿厚度逐列统计，形状保持未变形时的坐标。'),
                  element('span','','虚拟试验　/　不能推断实车断裂力'));
      main.append(note);
   });
   const frame=async i=>{
     await page.evaluate(mm=>{
       go(mm);
       const [a,b,c]=scene.map(s=>s.record);
       if(mode!=='stroke'||design!=='deepseek'||c.first!==null||a.cut!==null)throw Error('Changed experiment');
       const tag=mm<a.first?['同一个孔，沿厚度从两层加密到四层、六层。图中橙色圆形是推杆销。','看销孔']:
         mm<b.first?['先看左边。粗网格的推杆销先有单元退出，踏板臂仍然相连。','粗网格　/　销']:
         mm<b.cut?['再看中间。中网格先坏在踏板臂的孔边。','中网格　/　臂']:
         mm<125?['中间的红色单元列已从销孔连到外缘，三维路径检查也确认一侧撕穿。','中网格　/　单侧撕穿']:
         ['看右边。细网格尚无单元退出，换网格后的破坏模式没有收敛。','细网格　/　未见退出'];
       $('sub').textContent=tag[0];$('marker').textContent=tag[1];
       if(document.documentElement.scrollHeight>1080||document.documentElement.scrollWidth>1920)throw Error('Overflow '+document.documentElement.scrollHeight);
       if(mm===94&&scene.map(s=>s.num.textContent).join('|')!=='8 个退出|12 个退出|0 个退出')throw Error('94 mm check');
       if(mm===160&&scene.map(s=>s.num.textContent).join('|')!=='16 个退出|16 个退出|0 个退出')throw Error('160 mm check');
     },schedule(i));
     return page.screenshot({type:'png',animations:'disabled'});
   };
   if(poster){
      for(const i of [0,153,225,286,431])fs.writeFileSync(path.join(out,'grid-'+i+'.png'),await frame(i));
      assert.deepEqual(errors,[]);return;
   }
   if(preview)throw Error('Only stills for work in progress');
   const tmp=path.join(out,'mesh-4k.tmp.mp4'),master=path.join(out,'mesh-4k.mp4');
   const convert='scale=out_color_matrix=bt709:out_range=tv,format=yuv420p,setparams=range=limited:colorspace=bt709:color_primaries=bt709:color_trc=bt709';
   proc=spawn('ffmpeg',['-nostdin','-v','error','-y','-f','image2pipe','-framerate',String(rate),'-vcodec','png','-threads','3','-i','pipe:0',
    '-filter_threads','2','-vf',convert,'-c:v','libx264','-preset','medium','-crf','12','-threads','4','-g','48','-movflags','+faststart','-an',tmp],
    {stdio:['pipe','ignore','inherit'],windowsHide:true});
   const done=once(proc,'close');
   let prev,buf;
   for(let i=0;i<total;i++){
     const value=schedule(i);
     if(prev!==value)buf=await frame(i);
     if(!proc.stdin.write(buf))await once(proc.stdin,'drain');
     prev=value;
     if(i%96===0)console.log(i,value);
   }
   proc.stdin.end();assert.equal((await done)[0],0);
   assert.deepEqual(errors,[]);fs.renameSync(tmp,master);
   const copy=path.join(out,'columns-1080.mp4');
   const down=spawn('ffmpeg',['-nostdin','-v','error','-y','-threads','2','-i',master,'-filter_threads','2',
    '-vf','scale=1920:1080:flags=lanczos,format=yuv420p','-c:v','libx264','-preset','medium','-crf','14','-threads','4','-g','48',
    '-movflags','+faststart','-an',copy],{stdio:'inherit',windowsHide:true});
   assert.equal((await once(down,'close'))[0],0);fs.renameSync(copy,path.join(dir,'columns.mp4'));
   console.log('Recorded',total,'offline frames');
 }finally{
   if(proc&&!proc.stdin.writableEnded)proc.stdin.end();
   await browser.close();
 }
}
main().catch(e=>{console.error(e);process.exitCode=1});
