// Offline orthographic renderer. Coordinates, element owners and fields come from the solver mesh.
const materialColors={S:[201,217,229],Q:[255,174,85],A:[123,227,215],H:[163,164,247]};
const palette=[[45,86,168],[43,149,219],[44,197,182],[229,219,90],[251,145,54],[237,61,57]];
const rad=x=>x*Math.PI/180;
function ramp(v){
  v=Math.min(1,Math.max(0,v))*(palette.length-1);
  const i=Math.min(palette.length-2,Math.floor(v));
  return palette[i].map((x,j)=>x+(palette[i+1][j]-x)*(v-i))
}
function solid(canvas,s,opts={}){
 const geo=s.geom, W=canvas.width,H=canvas.height, n=W*H;
 const visible=geo.parts.filter(p=>!opts.focus||opts.focus===p.name);
 const ctx=canvas.getContext('2d'),pixels=ctx.createImageData(W,H),rgb=pixels.data;
 const Z=new Float32Array(n).fill(-1e8),group=new Uint8Array(n),shade=new Uint8Array(n);
 const theta=rad(opts.angle??56),pitch=rad(opts.pitch??19),roll=rad(opts.roll??32);
 const c=Math.cos(theta),e=Math.sin(theta),b=Math.cos(pitch),a=Math.sin(pitch),h=Math.cos(roll),q=Math.sin(roll);
 function view([x,y,z],part){
   if(opts.explode&&part){
     const shift={left:-56,right:56,pivot:-126,output:100}[part.name]||0;
     y+=shift;
     if(part.name=='pad')z-=57
   }
   const right=c*y-e*z, down=b*x-a*e*y-a*c*z;
   return [h*right+q*down,-q*right+h*down,-a*x-b*e*y-b*c*z]
 }
 let loX=1e9,hiX=-1e9,loY=1e9,hiY=-1e9;
 const points=Array(geo.xyz.length);
 const magnification=opts.translations?opts.mag*1e-6:0;
 for(const part of visible){
   for(let i=part.node_start;i<part.node_start+part.nodes;i++){
     const base=view(geo.xyz[i],part);
     let p=points[i]=base;
     if(magnification){
       points[i]=view(geo.xyz[i].map((v,j)=>v+magnification*opts.translations[i][j]),part);
     }
     loX=Math.min(loX,p[0]);hiX=Math.max(hiX,p[0]);loY=Math.min(loY,p[1]);hiY=Math.max(hiY,p[1]);
   }
 }
 const sc=Math.min(W/(hiX-loX),H/(hiY-loY))*(opts.fit||.86);
 function map(p){return [(p[0]-(hiX+loX)/2)*sc+W*.5,(p[1]-(hiY+loY)/2)*sc+H*.5,p[2]*sc]}
 const P=points.map(map);
 function triangle(A,B,C,col,id,light,bottom){
   const dx1=B[0]-A[0],dy1=B[1]-A[1],dx2=C[0]-A[0],dy2=C[1]-A[1];
   const div=dx1*dy2-dx2*dy1;
   if(Math.abs(div)<1.e-6)return;
   const ymin=Math.max(0,Math.floor(Math.min(A[1],B[1],C[1]))),ymax=Math.min(H-1,Math.ceil(Math.max(A[1],B[1],C[1])));
   const xmin=Math.max(0,Math.floor(Math.min(A[0],B[0],C[0]))),xmax=Math.min(W-1,Math.ceil(Math.max(A[0],B[0],C[0])));
   const z1=B[2]-A[2],z2=C[2]-A[2];
   const gx=.49*Math.hypot(dx2,dy2)/Math.abs(div),gy=.49*Math.hypot(dx1,dy1)/Math.abs(div);
   const gz=.49*Math.hypot(dx1-dx2,dy1-dy2)/Math.abs(div);
   for(let y=ymin;y<=ymax;y++)for(let x=xmin;x<=xmax;x++){
     const u=((x+.5-A[0])*dy2-(y+.5-A[1])*dx2)/div;
     const v=((y+.5-A[1])*dx1-(x+.5-A[0])*dy1)/div;
     if(u<-.000001||v<-.000001||u+v>1.000001)continue;
     const z=A[2]+u*z1+v*z2,j=y*W+x;
     if(z<Z[j])continue;
     Z[j]=z;group[j]=id;shade[j]=Math.round(120*light);
     const line=opts.grid&&((!bottom&&v<gy)||(bottom&&u<gx)||1-u-v<gz);
     const k=line?.54*light:light;
     rgb[4*j]=col[0]*k;rgb[4*j+1]=col[1]*k;rgb[4*j+2]=col[2]*k;rgb[4*j+3]=255;
   }
 }
 let id=0;
 for(const part of visible){
   id++;
   for(let i=part.start;i<part.start+part.count;i++){
     const [A,B,C,D]=geo.faces[i].map(k=>P[k]);
     const x=B[0]-A[0],y=B[1]-A[1],z=B[2]-A[2],u=D[0]-A[0],v=D[1]-A[1],w=D[2]-A[2];
     let nx=y*w-z*v,ny=z*u-x*w,nz=x*v-y*u;
     const L=Math.hypot(nx,ny,nz)||1;nx/=L;ny/=L;nz/=L;
     if(nz<0){nx=-nx;ny=-ny;nz=-nz}
     const key=Math.max(0,-.44*nx-.64*ny+.63*nz),rim=Math.pow(Math.max(0,1-nz),3);
     let light=opts.field ? .85+.15*key : .56+.45*key+.10*rim;
     let col=materialColors[part.material];
     if(opts.field){
       const v=opts.plastic?opts.field.plastic[i]/2000:opts.field.stress[i]/(10*part.sy);
       col=ramp(v)
     }else if(part.name=='pivot'||part.name=='output'){
       light+=.31*Math.pow(Math.max(0,-.33*nx-.4*ny+.86*nz),10)
     }
     triangle(A,B,C,col,id,light,false);triangle(A,C,D,col,id,light,true)
   }
 }
 for(let i=W+1;i<n-W-1;i++){
   if(!group[i])continue;
   if(group[i]!=group[i-1]||group[i]!=group[i-W]||Math.abs(shade[i]-shade[i-1])>31||Math.abs(shade[i]-shade[i-W])>31){
     const k=4*i;rgb[k]*=.61;rgb[k+1]*=.66;rgb[k+2]*=.7
   }
 }
 ctx.putImageData(pixels,0,0);
 if(magnification&&opts.mag>1&&!opts.focus){
   // Silhouette of the same undeformed mesh to keep visual magnification explicit.
   const edges=new Map();
   const origin=geo.xyz.map(point=>map(view(point)));
   for(const q of geo.faces){
     const [A,B,C]=q.map(i=>origin[i]);
     const sign=(B[0]-A[0])*(C[1]-A[1])-(C[0]-A[0])*(B[1]-A[1]);
     if(sign<=0)continue;
     q.forEach((j,k)=>{
       const i=q[(k+1)%q.length],id=Math.min(i,j)*origin.length+Math.max(i,j);
       if(edges.has(id))edges.delete(id);else edges.set(id,[i,j])
     })
   }
   ctx.save();ctx.beginPath();
   for(const [i,j] of edges.values()){
     ctx.moveTo(origin[i][0],origin[i][1]);ctx.lineTo(origin[j][0],origin[j][1])
   }
   ctx.lineWidth=1.9;ctx.strokeStyle='rgba(240,250,255,.46)';ctx.stroke();ctx.restore()
 }
 return (point,part,move)=>map(view(move&&magnification?point.map((v,i)=>v+move[i]*opts.mag):point,geo.parts.find(x=>x.name==part)))
}
