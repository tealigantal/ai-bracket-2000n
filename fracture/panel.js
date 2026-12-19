function card(d){
 const panel=document.createElement('figure');
 panel.className='panel';panel.style.setProperty('--id',shades[d.index]);
 const name=labels[d.key];
 panel.innerHTML='<canvas tabindex="0" aria-label="'+name+'的三维网格，可用方向键旋转"></canvas>'+
  '<div class="pick"><button type="button" title="查看这套方案的读数">'+name+'</button><b></b></div>'+
  '<div class="meta"><strong></strong><span></span></div>';
 $('scene').append(panel);
 d.panel=panel;d.canvas=panel.querySelector('canvas');d.paint=painter(d.canvas);
 d.force=panel.querySelector('b');d.status=panel.querySelector('strong');d.mode=panel.querySelector('.meta span');
 d.pick=panel.querySelector('button');d.pick.onclick=()=>select(d.index);
 d.canvas.onpointerdown=e=>{
  if(e.button!==0||drag)return;
  select(d.index);
  drag={x:e.clientX,y:e.clientY,yaw:view.yaw,pitch:view.pitch,id:e.pointerId};
  d.canvas.setPointerCapture(e.pointerId);
 };
 d.canvas.onpointermove=e=>{
   if(!drag||drag.id!==e.pointerId)return;
   view.yaw=drag.yaw+(e.clientX-drag.x)*.42;
   view.pitch=clip(drag.pitch+(e.clientY-drag.y)*.38,-86,86);
   schedule();
 };
 d.canvas.onlostpointercapture=d.canvas.onpointercancel=d.canvas.onpointerup=()=>{drag=null;schedule()};
 d.canvas.addEventListener('wheel',e=>{
   e.preventDefault();view.zoom=clip(view.zoom*Math.exp(-e.deltaY*.0011),.46,3.3);schedule();
 },{passive:false});
 d.canvas.onkeydown=e=>{
  const k=e.key;
  if(!['ArrowUp','ArrowRight','ArrowDown','ArrowLeft','+','=','-','Home'].includes(k))return;
  e.preventDefault();
  if(k==='Home')reset();
  if(k==='ArrowLeft'||k==='ArrowRight')view.yaw+=k==='ArrowLeft'?-7:7;
  if(k==='ArrowUp'||k==='ArrowDown')view.pitch=clip(view.pitch+(k==='ArrowUp'?-7:7),-86,86);
  if(['+','=','-'].includes(k))view.zoom=clip(view.zoom*(k==='-'?.84:1/.84),.46,3.3);
  schedule();
 };
}
