'use strict';
// Orthographic, per-pixel depth test. Triangles are rebuilt on the current
// surviving skin. No image textures, pre-baked silhouette or artificial crack.
const steel=[[170,195,215],[145,175,197],[95,140,160],[95,140,160],[111,216,201],[240,145,45],[250,103,82]];
const rad=Math.PI/180,clip=(x,a,b)=>Math.max(a,Math.min(b,x));
function packColor(r,g,b){return Math.min(255,r)|Math.min(255,g)<<8|Math.min(255,b)<<16|0xff000000}
function painter(canvas){
 const ctx=canvas.getContext('2d',{alpha:true});
 let pixels,buffer,Z,W=0,H=0;
 function resize(fast){
   const rect=canvas.getBoundingClientRect();
   if(rect.width<1||rect.height<1)return false;
   const scale=Math.min(fast?1:Math.max(1.2,Math.min(devicePixelRatio,2)),
                        Math.sqrt((fast?330000:1600000)/(rect.width*rect.height)));
   const w=Math.round(rect.width*scale),h=Math.round(rect.height*scale);
   if(w!==W||h!==H){
     W=canvas.width=w;H=canvas.height=h;
     pixels=ctx.createImageData(W,H);
     buffer=new Uint32Array(pixels.data.buffer);
     Z=new Float32Array(W*H);
   }
   Z.fill(-1.e7);buffer.fill(0);
   return true;
 }
 function tri(p,i,j,k,color,wire){
   const x=p[i],y=p[i+1],z=p[i+2],bx=p[j],by=p[j+1],cx=p[k],cy=p[k+1];
   const xl=Math.max(0,Math.ceil(Math.min(x,bx,cx))),xh=Math.min(W-1,Math.floor(Math.max(x,bx,cx)));
   const yl=Math.max(0,Math.ceil(Math.min(y,by,cy))),yh=Math.min(H-1,Math.floor(Math.max(y,by,cy)));
   if(xl>xh||yl>yh)return;
   const ax=bx-x,ay=by-y,az=p[j+2]-z,ux=cx-x,uy=cy-y,uz=p[k+2]-z;
   const nx=ay*uz-az*uy,ny=az*ux-ax*uz,nz=ax*uy-ay*ux;
   if(Math.abs(nz)<1.e-7)return;
   const inv=1/nz,sign=nz<0?-1:1;
   const l=sign/Math.sqrt(nx*nx+ny*ny+nz*nz);
   const key=Math.max(0,(-.52*nx-.58*ny+.63*nz)*l);
   const fresnel=1-nz*l;
   const sheen=Math.pow(Math.max(0,(-.21*nx-.32*ny+.924*nz)*l),17);
   const base=steel[color],gain=.49+key*.63+fresnel*.12;
   const gloss=(color===5?95:45)*sheen+20*fresnel*fresnel;
   const c=packColor(base[0]*gain+gloss,base[1]*gain+gloss,base[2]*gain+gloss);
   const dx=uy*inv,dy=-ux*inv,ex=-ay*inv,ey=ax*inv;
   // A quad is drawn as two triangles with the common edge i-k. Exclude
   // that diagonal from the displayed grid so only true element sides show.
   const pen=wire?.84:.0;
   const da=pen*Math.hypot(ex,ey),db=pen*Math.hypot(dx+ex,dy+ey);
   const edge=packColor(base[0]*.39,base[1]*.42,base[2]*.46);
   for(let y0=yl;y0<=yh;y0++){
     let a=(xl-x)*dx+(y0-y)*dy,b=(xl-x)*ex+(y0-y)*ey;
     let q=y0*W+xl;
     for(let x0=xl;x0<=xh;x0++,q++,a+=dx,b+=ex){
       if(a<-.000002||b<-.000002||a+b>1.000002)continue;
       const depth=z+az*a+uz*b;
       if(depth<=Z[q])continue;
       Z[q]=depth;buffer[q]=wire&&(b<da||1-a-b<db)?edge:c;
     }
   }
 }
 return (d,sample,v,fast)=>{
   if(!resize(fast))return;
   const {pos,fac,part,when}=d, {step,idx,mix}=sample;
   const prev=d.states[idx],next=d.states[idx+1];
   const a=v.yaw*rad,c=Math.cos(a),s=Math.sin(a);
   const b=v.pitch*rad,cp=Math.cos(b),sp=Math.sin(b);
   const height=v.wide?497:58;
   const zoom=v.wide?Math.min(H/height,W/305):Math.min(H/height,W/75);
   const scale=zoom*v.zoom;
   const ox=W*.5,oy=H*.5;
   const x0=v.wide?115-.1*v.h:76.5,z0=v.wide?-5+.41*v.h:Math.max(0,(v.h-95)*.05);
   for(let i=0;i<pos.length;i+=3){
     const down=prev[i]+(next[i]-prev[i])*mix-x0;
     const close=-prev[i+1]-(next[i+1]-prev[i+1])*mix;
     const right=prev[i+2]+(next[i+2]-prev[i+2])*mix-z0;
     const near=c*close-s*right;
     pos[i]=ox+(c*right+s*close)*scale;
     pos[i+1]=oy+(cp*down-sp*near)*scale;
     pos[i+2]=(sp*down+cp*near)*scale;
   }
   let count=0,inside=0,output=0;
   for(let i=0;i<fac.length;i+=6){
     const owner=fac[i+4],adj=fac[i+5],kind=part[owner];
     if(v.hide&&kind===5)continue;
     if(when[owner]>0&&when[owner]<=step)continue;
     if(adj>=0&&(!when[adj]||when[adj]>step))continue;
     const a=fac[i]*3,b=fac[i+1]*3,c=fac[i+2]*3,e=fac[i+3]*3;
     const col=adj<0?kind:6;
     tri(pos,a,b,c,col,v.mesh);
     tri(pos,a,e,c,col,v.mesh);
     count++;
     if(col===6)inside++;
     if(kind===5)output++;
   }
   ctx.putImageData(pixels,0,0);
   return {faces:count,newFaces:inside,output};
 };
}
